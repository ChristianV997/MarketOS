"""Read-only, reviewed canonical facts -> existing scoped contribution statement.

No source is fetched; review manifests attest externally reconciled controls.
Event rows alone (including manual imports) never certify completeness. This
adapter neither persists a parallel ledger nor derives causal campaign lift.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Any, Mapping, Sequence
from zoneinfo import ZoneInfo

from backend.contracts.events import Event
from backend.economics.kernel import EvidenceRef, Money, realized_contribution
from backend.experiments.envelope import CommercialRunEnvelope
from backend.metrics.attribution import reconcile_revenue

from .contribution_profit import _reconcile_statement, _reviewable_source_type, _save
from .schemas import ContributionProfitResult, ContributionScope

EVENT_ROLES = {
    "PaymentCaptured": "payments", "payment_captured": "payments",
    "RefundIssued": "refunds", "refund_issued": "refunds",
    "ChargebackOpened": "chargebacks", "chargeback_opened": "chargebacks",
    "PaymentFeeObserved": "payment_fees", "payment_fee_observed": "payment_fees",
    "SupplierCostObserved": "supplier_costs", "supplier_cost_observed": "supplier_costs",
    "OtherVariableCostObserved": "other_variable_costs", "other_variable_cost_observed": "other_variable_costs",
    "AdSpendObserved": "spend", "ad_spend_observed": "spend",
    "AttributionClaimObserved": "claims", "attribution_claim_observed": "claims",
    "LeadQualified": "leads", "lead_qualified_observed": "leads",
}
REQUIRED_ROLES = frozenset(EVENT_ROLES.values()) - {"leads"}
_TRANSACTION_ROLES = {"payments", "refunds", "chargebacks", "payment_fees"}
_COST_ROLES = {"supplier_costs", "other_variable_costs"}
_COHORT_CUTOFF_ROLES = frozenset({"refunds", "chargebacks", "payment_fees", *_COST_ROLES})
_MAX_EVENTS = 50_000


class ReviewedEventError(ValueError):
    """Stable non-reflective failure code; never contains raw row contents."""
    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class ReviewedEventSource:
    """An independent control receipt for a complete source group.

    The reviewer attests count/amount and source scope after checking the
    external document, not merely a count calculated from imported rows.
    `event_hashes` is the exact set of canonical event IDs and replay hashes.
    The review reference snapshot hash must equal `source_review_hash`.
    """
    scope: ContributionScope
    source: str
    source_reference: EvidenceRef
    review_reference: EvidenceRef
    event_hashes: tuple[tuple[str, str], ...]
    expected_count: int
    expected_amount: Money | None
    campaign_key: tuple[str, str, str] | None = None
    # Exclusive UTC-aware cutoff for independently reviewed order-linked
    # costs and reversals, while the capture/spend cohort remains the period.
    cohort_cutoff_at: str | None = None


@dataclass(frozen=True)
class ReviewedOrderLineage:
    """Private opt-in order observation, not a client-facing diagnostic.

    Identifiers are the exact independently reviewed canonical aliases. A
    correlation is complete only when every capture for this order carries
    the same explicit conversation and the reviewed lead predates capture.
    Retained status reuses the authoritative cohort reducer, not a new total.
    """

    order_id: str
    merchant_provider: str
    merchant_account_ref: str
    conversation_id: str | None
    lead_id: str | None
    lead_occurred_at: float | None
    first_capture_at: float
    last_capture_at: float
    retained_positive_net_capture: bool
    cohort_cutoff_at: str | None
    capture_refs: tuple[tuple[str, str], ...]
    reversal_refs: tuple[tuple[str, str], ...]
    capture_sources: tuple[str, ...]


@dataclass(frozen=True)
class ReviewedEventAggregation:
    statement: Mapping[str, Any] | None
    blockers: tuple[str, ...]
    diagnostics: Mapping[str, Any]
    # Never copied into contribution result diagnostics. Callers must opt in
    # explicitly and protect access before consuming order/lead relationships.
    order_lineage: tuple[ReviewedOrderLineage, ...] = ()


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True).encode()).hexdigest()


def source_review_hash(role: str, review: ReviewedEventSource) -> str:
    """Bind controls, scope, source and exact row identities to the reviewer receipt."""
    reviewer = review.review_reference.to_dict()
    reviewer.pop("snapshot_hash", None)
    manifest = {
        "role": role, "scope": review.scope.to_dict(), "source": review.source,
        "source_reference": review.source_reference.to_dict(), "review_reference": reviewer,
        "event_hashes": sorted(review.event_hashes), "expected_count": review.expected_count,
        "expected_amount": review.expected_amount.to_dict() if review.expected_amount is not None else None,
        "campaign_key": review.campaign_key,
    }
    # Preserve exact historical review fingerprints when no cutoff was attested.
    if review.cohort_cutoff_at is not None:
        manifest["cohort_cutoff_at"] = review.cohort_cutoff_at
    return _digest(manifest)


def _id(value: Any) -> str:
    if (not isinstance(value, str) or not value.strip() or len(value) > 256
            or value != value.strip() or any(ord(c) < 32 for c in value)):
        raise ReviewedEventError("invalid_identity")
    return value


def _hex_digest(value: Any) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _amount(value: Any, currency: str) -> Money:
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise ReviewedEventError("invalid_amount")
    try:
        money = Money(value, currency, tax_inclusion_state="exclusive")
        if money.amount < 0 or money.amount >= Decimal("1e15") or money.amount.as_tuple().exponent < -8:
            raise ValueError("invalid amount")
    except (ValueError, ArithmeticError, TypeError):
        raise ReviewedEventError("invalid_amount") from None
    return money


def _zero(scope: ContributionScope) -> Money:
    return Money(0, scope.currency, tax_inclusion_state="exclusive")


def _aware_instant(value: Any) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ReviewedEventError("invalid_cohort_cutoff_timestamp")
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if moment.tzinfo is None or moment.utcoffset() is None:
            raise ValueError("aware timestamp required")
        return moment.astimezone(timezone.utc)
    except (ValueError, TypeError, OverflowError):
        raise ReviewedEventError("invalid_cohort_cutoff_timestamp") from None


def _period_close(scope: ContributionScope) -> datetime:
    return datetime.combine(date.fromisoformat(scope.period_end), time.min,
                            tzinfo=ZoneInfo(scope.timezone)).astimezone(timezone.utc)


def _source_cutoff(role: str, review: ReviewedEventSource) -> datetime | None:
    if review.cohort_cutoff_at is None:
        return None
    if role not in _COHORT_CUTOFF_ROLES:
        raise ReviewedEventError("unexpected_cohort_cutoff_role")
    cutoff = _aware_instant(review.cohort_cutoff_at)
    if cutoff <= _period_close(review.scope):
        raise ReviewedEventError("cohort_cutoff_must_follow_period_close")
    # Both export observation and the independent control review must be
    # after the coverage cutoff; neither is the economic event occurrence.
    observed = _aware_instant(review.source_reference.captured_at)
    reviewed = _aware_instant(review.review_reference.captured_at)
    if not cutoff <= observed <= reviewed:
        raise ReviewedEventError("cohort_cutoff_source_or_review_predates_coverage")
    # Coverage cannot have been observed yet if the review is later than now.
    if reviewed > datetime.now(timezone.utc):
        raise ReviewedEventError("cohort_cutoff_or_review_in_future")
    return cutoff


def _scope_matches(event: Event, scope: ContributionScope, *, monetary: bool,
                   cutoff: datetime | None = None) -> bool:
    try:
        moment = datetime.fromtimestamp(event.occurred_at, timezone.utc)
        event_day = moment.astimezone(ZoneInfo(scope.timezone)).date()
        payload = event.payload
        return (
            event.workspace_id == scope.workspace_id
            and payload.get("workspace_id", scope.workspace_id) == scope.workspace_id
            and payload.get("product_name") == scope.product_name
            and date.fromisoformat(scope.period_start) <= event_day
            and (moment < cutoff if cutoff is not None else event_day < date.fromisoformat(scope.period_end))
            and (not monetary or (payload.get("currency") == scope.currency and payload.get("tax_basis") == scope.tax_basis))
        )
    except (ValueError, OverflowError, OSError, TypeError):
        return False


def _review_time_complete(review: ReviewedEventSource) -> bool:
    try:
        moment = datetime.fromisoformat(review.review_reference.captured_at.replace("Z", "+00:00"))
        if moment.tzinfo is None:
            return False
        return moment.astimezone(ZoneInfo(review.scope.timezone)).date() >= date.fromisoformat(review.scope.period_end)
    except (ValueError, TypeError, OverflowError, AttributeError):
        return False


def _captured_after(reference: EvidenceRef, reviewed: datetime) -> bool:
    """A declared capture time later than the review, or one that cannot be read."""
    if not reference.captured_at:
        return False
    try:
        return _aware_instant(reference.captured_at) > reviewed
    except ReviewedEventError:
        return True


def _check_unexpired(reference: EvidenceRef, reviewed: datetime) -> None:
    """A declared expiry must be readable and later than the review."""
    if not reference.valid_until:
        return
    try:
        expires = _aware_instant(reference.valid_until)
    except ReviewedEventError:
        raise ReviewedEventError("evidence_expired_at_review") from None
    if reviewed >= expires:
        raise ReviewedEventError("evidence_expired_at_review")


def _check_row_chronology(event: Event, ref: EvidenceRef, source_ref: EvidenceRef, reviewed: datetime) -> None:
    """event <= row capture <= source capture <= review < expiry; absent capture times are skipped."""
    try:
        occurred = datetime.fromtimestamp(event.occurred_at, timezone.utc)
    except (ValueError, OverflowError, OSError, TypeError):
        raise ReviewedEventError("event_scope_mismatch") from None
    # The caller has already checked that a declared source capture is readable.
    snapshot = _aware_instant(source_ref.captured_at) if source_ref.captured_at else None
    if _captured_after(ref, reviewed):
        raise ReviewedEventError("row_captured_after_review")
    captured = _aware_instant(ref.captured_at) if ref.captured_at else None
    if captured is not None and captured < occurred:
        raise ReviewedEventError("row_captured_before_event")
    if captured is not None and snapshot is not None and captured > snapshot:
        raise ReviewedEventError("row_captured_after_source")
    if occurred > (snapshot or reviewed):
        raise ReviewedEventError("event_after_source_or_review")
    _check_unexpired(ref, reviewed)


def _row_reference(event: Event, source_ref: EvidenceRef, reviewed: datetime) -> None:
    try:
        ref = EvidenceRef.from_dict(event.payload["evidence_ref"])
    except (KeyError, ValueError, TypeError):
        raise ReviewedEventError("invalid_row_evidence") from None
    # Fixture/simulated observations cannot be upgraded by a caller's review flag.
    if (ref.evidence_state not in {"observed", "verified"} or not _reviewable_source_type(ref.source_type)
            or not ref.document_ref or ref.document_ref != source_ref.document_ref
            or not _hex_digest(ref.snapshot_hash)
            or event.payload.get("evidence_class") not in {None, "manual", "observed"}
            or (event.metadata.get("import_mode") is not None
                and not _reviewable_source_type(event.metadata.get("import_mode")))
            or event.metadata.get("synthetic") not in (None, False)
            or event.payload.get("live_authority") is True or event.metadata.get("live_authority") is True):
        raise ReviewedEventError("unreviewable_row_evidence")
    _check_row_chronology(event, ref, source_ref, reviewed)


def _campaign_key(event: Event) -> tuple[str, str, str]:
    return (_id(event.payload.get("platform")), _id(event.payload.get("ad_account_ref")), _id(event.payload.get("campaign_id")))


def validate_reviewed_event_source(
    role: str, review: ReviewedEventSource, events: Sequence[Event],
) -> tuple[Event, ...]:
    """Validate a source-bound manifest and return unique rows, no writes."""
    if role not in REQUIRED_ROLES | {"leads"} or not isinstance(review, ReviewedEventSource):
        raise ReviewedEventError("invalid_review_role")
    if not isinstance(review.scope, ContributionScope) or not isinstance(review.source, str) or not review.source:
        raise ReviewedEventError("invalid_review_scope")
    if type(review.expected_count) is not int or not 0 <= review.expected_count <= _MAX_EVENTS:
        raise ReviewedEventError("invalid_control_count")
    if not isinstance(review.event_hashes, tuple) or any(
        not isinstance(pair, tuple) or len(pair) != 2 or not isinstance(pair[0], str)
        or not pair[0] or not _hex_digest(pair[1]) for pair in review.event_hashes
    ):
        raise ReviewedEventError("invalid_manifest_row_hashes")
    if len(events) > _MAX_EVENTS or len(review.event_hashes) > _MAX_EVENTS:
        raise ReviewedEventError("source_limit_exceeded")
    source, reviewer = review.source_reference, review.review_reference
    if not isinstance(source, EvidenceRef) or not isinstance(reviewer, EvidenceRef):
        raise ReviewedEventError("invalid_review_reference")
    if (source.evidence_state not in {"observed", "verified"} or not _reviewable_source_type(source.source_type)
            or reviewer.evidence_state != "verified" or not reviewer.human_confirmed
            or not _reviewable_source_type(reviewer.source_type) or not source.document_ref or not reviewer.document_ref
            or source.evidence_id == reviewer.evidence_id or source.document_ref == reviewer.document_ref
            or not _hex_digest(source.snapshot_hash) or not _review_time_complete(review)):
        raise ReviewedEventError("independent_review_missing")
    cutoff = _source_cutoff(role, review)
    # _review_time_complete has already proved this timestamp is timezone-aware.
    reviewed = _aware_instant(reviewer.captured_at)
    if reviewed > datetime.now(timezone.utc):
        raise ReviewedEventError("review_in_future")
    if _captured_after(source, reviewed):
        raise ReviewedEventError("source_captured_after_review")
    _check_unexpired(source, reviewed)
    _check_unexpired(reviewer, reviewed)
    monetary = role != "leads"
    if monetary:
        if (not isinstance(review.expected_amount, Money) or review.expected_amount.currency != review.scope.currency
                or review.expected_amount.tax_inclusion_state != "exclusive"):
            raise ReviewedEventError("control_amount_missing_or_scope_mismatch")
        _amount(review.expected_amount.amount, review.scope.currency)
    elif review.expected_amount is not None:
        raise ReviewedEventError("unexpected_lead_amount")
    if review.campaign_key is not None:
        if not isinstance(review.campaign_key, tuple) or len(review.campaign_key) != 3:
            raise ReviewedEventError("invalid_campaign_scope")
        for item in review.campaign_key:
            _id(item)
    if reviewer.snapshot_hash != source_review_hash(role, review):
        raise ReviewedEventError("review_manifest_hash_mismatch")

    unique: dict[str, Event] = {}
    row_evidence_ids: set[str] = set()
    business_ids: set[Any] = set()
    total = _zero(review.scope)
    for event in events:
        if not isinstance(event, Event) or EVENT_ROLES.get(event.event_type) != role or event.source != review.source:
            raise ReviewedEventError("unexpected_source_event")
        if not _scope_matches(event, review.scope, monetary=monetary, cutoff=cutoff):
            raise ReviewedEventError("event_scope_mismatch")
        if review.campaign_key is not None and _campaign_key(event) != review.campaign_key:
            raise ReviewedEventError("event_campaign_scope_mismatch")
        _row_reference(event, source, reviewed)
        previous = unique.get(event.event_id)
        if previous is not None:
            if previous.replay_hash() != event.replay_hash():
                raise ReviewedEventError("conflicting_event_id")
            continue
        ref_id = _id(event.payload["evidence_ref"]["evidence_id"])
        if ref_id in row_evidence_ids:
            raise ReviewedEventError("duplicate_row_evidence")
        row_evidence_ids.add(ref_id)
        if role in _TRANSACTION_ROLES:
            business_id = _transaction_key(event)
        elif role in _COST_ROLES:
            business_id = _id(event.payload.get("cost_id"))
        elif role in {"spend", "claims"}:
            business_id = (_campaign_key(event), _id(event.payload.get("spend_id" if role == "spend" else "claim_id")))
        else:
            business_id = _id(event.payload.get("lead_id"))
        if business_id in business_ids:
            raise ReviewedEventError("duplicate_transaction_identity" if role in _TRANSACTION_ROLES else "duplicate_business_identity")
        business_ids.add(business_id)
        unique[event.event_id] = event
        if monetary:
            total += _amount(event.payload.get("amount"), review.scope.currency)
    exact = tuple(sorted((event.event_id, event.replay_hash()) for event in unique.values()))
    if exact != tuple(sorted(review.event_hashes)):
        raise ReviewedEventError("reviewed_row_hash_set_mismatch")
    if len(unique) != review.expected_count:
        raise ReviewedEventError("control_count_mismatch")
    if monetary and total.amount != review.expected_amount.amount:
        raise ReviewedEventError("control_amount_mismatch")
    return tuple(unique[key] for key in sorted(unique))


def _transaction_key(event: Event, *, capture: bool = False) -> tuple[str, str, str]:
    payload = event.payload
    return (_id(payload.get("provider")), _id(payload.get("merchant_account_ref")),
            _id(payload.get("capture_transaction_id" if capture else "transaction_id")))


def _order_id(event: Event) -> str:
    return _id(event.payload.get("order_id"))


def _aggregation(scope: ContributionScope, events: Sequence[Event], reviews: Mapping[str, ReviewedEventSource], *, campaign_key: tuple[str, str, str] | None, include_order_lineage: bool = False) -> ReviewedEventAggregation:
    if not isinstance(scope, ContributionScope) or not isinstance(reviews, Mapping) or len(events) > _MAX_EVENTS:
        raise ReviewedEventError("invalid_aggregation_input")
    if set(reviews) - (REQUIRED_ROLES | {"leads"}) or REQUIRED_ROLES - set(reviews):
        raise ReviewedEventError("required_source_coverage_missing")
    groups: dict[str, list[Event]] = {role: [] for role in reviews}
    ids: dict[str, str] = {}
    for event in events:
        if not isinstance(event, Event) or EVENT_ROLES.get(event.event_type) not in groups:
            raise ReviewedEventError("unsupported_event_or_unreviewed_role")
        h = event.replay_hash()
        if event.event_id in ids and ids[event.event_id] != h:
            raise ReviewedEventError("conflicting_event_id")
        ids[event.event_id] = h
        groups[EVENT_ROLES[event.event_type]].append(event)

    validated: dict[str, tuple[Event, ...]] = {}
    for role, review in reviews.items():
        if not isinstance(review, ReviewedEventSource) or review.scope != scope or review.campaign_key != campaign_key:
            raise ReviewedEventError(f"{role}:review_scope_mismatch")
        try:
            validated[role] = validate_reviewed_event_source(role, review, groups[role])
        except ReviewedEventError as exc:
            raise ReviewedEventError(f"{role}:{exc.code}") from None
    cutoffs = {role: _source_cutoff(role, reviews[role]) for role in _COHORT_CUTOFF_ROLES}
    present_cutoffs = {value for value in cutoffs.values() if value is not None}
    if present_cutoffs and (len(present_cutoffs) != 1 or None in cutoffs.values()):
        raise ReviewedEventError("cohort_cutoff_incomplete_or_mismatched")
    cohort_cutoff = next(iter(present_cutoffs), None)
    period_close = _period_close(scope)
    payment_review, claim_review = reviews["payments"], reviews["claims"]
    if (payment_review.source_reference.evidence_id == claim_review.source_reference.evidence_id
            or payment_review.source_reference.document_ref == claim_review.source_reference.document_ref
            or payment_review.review_reference.evidence_id == claim_review.review_reference.evidence_id
            or payment_review.review_reference.document_ref == claim_review.review_reference.document_ref):
        raise ReviewedEventError("payment_and_platform_evidence_not_independent")

    captures: dict[tuple[str, str, str], Event] = {}
    transaction_ids: set[tuple[str, str, str]] = set()
    order_totals: dict[str, Money] = {}
    order_capture_sources: dict[str, tuple[str, str]] = {}
    order_remaining: dict[str, Money] = {}
    order_remaining_at_close: dict[str, Money] = {}
    capture_remaining: dict[tuple[str, str, str], Money] = {}
    lead_correlations: dict[str, set[str]] = {}
    first_capture_times: dict[str, float] = {}
    lineage_captures: dict[str, list[Event]] = {}
    lineage_reversals: dict[str, list[Event]] = {}
    for role in ("payments", "refunds", "chargebacks", "payment_fees"):
        for event in validated[role]:
            key = _transaction_key(event)
            if key in transaction_ids:
                raise ReviewedEventError("duplicate_transaction_identity")
            transaction_ids.add(key)
            order = _order_id(event)
            amount = _amount(event.payload.get("amount"), scope.currency)
            if event.payload.get("status") != "succeeded":
                raise ReviewedEventError("unsettled_transaction")
            if role == "payments":
                if amount.amount <= 0:
                    raise ReviewedEventError("nonpositive_capture")
                # A namespaced business order can appear in two processor
                # exports for the same underlying receipt (e.g. storefront
                # and payment processor). Distinct local transaction IDs do
                # not establish independent payments. Without an explicit
                # primary-source selection or independent split-tender
                # proof, do not guess which capture to count.
                source = key[:2]
                previous_source = order_capture_sources.setdefault(order, source)
                if previous_source != source:
                    raise ReviewedEventError("ambiguous_order_capture_source")
                captures[key] = event
                if include_order_lineage:
                    lineage_captures.setdefault(order, []).append(event)
                order_totals[order] = order_totals.get(order, _zero(scope)) + amount
                order_remaining[order] = order_remaining.get(order, _zero(scope)) + amount
                order_remaining_at_close[order] = order_remaining_at_close.get(order, _zero(scope)) + amount
                capture_remaining[key] = amount
                first_capture_times[order] = min(event.occurred_at, first_capture_times.get(order, event.occurred_at))
                if event.correlation_id:
                    lead_correlations.setdefault(order, set()).add(_id(event.correlation_id))
            else:
                linked = _transaction_key(event, capture=True)
                capture = captures.get(linked)
                if capture is None or _order_id(capture) != order or capture.occurred_at > event.occurred_at:
                    raise ReviewedEventError("orphan_or_mismatched_capture_link")
                if role in {"refunds", "chargebacks"}:
                    if include_order_lineage:
                        lineage_reversals.setdefault(order, []).append(event)
                    capture_remaining[linked] -= amount
                    order_remaining[order] -= amount
                    if event.occurred_at < period_close.timestamp():
                        order_remaining_at_close[order] -= amount
                    if capture_remaining[linked].amount < 0:
                        raise ReviewedEventError("reversals_exceed_linked_capture")

    covered_fees = {_transaction_key(event, capture=True) for event in validated["payment_fees"]}
    if set(captures) - covered_fees:
        raise ReviewedEventError("per_capture_fee_coverage_missing")

    cost_ids: set[str] = set()
    for role in sorted(_COST_ROLES):
        coverage: set[str] = set()
        for event in validated[role]:
            order = _order_id(event)
            cost_id = _id(event.payload.get("cost_id"))
            if cost_id in cost_ids or order not in order_totals:
                raise ReviewedEventError("duplicate_or_orphan_cost")
            cost_ids.add(cost_id)
            coverage.add(order)
        if set(order_totals) - coverage:
            raise ReviewedEventError("per_order_cost_coverage_missing")

    spend_campaigns: dict[tuple[str, str, str], Money] = {}
    spend_ids: set[tuple[tuple[str, str, str], str]] = set()
    for event in validated["spend"]:
        key = _campaign_key(event)
        identity = (key, _id(event.payload.get("spend_id")))
        if identity in spend_ids:
            raise ReviewedEventError("duplicate_spend_identity")
        spend_ids.add(identity)
        spend_campaigns[key] = spend_campaigns.get(key, _zero(scope)) + _amount(event.payload.get("amount"), scope.currency)
    claims_by_order: dict[str, dict[str, Money]] = {}
    claim_ids: set[tuple[tuple[str, str, str], str]] = set()
    for event in validated["claims"]:
        order = _order_id(event)
        key = _campaign_key(event)
        identity = (key, _id(event.payload.get("claim_id")))
        if (identity in claim_ids or order not in order_totals or key not in spend_campaigns
                or event.occurred_at < first_capture_times[order]
                or (_amount(event.payload.get("amount"), scope.currency).amount > 0 and spend_campaigns[key].amount <= 0)):
            raise ReviewedEventError("duplicate_or_orphan_platform_claim")
        claim_ids.add(identity)
        campaign = _digest(key)
        per_order = claims_by_order.setdefault(order, {})
        if campaign in per_order:
            raise ReviewedEventError("duplicate_order_campaign_claim")
        per_order[campaign] = _amount(event.payload.get("amount"), scope.currency)

    # Existing attribution helper caps each real order individually before
    # aggregate reconciliation: unrelated organic revenue cannot hide a
    # different order's cross-platform overclaim.
    capped_campaigns: dict[str, Decimal] = {}
    ambiguous_orders = 0
    for order, claims in claims_by_order.items():
        if len(claims) > 1:
            ambiguous_orders += 1
        result = reconcile_revenue({key: float(money.amount) for key, money in claims.items()}, float(order_totals[order].amount))
        for campaign, value in result.per_campaign_revenue.items():
            capped_campaigns[campaign] = capped_campaigns.get(campaign, Decimal(0)) + Decimal(str(value))

    leads: dict[str, tuple[str, float]] = {}
    lead_ids: set[str] = set()
    for event in validated.get("leads", ()):
        lead, conversation = _id(event.payload.get("lead_id")), _id(event.payload.get("conversation_id"))
        if lead in lead_ids or conversation in leads:
            raise ReviewedEventError("duplicate_lead_identity")
        lead_ids.add(lead)
        leads[conversation] = (lead, event.occurred_at)
    linked = 0
    ambiguous_lead_links = 0
    for order, correlations in lead_correlations.items():
        if len(correlations) != 1:
            ambiguous_lead_links += 1
            continue
        match = leads.get(next(iter(correlations)))
        # Correlation is a reviewed lineage hint only; not causal attribution.
        first_capture = first_capture_times[order]
        if match and match[1] <= first_capture and order_remaining[order].amount > 0:
            linked += 1

    field_roles = {
        "campaign_revenue": "claims", "ground_truth_revenue": "payments", "actual_spend": "spend",
        "actual_orders": "payments", "refunds": "refunds", "chargebacks": "chargebacks",
        "supplier_costs": "supplier_costs", "payment_fees": "payment_fees",
        "other_variable_costs": "other_variable_costs",
    }
    statement = {
        "scope": scope.to_dict(),
        "campaign_revenue": {k: float(v) for k, v in sorted(capped_campaigns.items())},
        "actual_orders": sum(m.amount > 0 for m in order_remaining.values()),
        **{field: float(reviews[role].expected_amount.amount) for field, role in field_roles.items()
           if field not in {"campaign_revenue", "actual_orders"}},
        "evidence": {field: {"scope": scope.to_dict(), "reference": reviews[role].review_reference.to_dict()}
                     for field, role in field_roles.items()},
    }
    historical = {role: _zero(scope) for role in _COHORT_CUTOFF_ROLES}
    for role in historical:
        for event in validated[role]:
            if event.occurred_at < period_close.timestamp():
                historical[role] += _amount(event.payload.get("amount"), scope.currency)
    historical_net, historical_profit = realized_contribution(
        reviews["payments"].expected_amount, refunds=historical["refunds"], chargebacks=historical["chargebacks"],
        payment_fees=historical["payment_fees"], supplier_costs=historical["supplier_costs"],
        other_variable_costs=historical["other_variable_costs"], ad_spend=reviews["spend"].expected_amount,
    )
    cutoff_text = cohort_cutoff.isoformat() if cohort_cutoff else None
    if cutoff_text is not None:
        # A generic historical statement adapter must not silently consume
        # cohort totals as if all debits occurred in the original period.
        statement["cohort_cutoff_at"] = cutoff_text
    if campaign_key is not None:
        statement["campaign_scope"] = list(campaign_key)  # product reconciler rejects this separate projection
    diagnostics = {
        "cohort_coverage_complete_through_cutoff": cutoff_text is not None,
        "cohort_cutoff_at": cutoff_text,
        "cohort_measurement_basis": ("reviewed_capture_cohort_through_cutoff" if cutoff_text
                                     else "reviewed_historical_period_flow"),
        "historical_period_flow": {
            "basis": "original_scoped_capture_period_not_full_business_accounting_ledger",
            "gross_captured_revenue": str(reviews["payments"].expected_amount.amount),
            "ad_spend": str(reviews["spend"].expected_amount.amount),
            **{role: str(historical[role].amount) for role in sorted(historical)},
            "net_receipts": str(historical_net.amount),
            "contribution_profit": str(historical_profit.amount),
            "retained_paid_receipt_linked_orders": sum(m.amount > 0 for m in order_remaining_at_close.values()),
        },
        "reviewed_sources": {role: reviews[role].review_reference.evidence_id for role in sorted(reviews)},
        "verified_source_counts": {role: len(rows) for role, rows in sorted(validated.items())},
        "gross_platform_claims_before_order_cap": str(reviews["claims"].expected_amount.amount),
        "gross_platform_claims_after_order_cap": str(sum(capped_campaigns.values(), Decimal(0))),
        "aggregate_raw_revenue_basis": "after_per_order_cap_before_product_aggregate_reconciliation",
        "orders_with_multiple_campaign_claims": ambiguous_orders,
        "paid_orders_without_campaign_claim": len(set(order_totals) - set(claims_by_order)),
        "retained_paid_receipt_linked_orders": statement["actual_orders"],
        "scope_basis": "explicit_campaign_linked_reviewed_evidence" if campaign_key else "product_period_reviewed_evidence",
        "order_status_basis": "positive_net_captures_linked_by_explicit_order_identity_not_fully_paid_or_fulfilled",
        "lead_coverage_reviewed": "leads" in reviews,
        "retained_paid_orders_with_reviewed_lead_correlation": linked if "leads" in reviews else None,
        "orders_with_ambiguous_lead_correlations": ambiguous_lead_links,
        "attribution_basis": "per_order_capped_platform_claims_not_independent_campaign_receipts_or_causal",
        "refund_coverage_basis": ("reviewed_through_exclusive_cohort_cutoff_no_future_refund_guarantee" if cutoff_text
                                  else "reviewed_historical_period_only_no_post_period_coverage"),
        "advisory_only": True,
    }
    lineage = []
    if include_order_lineage:
        for order, rows in sorted(lineage_captures.items()):
            # Existing aggregate metric permits one explicit correlation with
            # other missing capture links. The private per-order projection is
            # stricter: every capture must explicitly agree, and one reviewed
            # lead must match before the first capture.
            correlations = {event.correlation_id for event in rows}
            conversation = next(iter(correlations)) if len(correlations) == 1 else None
            match = leads.get(conversation) if conversation else None
            first = first_capture_times[order]
            if match is None or match[1] > first:
                conversation, match = None, None
            provider, account = order_capture_sources[order]
            lineage.append(ReviewedOrderLineage(
                order_id=order, merchant_provider=provider, merchant_account_ref=account,
                conversation_id=conversation, lead_id=match[0] if match else None,
                lead_occurred_at=match[1] if match else None, first_capture_at=first,
                last_capture_at=max(event.occurred_at for event in rows),
                retained_positive_net_capture=order_remaining[order].amount > 0,
                cohort_cutoff_at=cutoff_text,
                capture_refs=tuple(sorted((event.event_id, event.replay_hash()) for event in rows)),
                reversal_refs=tuple(sorted((event.event_id, event.replay_hash())
                                           for event in lineage_reversals.get(order, ()))),
                capture_sources=tuple(sorted({event.source for event in rows})),
            ))
    return ReviewedEventAggregation(statement, (), diagnostics, tuple(lineage))


def build_reviewed_event_statement(
    scope: ContributionScope, events: Sequence[Event], source_reviews: Mapping[str, ReviewedEventSource],
    *, campaign_key: tuple[str, str, str] | None = None, include_order_lineage: bool = False,
) -> ReviewedEventAggregation:
    """Pure adapter; any invalid/ambiguous economics source blocks dependent outputs."""
    try:
        return _aggregation(scope, events, source_reviews, campaign_key=campaign_key,
                            include_order_lineage=include_order_lineage is True)
    except ReviewedEventError as exc:
        diagnostics = {}
        try:
            spend = source_reviews.get("spend")
            if isinstance(spend, ReviewedEventSource) and spend.scope == scope and spend.campaign_key == campaign_key:
                validate_reviewed_event_source("spend", spend, tuple(
                    event for event in events if isinstance(event, Event) and EVENT_ROLES.get(event.event_type) == "spend"
                ))
                diagnostics["reviewed_spend_observation"] = float(spend.expected_amount.amount)
        except (ValueError, TypeError, AttributeError, KeyError, ArithmeticError):
            pass
        return ReviewedEventAggregation(None, (exc.code,), diagnostics)
    except (ValueError, TypeError, AttributeError, KeyError, OverflowError, ArithmeticError):
        return ReviewedEventAggregation(None, ("invalid_reviewed_event_input",), {})


def reconcile_reviewed_events(
    envelope: CommercialRunEnvelope, *, scope: ContributionScope, events: Sequence[Event],
    source_reviews: Mapping[str, ReviewedEventSource],
) -> ContributionProfitResult:
    """Run the existing service path from complete reviewed canonical facts."""
    if (not isinstance(scope, ContributionScope) or scope.workspace_id != envelope.workspace_id
            or scope.product_name != (envelope.inputs or {}).get("product_name")):
        aggregation = ReviewedEventAggregation(None, ("measurement_scope_missing_or_mismatched",), {})
    else:
        aggregation = build_reviewed_event_statement(scope, events, source_reviews)
    if aggregation.statement is None:
        return _save(envelope, ContributionProfitResult(
            product_name=(envelope.inputs or {}).get("product_name", ""),
            evidence_blockers=list(aggregation.blockers),
            actual_spend=aggregation.diagnostics.get("reviewed_spend_observation"),
            has_data=bool(aggregation.diagnostics),
            reconciliation={"reason": "unverified_event_aggregation", "applied": False,
                            "reviewed_event_aggregation": dict(aggregation.diagnostics)},
        ))
    statement = dict(aggregation.statement)
    statement.pop("cohort_cutoff_at", None)  # typed event path carries the verified basis separately
    return _reconcile_statement(envelope, statement, aggregation.diagnostics)
