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
from typing import Any, Mapping, Sequence, TYPE_CHECKING

from backend.contracts.events import Event
from backend.economics.kernel import Money
from backend.events.repository import AppendResult, EventRepository, InMemoryEventRepository, JsonlEventRepository
from backend.identity.repository import OWNER_TYPE
from backend.identity.roles import INTERNAL_OPERATOR
from backend.identity.workspaces import WorkspaceAccess
from evaluation.companyos.approval_ledger import ApprovalBudgetCap, ApprovalEvidence, ApprovalRequest, default_approval_policies, make_request
from evaluation.companyos.resource_execution_governor import ExecutionDecisionRequest, ExecutionDecisionResult, evaluate_execution_request
from .cockpit_models import CockpitAction

if TYPE_CHECKING:
    from backend.optimization.campaign_budget_review import CampaignBudgetReviewRequest
    from services.sales_automation.pilot import PilotInbox

_VERSION = "managed-review-intake-v1"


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
    if type(repository) not in (InMemoryEventRepository, JsonlEventRepository):
        raise ReviewUnavailable("review_repository_not_local")
    existing = repository.get(event.event_id)
    if existing is not None:
        if existing.workspace_id != event.workspace_id or existing.replay_hash() != event.replay_hash():
            raise ReviewUnavailable("review_receipt_conflict")
        return AppendResult(event.event_id, False, True)
    result = repository.append(event)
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
    is_ad = request_type == "ad_budget_change"
    governor = evaluate_execution_request(ExecutionDecisionRequest(
        request_id=review_id, action_type="scale_ad_budget" if is_ad else "send_sales_outreach",
        domain="ads_content" if is_ad else "sales", owner_department="finance" if is_ad else "sales",
        workspace_id=access.workspace_id, resource_type="ad_spend" if is_ad else "sales_outreach_capacity",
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
                 *(_moment(datetime.fromisoformat(ref.valid_until.replace("Z", "+00:00"))) for ref in refs))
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
    if row["follow_up_blocker"] in {"opted_out", "outside_review_window", "superseded_conversation"}:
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
