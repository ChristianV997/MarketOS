"""Private review projection; never an approval grant or dispatch path.

The optional reviewed budget and sales lanes are imported only at their
entrypoints. Until installed, those entrypoints fail closed. Callers must
supply server-resolved WorkspaceAccess and trusted, complete source inputs.
No API route, shared cockpit registry write or provider account resolution.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from uuid import UUID
import hashlib
import json
import os
from typing import Any, Mapping, Sequence, TYPE_CHECKING

from backend.contracts.events import Event
from backend.economics.kernel import Money
from backend.events.repository import (
    AppendResult, EventIdentityConflict, EventRepository, InMemoryEventRepository, JsonlEventRepository,
)
from backend.identity.repository import OWNER_TYPE
from backend.identity.roles import INTERNAL_OPERATOR
from backend.identity.workspaces import WorkspaceAccess
from evaluation.companyos.approval_ledger import ApprovalBudgetCap, ApprovalEvidence, ApprovalRequest, default_approval_policies, make_request
from evaluation.companyos.resource_execution_governor import ExecutionDecisionRequest, ExecutionDecisionResult, evaluate_execution_request
from .cockpit_models import CockpitAction

if TYPE_CHECKING:
    from backend.optimization.campaign_budget_review import CampaignBudgetReviewRequest, ReviewedCampaignBudget
    from services.sales_automation.pilot import PilotInbox

_VERSION = "managed-review-intake-v1"
# Reviewed (request type, action) to governor (action, domain, department, resource).
_GOVERNED = {
    ("ad_budget_change", "scale_up"): ("scale_ad_budget", "ads_content", "finance", "ad_spend"),
    ("ad_budget_change", "scale_down"): ("reduce_ad_budget", "ads_content", "finance", "ad_spend"),
    ("crm_mutation", "human_handoff"): ("crm_mutation", "sales", "sales", "human_review_capacity"),
    ("customer_message", "draft_review"): ("send_sales_outreach", "sales", "sales", "sales_outreach_capacity"),
    ("customer_message", "follow_up_review"): ("send_sales_outreach", "sales", "sales", "sales_outreach_capacity"),
}


class ReviewUnavailable(ValueError):
    """Stable review error; no secret or private content in the message."""


@dataclass(frozen=True)
class ReviewProjection:
    """Composition of existing contracts, not a new decision or grant."""

    request: ApprovalRequest
    governor: ExecutionDecisionResult
    action: CockpitAction
    event: Event
    receipt: AppendResult | None


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True, allow_nan=False).encode()).hexdigest()


def _scope(access: WorkspaceAccess, workspace_id: str) -> None:
    if (not isinstance(access, WorkspaceAccess) or access.role != INTERNAL_OPERATOR
            or access.workspace_type != OWNER_TYPE or access.workspace_id != workspace_id
            or not access.issuer or not access.subject):
        raise PermissionError("review_workspace_denied")


def _moment(value: datetime) -> datetime:
    if not isinstance(value, datetime) or value.tzinfo is None or value.utcoffset() is None:
        raise ReviewUnavailable("review_time_invalid")
    return value.astimezone(timezone.utc)


def _manifest(events: Sequence[Event]) -> str:
    return _digest(sorted({(event.event_id, event.replay_hash()) for event in events}))


def _record(event: Event, repository: EventRepository | None) -> AppendResult | None:
    if repository is None:
        return None
    # Explicit local repository only. No staging/network adapter or implicit
    # default. This is a review receipt, never a transactional claim to execute.
    _local_repository(repository)
    # A retry also goes through append. Only append checks that the journal is
    # still the one this instance wrote; get() answers from memory alone.
    try:
        result = repository.append(event)
    except EventIdentityConflict:
        raise ReviewUnavailable("review_receipt_conflict") from None
    saved = repository.get(event.event_id)
    if (saved is None or saved.workspace_id != event.workspace_id
            or saved.replay_hash() != event.replay_hash()):
        raise ReviewUnavailable("review_receipt_unverified")
    return result


def _project(
    access: WorkspaceAccess, *, request_type: str, action_name: str,
    target_hash: str, source_hash: str, details: dict[str, Any],
    as_of: datetime, expires_at: datetime, currency: str = "USD",
    repository: EventRepository | None = None,
) -> ReviewProjection:
    """Trusted in-process composition; no generic caller-submitted decision API."""
    _scope(access, access.workspace_id)
    as_of, expires_at = _moment(as_of), _moment(expires_at)
    if not as_of < expires_at:
        raise ReviewUnavailable("review_expired")
    # Exact stable intent and actor binding without persisting actor PII or
    # recipient identifiers. Change of source, context or amount is a new ID.
    policy = next((item for item in default_approval_policies() if item.request_type == request_type), None)
    if policy is None or not policy.blocked_in_current_mode:
        raise ReviewUnavailable("review_policy_not_blocked")
    intent = {
        "version": _VERSION, "policy_hash": _digest(asdict(policy)), "workspace_id": access.workspace_id,
        "actor_ref": _digest((access.issuer, access.subject)),
        "request_type": request_type, "action": action_name,
        "target_hash": target_hash, "source_hash": source_hash,
        "details": details, "created_at": as_of.isoformat(), "expires_at": expires_at.isoformat(),
    }
    review_id = "managed-review:" + _digest(intent)
    req = make_request(
        approval_id=review_id, request_type=request_type, target_resource="review:" + target_hash,
        external_system="review_only", side_effect_type="none", requested_mode="simulation",
        created_at=as_of.isoformat(), expires_at=expires_at.isoformat(), status="blocked_by_policy",
        evidence=(ApprovalEvidence(source_hash, "reviewed_source_manifest", _VERSION, "Private advisory evidence"),),
    )
    # This is not a cap grant. Keep zero authority and currency explicit; the
    # proposed amount is recorded separately as exact text in the intent.
    req = replace(
        req, requested_budget_cap=ApprovalBudgetCap("no live authority", 0, 0, currency, 0),
        conditions=tuple(replace(c, satisfied=False, evidence_ref="") for c in req.conditions),
    )
    if (request_type, action_name) not in _GOVERNED:
        raise ReviewUnavailable("review_governor_action_invalid")
    action_type, domain, department, resource = _GOVERNED[request_type, action_name]
    governor = evaluate_execution_request(ExecutionDecisionRequest(
        request_id=review_id, action_type=action_type, domain=domain, owner_department=department,
        workspace_id=access.workspace_id, resource_type=resource,
        requested_amount=0.0, approval_state="not_requested", trustos_decision="blocked",
    ), budgets=())
    event = Event(
        event_id=review_id, workspace_id=access.workspace_id, aggregate_type="operator_review",
        aggregate_id=review_id, event_type="operator.review_requested", schema_version=1,
        occurred_at=as_of.timestamp(), source=_VERSION, payload={
            **intent, "approval_id": req.approval_id, "execution_authorized": False,
            "review_only": True, "approval_status": req.status, "governor_outcome": governor.outcome,
        },
    )
    # Projection only. Do not register it in legacy mutable cockpit storage.
    action = CockpitAction(
        review_id, access.workspace_id, "advisory_manual", "Private managed review",
        "Review request recorded as advisory; external execution remains blocked.",
        source_packet_id=review_id, approval_required=False, status="proposed",
        created_at=as_of.timestamp(), updated_at=as_of.timestamp(),
    )
    return ReviewProjection(req, governor, action, event, _record(event, repository))


def prepare_campaign_budget_review(
    request: CampaignBudgetReviewRequest, *, access: WorkspaceAccess,
    repository: EventRepository | None = None,
) -> ReviewProjection:
    """Recompute a canonical scoped campaign proposal; do not accept result JSON."""
    try:
        from backend.optimization.campaign_budget_review import CampaignBudgetReviewRequest, review_campaign_budget
    except ImportError as exc:
        raise ReviewUnavailable("campaign_review_dependency_unavailable") from exc
    if not isinstance(request, CampaignBudgetReviewRequest):
        raise ReviewUnavailable("campaign_review_requires_typed_source")
    _scope(access, request.scope.workspace_id)
    result = review_campaign_budget(request)
    if (result.get("action") not in {"scale_up", "scale_down"}
            or result.get("blockers") or result.get("execution_authorized") is not False
            or result.get("economics_evidence") != "operator_reviewed_campaign_events"):
        raise ReviewUnavailable("campaign_review_not_actionable")
    as_of = _moment(request.as_of)
    cutoff_text = result.get("cohort_cutoff_at")
    max_cohort_age = result.get("max_cohort_age_hours")
    if (result.get("cohort_coverage_complete_through_cutoff") is not True
            or result.get("cohort_measurement_basis") != "reviewed_capture_cohort_through_cutoff"
            or result.get("cohort_cutoff_freshness") != "reviewed_within_policy"
            or not isinstance(cutoff_text, str) or type(max_cohort_age) is not int
            or max_cohort_age != request.policy.max_cohort_age_hours):
        raise ReviewUnavailable("campaign_review_requires_mature_cohort")
    cutoff = _moment(datetime.fromisoformat(cutoff_text))
    cutoff_expiry = cutoff + timedelta(hours=max_cohort_age)
    if not cutoff <= as_of < cutoff_expiry:
        raise ReviewUnavailable("campaign_review_cohort_stale")
    coverage = getattr(request.budget, "coverage_reference", None)
    if coverage is None:
        raise ReviewUnavailable("campaign_review_requires_coverage")
    refs = [request.budget.reference, coverage]
    for item in request.source_reviews.values():
        refs.extend((item.source_reference, item.review_reference))
    budget_captured_at = _moment(datetime.fromisoformat(request.budget.reference.captured_at.replace("Z", "+00:00")))
    expiry = min(as_of + timedelta(hours=24), cutoff_expiry,
                 budget_captured_at + timedelta(hours=request.policy.max_budget_age_hours),
                 request.scope.period_close + timedelta(days=request.policy.max_period_age_days),
                 *(_moment(datetime.fromisoformat(ref.valid_until.replace("Z", "+00:00"))) for ref in refs),
                 *(_receipt_time(event.payload["evidence_ref"]["valid_until"].replace("Z", "+00:00"))
                   for event in request.events))
    source_hash = _digest({
        "events": _manifest(request.events),
        "budget_reference": request.budget.reference.to_dict(),
        "campaign_coverage_reference": coverage.to_dict(),
        "reviews": {role: {
            "source": item.source_reference.to_dict(),
            "review": item.review_reference.to_dict(),
        } for role, item in sorted(request.source_reviews.items())},
    })
    currency = request.scope.currency
    current = request.budget.daily_budget.amount
    proposed = Money(result["new_budget"], currency).amount
    cap = request.policy.daily_budget_cap.amount
    # Compatibility budget result is float-shaped. Accept only bounded,
    # cent-aligned numbers for an exact display; never infer live authority.
    if (any(amount < 0 or amount >= Decimal("1e12") or amount != amount.quantize(Decimal(".01"))
            for amount in (current, proposed, cap)) or proposed > cap
            or (result["action"] == "scale_up" and proposed <= current)
            or (result["action"] == "scale_down" and proposed >= current)):
        raise ReviewUnavailable("campaign_budget_precision_or_direction_invalid")
    details = {
        "platform": request.scope.platform, "ad_account_ref": request.scope.ad_account_ref,
        "campaign_id": request.scope.campaign_id,
        "currency": currency, "current": str(current),
        "proposed": str(proposed),
        "budget_snapshot_hash": request.budget.reference.snapshot_hash,
        "budget_captured_at": budget_captured_at.isoformat(),
        "daily_cap": str(request.policy.daily_budget_cap.amount),
        "max_change_fraction": str(request.policy.max_change_fraction),
        "minimum_spend": str(request.policy.minimum_observed_spend.amount),
        "minimum_retained_orders": request.policy.minimum_retained_orders,
        "minimum_margin": str(request.policy.minimum_contribution_margin),
        "maturation_days": request.policy.maturation_days,
        "max_period_age_days": request.policy.max_period_age_days,
        "max_budget_age_hours": request.policy.max_budget_age_hours,
        "cohort_cutoff_at": cutoff.isoformat(),
        "cohort_measurement_basis": result["cohort_measurement_basis"],
        "max_cohort_age_hours": max_cohort_age,
    }
    return _project(access, request_type="ad_budget_change", action_name=result["action"],
                    target_hash=_digest(result["measurement_scope"]), source_hash=source_hash,
                    details=details, as_of=as_of, expires_at=expiry, currency=currency,
                    repository=repository)


def prepare_sales_review(
    events: Sequence[Event], *, access: WorkspaceAccess, inbox: PilotInbox,
    approved_faq_context: Mapping[str, str], conversation_id: str, as_of: datetime,
    expected_review_id: str | None = None,
    repository: EventRepository | None = None,
) -> ReviewProjection:
    """Recompute full supervised inbox replay, selecting only an eligible review."""
    try:
        from services.sales_automation.pilot import PilotInbox, replay_supervised_inbox
    except ImportError as exc:
        raise ReviewUnavailable("sales_review_dependency_unavailable") from exc
    if not isinstance(inbox, PilotInbox):
        raise ReviewUnavailable("sales_review_requires_typed_inbox")
    _scope(access, inbox.workspace_id)
    as_of = _moment(as_of)
    projection = replay_supervised_inbox(events, access=access, inbox=inbox,
                                        approved_faq_context=approved_faq_context, as_of=as_of.timestamp())
    if projection.get("send_authorized") is not False or projection.get("provider_writes") is not False:
        raise ReviewUnavailable("sales_review_authority_invalid")
    matching = [row for row in projection["reviews"] if row["conversation_id"] == conversation_id]
    if len(matching) != 1:
        raise ReviewUnavailable("sales_review_not_found")
    row = matching[0]
    if expected_review_id is not None and row["review_id"] != expected_review_id:
        raise ReviewUnavailable("sales_review_superseded")
    # "human_handoff" covers the whole lead. A row without its own handoff
    # would stage a draft while another conversation waits for a person.
    if (row["follow_up_blocker"] in {"opted_out", "outside_review_window", "superseded_conversation"}
            or (row["follow_up_blocker"] == "human_handoff" and not row["handoff"])):
        raise ReviewUnavailable("sales_review_not_actionable")
    if row["handoff"]:
        name, typ, content = "human_handoff", "crm_mutation", row["handoff"]
    elif row["follow_up_draft"] and row["consent_evidence_ref"]:
        name, typ, content = "follow_up_review", "customer_message", row["follow_up_draft"]
    elif row["draft"]:
        name, typ, content = "draft_review", "customer_message", row["draft"]
    else:
        raise ReviewUnavailable("sales_review_not_actionable")
    # A manual draft review without outreach consent never grants sending.
    last = next((event for event in events if event.event_id == row["source_event_id"]), None)
    if last is None:
        raise ReviewUnavailable("sales_review_source_missing")
    expiry = min(as_of + timedelta(hours=24),
                 datetime.fromtimestamp(last.occurred_at, timezone.utc) + timedelta(hours=24))
    source_hash = _digest({"events": _manifest(events),
                           "context": _digest(dict(approved_faq_context)), "review": row["review_id"]})
    try:
        if any(str(UUID(row[key])) != row[key] or UUID(row[key]).version != 5
               for key in ("review_id", "conversation_id")):
            raise ValueError
    except (TypeError, ValueError, AttributeError) as exc:
        raise ReviewUnavailable("sales_review_alias_invalid") from exc
    details = {"content_hash": _digest((row["review_id"], content)), "channel": inbox.channel,
               "review_id": row["review_id"], "conversation_id": row["conversation_id"],
               "consent_hash": _digest(row["consent_evidence_ref"]) if row["consent_evidence_ref"] else None}
    return _project(access, request_type=typ, action_name=name,
                    target_hash=_digest((inbox.workspace_id, inbox.inbox_id, inbox.channel, conversation_id)),
                    source_hash=source_hash, details=details, as_of=as_of, expires_at=expiry, repository=repository)


@dataclass(frozen=True)
class RecordedReviewEvent:
    """A local canonical receipt, not a decision granting execution."""

    event: Event
    receipt: AppendResult


def _local_repository(repository: EventRepository) -> None:
    if type(repository) not in (InMemoryEventRepository, JsonlEventRepository):
        raise ReviewUnavailable("review_repository_not_local")
    if type(repository) is JsonlEventRepository:
        # Refuse UNC and device names, as written or after links and mapped
        # drives resolve. A mounted network filesystem is not detected.
        try:
            names = (os.fspath(repository.path), os.path.realpath(repository.path))
        except (OSError, ValueError):
            raise ReviewUnavailable("review_repository_not_local") from None
        if any(name.replace("\\", "/").startswith("//") for name in names):
            raise ReviewUnavailable("review_repository_not_local")


def _exact_persisted(event: Event, repository: EventRepository) -> None:
    _local_repository(repository)
    saved = repository.get(event.event_id)
    if (saved is None or saved.workspace_id != event.workspace_id
            or saved.replay_hash() != event.replay_hash()):
        raise ReviewUnavailable("review_receipt_missing_or_conflicting")


def _receipt_time(value: str) -> datetime:
    try:
        return _moment(datetime.fromisoformat(value))
    except (AttributeError, TypeError, ValueError, OverflowError):
        raise ReviewUnavailable("review_time_invalid") from None


def _require_latest_campaign_budget(
    original: Event, candidate: Event, repository: EventRepository, *,
    observation: bool = False,
) -> None:
    """Check the local append history, not the proposal-specific receipt slot.

    Capture time, not review creation time, orders evidence. A later review
    of an old snapshot cannot revive it. Equal-time distinct commitments are
    ambiguous and fail closed. A proposal is also superseded by a review with
    a later cohort cutoff, or by different source evidence that neither time
    orders. Only an exact historical retry uses the prefix before its existing
    receipt; every new receipt checks the current history.
    """
    details = original.payload["details"]
    keys = ("platform", "ad_account_ref", "campaign_id")
    campaign_key = tuple(details[key] for key in keys)
    capture = candidate.payload if observation else details
    captured = _receipt_time(capture["budget_captured_at"])
    snapshot_hash = capture["budget_snapshot_hash"]
    existing = repository.get(candidate.event_id)
    retry = existing is not None and existing.replay_hash() == candidate.replay_hash()
    if observation and existing is not None and not retry:
        raise ReviewUnavailable("review_receipt_conflict")

    for event in repository.replay():
        if retry and event.event_id == candidate.event_id:
            if event.workspace_id != candidate.workspace_id or event.replay_hash() != candidate.replay_hash():
                raise ReviewUnavailable("review_receipt_conflict")
            return
        if event.workspace_id != original.workspace_id or event.source != _VERSION:
            continue
        if event.event_type == "operator.review_requested":
            if event.payload.get("request_type") != "ad_budget_change":
                continue
            evidence = event.payload.get("details")
        elif event.event_type == "operator.review_outcome_observed":
            parent = repository.get(event.payload.get("review_id"))
            if (parent is None or parent.workspace_id != original.workspace_id
                    or parent.event_type != "operator.review_requested"
                    or parent.payload.get("request_type") != "ad_budget_change"):
                raise ReviewUnavailable("review_disposition_evidence_unverifiable")
            evidence = parent.payload.get("details")
        else:
            continue
        if not isinstance(evidence, dict) or any(not evidence.get(key) for key in keys):
            raise ReviewUnavailable("review_disposition_evidence_unverifiable")
        if tuple(evidence[key] for key in keys) != campaign_key:
            continue
        if event.event_type == "operator.review_requested":
            at, commitment = evidence.get("budget_captured_at"), evidence.get("budget_snapshot_hash")
        else:
            at, commitment = event.payload.get("budget_captured_at"), event.payload.get("budget_snapshot_hash")
        if not isinstance(at, str) or not isinstance(commitment, str) or len(commitment) != 64:
            raise ReviewUnavailable("review_disposition_evidence_unverifiable")
        observed = _receipt_time(at)
        if observed > captured or (observed == captured and commitment != snapshot_hash):
            raise ReviewUnavailable("review_observation_superseded" if observation else "review_disposition_superseded")
        if observation or event.event_type != "operator.review_requested":
            continue
        # A proposal rests on the source evidence too, not only on the budget:
        # corrected costs or late refunds leave the budget snapshot unchanged.
        cutoff_text, source_hash = evidence.get("cohort_cutoff_at"), event.payload.get("source_hash")
        if not isinstance(cutoff_text, str) or not isinstance(source_hash, str) or len(source_hash) != 64:
            raise ReviewUnavailable("review_disposition_evidence_unverifiable")
        cutoff, own_cutoff = _receipt_time(cutoff_text), _receipt_time(details["cohort_cutoff_at"])
        if cutoff > own_cutoff or (observed == captured and cutoff == own_cutoff
                                   and source_hash != original.payload["source_hash"]):
            raise ReviewUnavailable("review_disposition_superseded")
    if retry:
        # A get() without a matching replay entry cannot establish history.
        raise ReviewUnavailable("review_disposition_evidence_unverifiable")


def _campaign_disposition_event(
    request: CampaignBudgetReviewRequest, *, access: WorkspaceAccess,
    expected_review_id: str, disposition: str, decided_at: datetime,
    repository: EventRepository,
) -> Event:
    _local_repository(repository)
    if disposition not in ("selected_for_manual_review", "declined"):
        raise ReviewUnavailable("review_disposition_invalid")
    original = prepare_campaign_budget_review(request, access=access)
    if original.event.event_id != expected_review_id:
        raise ReviewUnavailable("review_selection_mismatch")
    _exact_persisted(original.event, repository)
    original_payload = original.event.payload
    decided_at = _moment(decided_at)
    if not request.as_of <= decided_at < _receipt_time(original_payload["expires_at"]):
        raise ReviewUnavailable("review_disposition_outside_window")
    # A persisted review is not proof its source evidence remains actionable.
    # Re-evaluate the same independently supplied typed facts at decision time;
    # no caller-provided action/result JSON is accepted.
    current = prepare_campaign_budget_review(replace(request, as_of=decided_at), access=access)
    for field in ("policy_hash", "actor_ref", "workspace_id", "request_type", "action",
                  "target_hash", "source_hash", "details"):
        if current.event.payload[field] != original_payload[field]:
            raise ReviewUnavailable("review_disposition_superseded")
    details = original_payload["details"]
    # Do not use the review ID alone: it changes with as_of and actor. The
    # same budget observation has one disposition slot even if policy changes
    # the proposal. Freshness across observations is checked separately below;
    # this is not a provider lock or execution authority.
    intent = _digest({
        "workspace_id": access.workspace_id,
        "platform": details["platform"], "ad_account_ref": details["ad_account_ref"],
        "campaign_id": details["campaign_id"],
        "budget_observation_hash": request.budget.reference.snapshot_hash,
    })
    event = Event(
        event_id="managed-disposition:" + intent, workspace_id=access.workspace_id,
        aggregate_type="operator_review", aggregate_id=expected_review_id,
        event_type="operator.review_disposition_recorded", schema_version=1,
        occurred_at=decided_at.timestamp(), causation_id=expected_review_id,
        correlation_id=expected_review_id, source=_VERSION,
        payload={
            "intent_hash": intent, "review_id": expected_review_id,
            "review_hash": original.event.replay_hash(),
            "actor_ref": original_payload["actor_ref"], "disposition": disposition,
            "decided_at": decided_at.isoformat(), "expires_at": original_payload["expires_at"],
            "target_hash": original_payload["target_hash"],
            "approval_status": "blocked_by_policy", "execution_authorized": False,
            "review_only": True, "provider_mutations": False,
        },
    )
    _require_latest_campaign_budget(original.event, event, repository)
    return event


def record_campaign_review_disposition(
    request: CampaignBudgetReviewRequest, *, access: WorkspaceAccess,
    expected_review_id: str, disposition: str, decided_at: datetime,
    repository: EventRepository,
) -> RecordedReviewEvent:
    """Record a human checklist disposition; never approve or execute an ad.

    Only the exact persisted review, original actor and still-actionable typed
    sources are eligible. The immutable semantic slot rejects conflicting
    choices or another review of the same proposal. One trusted local writer;
    there is no multi-process transaction or provider dispatch.
    """
    event = _campaign_disposition_event(
        request, access=access, expected_review_id=expected_review_id,
        disposition=disposition, decided_at=decided_at, repository=repository,
    )
    receipt = _record(event, repository)
    assert receipt is not None
    return RecordedReviewEvent(event, receipt)


def record_campaign_budget_observation(
    request: CampaignBudgetReviewRequest, *, access: WorkspaceAccess,
    expected_review_id: str, expected_disposition_id: str,
    observed_budget: ReviewedCampaignBudget, observed_at: datetime,
    repository: EventRepository,
) -> RecordedReviewEvent:
    """Record a separately reviewed budget state, not who changed it or why.

    A later typed snapshot must be independently reviewed, within the original
    fresh review window, and pass the same full campaign controls. No provider
    read, write or assertion of human action, attribution, or financial lift.
    """
    _local_repository(repository)
    original = prepare_campaign_budget_review(request, access=access)
    if original.event.event_id != expected_review_id:
        raise ReviewUnavailable("review_selection_mismatch")
    _exact_persisted(original.event, repository)
    prior = repository.get(expected_disposition_id)
    if (prior is None or prior.workspace_id != access.workspace_id
            or prior.event_type != "operator.review_disposition_recorded"
            or prior.payload.get("review_id") != expected_review_id
            or prior.payload.get("disposition") != "selected_for_manual_review"):
        raise ReviewUnavailable("review_disposition_missing_or_conflicting")
    # Reconstruct and verify the canonical disposition, rather than trusting
    # a caller-supplied boolean or a record with spoofed approval state.
    selected = _campaign_disposition_event(
        request, access=access, expected_review_id=expected_review_id,
        disposition="selected_for_manual_review",
        decided_at=_receipt_time(prior.payload.get("decided_at")), repository=repository,
    )
    if selected.event_id != expected_disposition_id:
        raise ReviewUnavailable("review_disposition_missing_or_conflicting")
    _exact_persisted(selected, repository)

    from backend.optimization.campaign_budget_review import (
        ReviewedCampaignBudget, budget_snapshot_hash, campaign_coverage_hash, review_campaign_budget,
    )
    observed_at = _moment(observed_at)
    decided_at = _receipt_time(selected.payload["decided_at"])
    if not decided_at < observed_at < _receipt_time(selected.payload["expires_at"]):
        raise ReviewUnavailable("review_observation_outside_window")
    if not isinstance(observed_budget, ReviewedCampaignBudget) or observed_budget.scope != request.scope:
        raise ReviewUnavailable("review_observation_scope_mismatch")
    # Existing full campaign review must certify the new evidence, including
    # exact money, independent whole-campaign roster and fresh cohort controls.
    # Distinct identifiers and document references prevent re-labeling the
    # original evidence as a post-disposition observation.
    budget_ref, coverage_ref = observed_budget.reference, observed_budget.coverage_reference
    original_refs = [request.budget.reference, request.budget.coverage_reference]
    for item in request.source_reviews.values():
        original_refs.extend((item.source_reference, item.review_reference))
    try:
        if (coverage_ref is None or any(ref is None for ref in original_refs)
                or not decided_at < _receipt_time(budget_ref.captured_at) <= observed_at
                or not _receipt_time(budget_ref.captured_at) <= _receipt_time(coverage_ref.captured_at) <= observed_at
                or any(new.evidence_id == old.evidence_id or new.document_ref == old.document_ref
                       or new.snapshot_hash == old.snapshot_hash
                       for new in (budget_ref, coverage_ref) for old in original_refs)
                or budget_ref.snapshot_hash != budget_snapshot_hash(observed_budget)
                or coverage_ref.snapshot_hash != campaign_coverage_hash(observed_budget)):
            raise ReviewUnavailable("review_observation_evidence_unverified")
    except (AttributeError, TypeError, ValueError, ArithmeticError):
        raise ReviewUnavailable("review_observation_evidence_unverified") from None

    verified = review_campaign_budget(replace(request, budget=observed_budget, as_of=observed_at))
    if (verified.get("blockers") or verified.get("execution_authorized") is not False
            or verified.get("economics_evidence") != "operator_reviewed_campaign_events"
            or verified.get("campaign_product_coverage") != "operator_reviewed_single_product_through_period_and_budget_capture"):
        raise ReviewUnavailable("review_observation_evidence_unverified")
    details = original.event.payload["details"]
    amount = observed_budget.daily_budget.amount
    proposed = Decimal(details["proposed"])
    if amount != amount.quantize(Decimal(".01")) or amount < 0 or amount >= Decimal("1e12"):
        raise ReviewUnavailable("review_observation_evidence_unverified")
    event = Event(
        event_id="managed-observation:" + selected.payload["intent_hash"],
        workspace_id=access.workspace_id, aggregate_type="operator_review",
        aggregate_id=expected_review_id, event_type="operator.review_outcome_observed",
        schema_version=1, occurred_at=observed_at.timestamp(),
        causation_id=selected.event_id, correlation_id=expected_review_id, source=_VERSION,
        payload={
            "intent_hash": selected.payload["intent_hash"], "review_id": expected_review_id,
            "disposition_id": selected.event_id, "disposition_hash": selected.replay_hash(),
            "actor_ref": selected.payload["actor_ref"], "target_hash": selected.payload["target_hash"],
            "currency": details["currency"], "proposed": details["proposed"], "observed": str(amount),
            "observation": "matching_proposal" if amount == proposed else "different_observed_budget",
            "budget_evidence_hash": _digest(budget_ref.to_dict()),
            "coverage_evidence_hash": _digest(coverage_ref.to_dict()),
            "budget_captured_at": _receipt_time(budget_ref.captured_at).isoformat(),
            "budget_snapshot_hash": budget_ref.snapshot_hash,
            "observed_at": observed_at.isoformat(), "operator_action_verified": False,
            "incremental_lift": None, "approval_status": "blocked_by_policy",
            "execution_authorized": False, "review_only": True, "provider_mutations": False,
        },
    )
    # Reconstructing the disposition validates its historical prefix only.
    # A new observation must independently check the entire current campaign
    # history; an exact retry remains bound to its original append prefix.
    _require_latest_campaign_budget(original.event, event, repository, observation=True)
    receipt = _record(event, repository)
    assert receipt is not None
    return RecordedReviewEvent(event, receipt)
