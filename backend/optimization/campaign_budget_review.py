"""Scoped, offline campaign review inputs for the existing budget scaler.

Campaign-level allocation cannot be inferred from product contribution or an
ad platform's claims. This adapter consumes independently reviewed canonical
event batches only; it uses the same product-period economics and event-review
kernel, while requiring an explicit campaign extension on the entire batch.
No provider calls, state mutations, or approval decisions occur here.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal, ROUND_DOWN, ROUND_UP
import hashlib
import json
import math
import re
from typing import Any, Mapping, Sequence
from zoneinfo import ZoneInfo

from backend.contracts.events import Event
from backend.economics.kernel import EvidenceRef, Money


@dataclass(frozen=True)
class CampaignContributionScope:
    """Product contribution scope with exact account/platform/campaign binding."""

    workspace_id: str
    product_name: str
    currency: str
    period_start: str
    period_end: str
    timezone: str
    platform: str
    ad_account_ref: str
    campaign_id: str
    tax_basis: str = "exclusive"

    @property
    def campaign_key(self) -> tuple[str, str, str]:
        return self.platform, self.ad_account_ref, self.campaign_id

    def __post_init__(self) -> None:
        for value in (self.workspace_id, self.product_name, self.ad_account_ref, self.campaign_id):
            if (not isinstance(value, str) or not value.strip() or len(value) > 256
                    or value != value.strip() or any(ord(char) < 32 for char in value)):
                raise ValueError("invalid campaign scope")
        if self.platform not in ("meta", "tiktok", "google") or self.tax_basis != "exclusive":
            raise ValueError("invalid campaign platform or tax basis")
        if (not re.fullmatch(r"ad-account:[0-9a-f]{32,64}", self.ad_account_ref)
                or not re.fullmatch(r"campaign:[0-9a-f]{32,64}", self.campaign_id)):
            raise ValueError("campaign scope requires opaque reviewed aliases")
        for value in (self.period_start, self.period_end):
            if date.fromisoformat(value).isoformat() != value:
                raise ValueError("invalid campaign period")
        if date.fromisoformat(self.period_start) >= date.fromisoformat(self.period_end):
            raise ValueError("invalid campaign period")
        ZoneInfo(self.timezone)
        object.__setattr__(self, "currency", Money(0, self.currency).currency)

    @property
    def period_close(self) -> datetime:
        return datetime.combine(date.fromisoformat(self.period_end), time.min,
                                ZoneInfo(self.timezone)).astimezone(timezone.utc)

    def product_scope(self) -> Any:
        # Explicit dependency on the reviewed-contribution lane. Until that
        # module lands, the legacy scaler remains available and safely held.
        from services.ecommerce_operator.schemas import ContributionScope
        return ContributionScope(
            workspace_id=self.workspace_id, product_name=self.product_name,
            currency=self.currency, period_start=self.period_start,
            period_end=self.period_end, timezone=self.timezone,
            tax_basis=self.tax_basis,
        )


@dataclass(frozen=True)
class ReviewedCampaignBudget:
    scope: CampaignContributionScope
    daily_budget: Money
    reference: EvidenceRef
    # A budget covers the provider's entire campaign, not necessarily this
    # product slice. A separately reviewed export must attest the complete
    # product roster throughout the measurement period AND at budget capture.
    campaign_products: tuple[str, ...] = ()
    coverage_reference: EvidenceRef | None = None


def campaign_coverage_hash(snapshot: ReviewedCampaignBudget) -> str:
    """Bind a whole-campaign roster review to this scope and budget capture."""
    if not isinstance(snapshot.coverage_reference, EvidenceRef):
        raise ValueError("campaign coverage reference required")
    budget_ref = snapshot.reference.to_dict()
    budget_ref.pop("snapshot_hash", None)
    coverage_ref = snapshot.coverage_reference.to_dict()
    coverage_ref.pop("snapshot_hash", None)
    payload = {
        "coverage_basis": "entire_campaign_product_roster_through_period_and_budget_capture",
        "scope": asdict(snapshot.scope),
        "daily_budget": snapshot.daily_budget.to_dict(),
        "budget_reference": budget_ref,
        "campaign_products": snapshot.campaign_products,
        "coverage_reference": coverage_ref,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True).encode()).hexdigest()


def budget_snapshot_hash(snapshot: ReviewedCampaignBudget) -> str:
    """Bind the reviewed budget to an exact amount, account, period and time."""
    ref = snapshot.reference.to_dict()
    ref.pop("snapshot_hash", None)
    payload = {
        "scope": asdict(snapshot.scope),
        "daily_budget": snapshot.daily_budget.to_dict(),
        "reference": ref,
    }
    # Preserve legacy budget-snapshot identity when coverage was absent, but
    # all new coverage evidence must be included in the budget receipt hash.
    if snapshot.campaign_products or snapshot.coverage_reference is not None:
        payload["campaign_products"] = snapshot.campaign_products
        payload["coverage_reference"] = (
            snapshot.coverage_reference.to_dict()
            if snapshot.coverage_reference is not None else None
        )
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"),
                                     ensure_ascii=True).encode()).hexdigest()


@dataclass(frozen=True)
class CampaignBudgetPolicy:
    """Operator-supplied planning bounds, not provider authorization."""

    scope: CampaignContributionScope
    daily_budget_cap: Money
    minimum_observed_spend: Money
    minimum_retained_orders: int
    minimum_contribution_margin: Decimal
    max_change_fraction: Decimal
    maturation_days: int = 2
    max_period_age_days: int = 30
    max_budget_age_hours: int = 24
    max_cohort_age_hours: int = 24


@dataclass(frozen=True)
class CampaignBudgetReviewRequest:
    """Expected scope is supplied independently of incoming source review rows."""

    scope: CampaignContributionScope
    events: Sequence[Event]
    source_reviews: Mapping[str, Any]  # reviewed_events.ReviewedEventSource
    budget: ReviewedCampaignBudget
    policy: CampaignBudgetPolicy
    as_of: datetime


def _aware(value: datetime) -> bool:
    return isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None


def _campaign_reviewable_source_type(source_type: str) -> bool:
    # Use the same source policy as the reviewed-event builder. A sealed
    # receipt and human-confirmed flags cannot upgrade fixture-derived data.
    # Without the composed dependency, fail closed rather than guessing.
    try:
        from services.ecommerce_operator.contribution_profit import _reviewable_source_type
    except ImportError:
        return False
    if not _reviewable_source_type(source_type):
        return False
    # The canonical classifier tokenizes delimiters and camel case, but
    # lowercase concatenations remain one token. Conservatively veto its
    # non-evidence vocabulary inside compound labels until it handles these
    # forms centrally. This is a label check, not source authentication.
    markers = ("unknown", "fixture", "synthetic", "simulated", "simulation",
               "mock", "fake", "demo", "test", "assumed", "modeled",
               "modelled", "estimated")
    return not any(marker in source_type.casefold() for marker in markers)


def _valid_reference(ref: EvidenceRef, as_of: datetime, *, earliest: datetime,
                     reviewed: bool = True) -> bool:
    acceptable = {"verified"} if reviewed else {"observed", "verified"}
    if (not isinstance(ref, EvidenceRef) or ref.evidence_state not in acceptable
            or not _campaign_reviewable_source_type(ref.source_type)
            or not ref.document_ref.strip() or len(ref.snapshot_hash) != 64
            or any(c not in "0123456789abcdef" for c in ref.snapshot_hash)):
        return False
    if reviewed and not ref.human_confirmed:
        return False
    try:
        captured = datetime.fromisoformat(ref.captured_at.replace("Z", "+00:00"))
        expires = datetime.fromisoformat(ref.valid_until.replace("Z", "+00:00"))
        return _aware(captured) and _aware(expires) and earliest <= captured <= as_of < expires
    except (AttributeError, ValueError, TypeError, OverflowError):
        return False


def _valid_review_pair(source: EvidenceRef, reviewer: EvidenceRef, as_of: datetime,
                       *, earliest: datetime) -> bool:
    if not (_valid_reference(source, as_of, earliest=earliest, reviewed=False)
            and _valid_reference(reviewer, as_of, earliest=earliest)):
        return False
    # Both timestamps have already been validated as aware instants. A review
    # cannot attest to a source export that had not yet been captured.
    captured = datetime.fromisoformat(source.captured_at.replace("Z", "+00:00"))
    reviewed = datetime.fromisoformat(reviewer.captured_at.replace("Z", "+00:00"))
    return captured <= reviewed


def _row_evidence_current(ref: EvidenceRef, as_of: datetime) -> bool:
    """The canonical builder skips an absent capture or expiry; a budget move cannot."""
    try:
        captured = datetime.fromisoformat(ref.captured_at.replace("Z", "+00:00"))
        expires = datetime.fromisoformat(ref.valid_until.replace("Z", "+00:00"))
        return _aware(captured) and _aware(expires) and captured <= as_of < expires
    except (AttributeError, ValueError, TypeError, OverflowError):
        return False


def _budget_hash_matches(budget: ReviewedCampaignBudget) -> bool:
    try:
        return budget.reference.snapshot_hash == budget_snapshot_hash(budget)
    except (AttributeError, TypeError, ValueError, ArithmeticError):
        return False


def _has_complete_product_coverage(
    budget: ReviewedCampaignBudget, reviews: Mapping[str, Any], as_of: datetime,
) -> bool:
    # Only a reviewed single-product campaign is supported. A complete roster
    # with several products is legitimate evidence, but its economics cannot
    # be represented by this one-product contribution calculation.
    coverage = budget.coverage_reference
    if (type(budget.campaign_products) is not tuple
            or budget.campaign_products != (budget.scope.product_name,)
            or not isinstance(coverage, EvidenceRef)):
        return False
    captured = datetime.fromisoformat(budget.reference.captured_at.replace("Z", "+00:00"))
    if not _valid_reference(coverage, as_of, earliest=max(budget.scope.period_close, captured)):
        return False
    # A budget value or a product-period source review is not in itself a
    # whole campaign roster attestation. Require a distinct reviewed artifact.
    other_refs = [budget.reference]
    for review in reviews.values():
        other_refs.extend((review.source_reference, review.review_reference))
    if any(coverage.evidence_id == ref.evidence_id or coverage.document_ref == ref.document_ref
           for ref in other_refs):
        return False
    return coverage.snapshot_hash == campaign_coverage_hash(budget)


def _money_for(value: Any, scope: CampaignContributionScope, *, positive: bool = False) -> bool:
    return (isinstance(value, Money) and value.currency == scope.currency
            and value.tax_inclusion_state != "inclusive"
            and (value.amount > 0 if positive else value.amount >= 0))


def _policy_valid(policy: CampaignBudgetPolicy, scope: CampaignContributionScope) -> bool:
    return (
        isinstance(policy, CampaignBudgetPolicy) and policy.scope == scope
        and _money_for(policy.daily_budget_cap, scope, positive=True)
        and _money_for(policy.minimum_observed_spend, scope, positive=True)
        and isinstance(policy.minimum_contribution_margin, Decimal)
        and policy.minimum_contribution_margin.is_finite()
        and Decimal("0") <= policy.minimum_contribution_margin < Decimal("1")
        and isinstance(policy.max_change_fraction, Decimal) and policy.max_change_fraction.is_finite()
        and Decimal("0") < policy.max_change_fraction <= Decimal("0.20")
        and type(policy.minimum_retained_orders) is int and policy.minimum_retained_orders >= 1
        and type(policy.maturation_days) is int and policy.maturation_days >= 0
        and type(policy.max_period_age_days) is int
        and policy.maturation_days <= policy.max_period_age_days <= 90
        and type(policy.max_budget_age_hours) is int and 1 <= policy.max_budget_age_hours <= 168
        and type(policy.max_cohort_age_hours) is int and 1 <= policy.max_cohort_age_hours <= 168
    )


def _output_amount(amount: Decimal | None) -> float | None:
    if amount is None:
        return None
    result = float(amount)
    if not math.isfinite(result):
        raise ValueError("nonfinite advisory result")
    return result


def review_campaign_budget(request: CampaignBudgetReviewRequest) -> dict[str, Any]:
    """Generate only a private campaign-scoped advisory proposal.

    Operator-reviewed evidence is not independently fetched by this function,
    and an observed contribution margin does not establish incremental lift.
    """
    if not isinstance(request, CampaignBudgetReviewRequest):
        raise ValueError("campaign review requires a scoped request")
    scope = request.scope
    output: dict[str, Any] = {
        "campaign_id": scope.campaign_id, "platform": scope.platform, "product": scope.product_name,
        "measurement_scope": asdict(scope), "decision_mode": "reviewed_campaign_advisory",
        "economics_scope_basis": "unavailable", "campaign_product_coverage": "unverified",
        "cohort_coverage_complete_through_cutoff": False, "cohort_cutoff_at": None,
        "cohort_measurement_basis": "unavailable", "cohort_cutoff_freshness": "unavailable",
        "max_cohort_age_hours": None,
        "execution_authorized": False, "advisory_only": True,
        "action": "maintain", "reason": "review_required", "economics_evidence": "unavailable",
        "blockers": [], "current_budget": None, "new_budget": None, "profit": None,
        "spend": None, "revenue": None, "roas": None, "retained_paid_orders": None,
        "contribution_margin": None, "incremental_lift": None,
        "attribution_basis": "reviewed_campaign_allocation_not_incremental_lift",
        "roas_basis": "reviewed_net_receipts_over_ad_spend_not_causal",
        "order_sample_basis": "positive_net_receipt_linked_orders_not_fully_paid_or_fulfilled",
    }

    def hold(reason: str) -> dict[str, Any]:
        output["blockers"].append(reason)
        output["reason"] = "review required: " + reason
        return output

    if not _aware(request.as_of) or not _policy_valid(request.policy, scope):
        return hold("invalid_policy_or_as_of")
    as_of = request.as_of.astimezone(timezone.utc)
    output["review_as_of"] = as_of.isoformat()
    policy = request.policy
    output["max_cohort_age_hours"] = policy.max_cohort_age_hours
    if not (scope.period_close + timedelta(days=policy.maturation_days) <= as_of
            <= scope.period_close + timedelta(days=policy.max_period_age_days)):
        return hold("campaign_period_unsettled_or_stale")
    budget = request.budget
    if (not isinstance(budget, ReviewedCampaignBudget) or budget.scope != scope
            or not _money_for(budget.daily_budget, scope)
            or not _valid_reference(budget.reference, as_of,
                                    earliest=as_of - timedelta(hours=policy.max_budget_age_hours))
            or not _budget_hash_matches(budget)):
        return hold("current_budget_unverified_stale_or_scope_mismatch")
    try:
        current = budget.daily_budget.amount
        output["current_budget"] = output["new_budget"] = _output_amount(current)
    except (ValueError, OverflowError):
        return hold("invalid_budget_amount")
    if current > policy.daily_budget_cap.amount:
        return hold("current_budget_exceeds_operator_cap")
    if not isinstance(request.events, Sequence) or not request.events or not request.source_reviews:
        return hold("missing_reviewed_campaign_events")

    # Do not invent a second contribution formula or event-review engine.
    # Explicitly fail closed before the underlying dependency is available.
    try:
        from backend.economics.kernel import realized_contribution
        from services.ecommerce_operator.reviewed_events import build_reviewed_event_statement
        product_scope = scope.product_scope()
    except ImportError:
        return hold("reviewed_event_economics_dependency_unavailable")
    try:
        reviews = dict(request.source_reviews)
        events = tuple(request.events)
        for review in reviews.values():
            if review.scope != product_scope or review.campaign_key != scope.campaign_key:
                return hold("source_review_campaign_scope_mismatch")
            if not _valid_review_pair(review.source_reference, review.review_reference, as_of,
                                      earliest=scope.period_close):
                return hold("stale_or_unverified_campaign_source")
        # Every event must carry explicit campaign identity, not merely share
        # a product or be selected via a provider's reported ROAS.
        for event in events:
            if (not isinstance(event, Event) or event.workspace_id != scope.workspace_id
                    or tuple(event.payload.get(key) for key in ("platform", "ad_account_ref", "campaign_id"))
                    != scope.campaign_key):
                return hold("campaign_event_scope_mismatch")
            # The canonical builder also checks row evidence, but its label
            # tokenizer has the same compound-label gap as the manifest.
            try:
                row_ref = EvidenceRef.from_dict(event.payload["evidence_ref"])
            except (KeyError, TypeError, ValueError):
                return hold("reviewed_campaign_event_reconciliation_failed")
            if (not _campaign_reviewable_source_type(row_ref.source_type)
                    or not _row_evidence_current(row_ref, as_of)):
                return hold("reviewed_campaign_event_reconciliation_failed")
        aggregation = build_reviewed_event_statement(
            product_scope, events, reviews, campaign_key=scope.campaign_key,
        )
        if aggregation.blockers or aggregation.statement is None:
            return hold("reviewed_campaign_event_reconciliation_failed")
        if (aggregation.diagnostics.get("scope_basis") != "explicit_campaign_linked_reviewed_evidence"
                or tuple(aggregation.statement.get("campaign_scope", ())) != scope.campaign_key):
            return hold("campaign_reconciliation_scope_not_certified")
        orders = aggregation.diagnostics.get("retained_paid_receipt_linked_orders")
        if type(orders) is not int or orders < 0:
            return hold("retained_paid_sample_unverified")
        # These fields already passed canonical reviewed-event completeness,
        # identity/deduplication and source-control reconciliation.
        # Reuse the exact Decimal control totals validated by A rather than
        # round-tripping the compatibility statement's float projections.
        field_roles = {
            "ground_truth_revenue": "payments", "refunds": "refunds", "chargebacks": "chargebacks",
            "supplier_costs": "supplier_costs", "payment_fees": "payment_fees",
            "other_variable_costs": "other_variable_costs", "actual_spend": "spend",
        }
        amounts = {field: reviews[role].expected_amount for field, role in field_roles.items()}
        if not all(_money_for(value, scope) for value in amounts.values()):
            return hold("invalid_reviewed_money_controls")
        net_receipts, profit = realized_contribution(
            amounts["ground_truth_revenue"], refunds=amounts["refunds"],
            chargebacks=amounts["chargebacks"], supplier_costs=amounts["supplier_costs"],
            payment_fees=amounts["payment_fees"], other_variable_costs=amounts["other_variable_costs"],
            ad_spend=amounts["actual_spend"],
        )
        spend = amounts["actual_spend"].amount
        margin = profit.divide(net_receipts.amount).amount if net_receipts.amount > 0 else None
        roas = net_receipts.divide(spend).amount if spend > 0 else None
        output.update(
            economics_evidence="operator_reviewed_campaign_events",
            economics_scope_basis="reviewed_product_period_campaign_linked_slice",
            profit=_output_amount(profit.amount),
            spend=_output_amount(spend), revenue=_output_amount(net_receipts.amount),
            roas=_output_amount(roas), contribution_margin=_output_amount(margin),
            retained_paid_orders=orders,
        )
        # Calendar age alone cannot prove that refunds, chargebacks and late
        # fees/costs linked to the original capture cohort were reviewed.
        # Only A's canonical reviewed-event completeness certificate may
        # extend period-only historical totals to a reviewed cohort cutoff.
        certified = aggregation.diagnostics.get("cohort_coverage_complete_through_cutoff") is True
        basis = aggregation.diagnostics.get("cohort_measurement_basis")
        if not certified or basis != "reviewed_capture_cohort_through_cutoff":
            if not certified and basis in (None, "reviewed_historical_period_flow"):
                output["cohort_measurement_basis"] = "reviewed_historical_period_flow"
            return hold("campaign_cohort_completeness_unverified")
        cutoff_text = aggregation.diagnostics.get("cohort_cutoff_at")
        if not isinstance(cutoff_text, str) or aggregation.statement.get("cohort_cutoff_at") != cutoff_text:
            return hold("campaign_cohort_completeness_unverified")
        cutoff = datetime.fromisoformat(cutoff_text.replace("Z", "+00:00"))
        if not _aware(cutoff):
            return hold("campaign_cohort_completeness_unverified")
        cutoff = cutoff.astimezone(timezone.utc)
        if cutoff_text != cutoff.isoformat():
            return hold("campaign_cohort_completeness_unverified")
        output.update(cohort_coverage_complete_through_cutoff=True, cohort_cutoff_at=cutoff_text,
                      cohort_measurement_basis=basis)
        if not (scope.period_close + timedelta(days=policy.maturation_days) <= cutoff <= as_of
                < cutoff + timedelta(hours=policy.max_cohort_age_hours)):
            output["cohort_cutoff_freshness"] = "policy_rejected"
            return hold("campaign_cohort_cutoff_outside_policy")
        output["cohort_cutoff_freshness"] = "reviewed_within_policy"
        if orders < policy.minimum_retained_orders or spend < policy.minimum_observed_spend.amount:
            return hold("insufficient_retained_order_or_spend_sample")
        if not _has_complete_product_coverage(budget, reviews, as_of):
            return hold("campaign_product_coverage_unverified")
        output["campaign_product_coverage"] = "operator_reviewed_single_product_through_period_and_budget_capture"
        output["economics_scope_basis"] = "reviewed_single_product_campaign"
        step = policy.max_change_fraction
        if profit.amount < 0:
            action = "scale_down"
            proposed = budget.daily_budget.multiply(Decimal("1") - step).amount.quantize(
                Decimal("0.01"), rounding=ROUND_UP)
            reason = "negative reviewed contribution; bounded reduction proposal"
        elif profit.amount > 0 and margin is not None and margin >= policy.minimum_contribution_margin:
            action = "scale_up"
            proposed = min(policy.daily_budget_cap.amount,
                           budget.daily_budget.multiply(Decimal("1") + step).amount).quantize(
                               Decimal("0.01"), rounding=ROUND_DOWN)
            reason = "positive reviewed contribution meets the operator margin floor; bounded test proposal"
        else:
            action, proposed, reason = "maintain", current, "positive margin floor not demonstrated"
        # Do not allow rounding to change direction or turn a hold into an action.
        if (action == "scale_up" and proposed <= current
                or action == "scale_down" and proposed >= current):
            action, proposed, reason = "maintain", current, "budget cap or rounding leaves no change"
        output.update(action=action, new_budget=_output_amount(proposed), reason=reason)
        return output
    except (AttributeError, KeyError, TypeError, ValueError, ArithmeticError):
        # Old/malformed dependency or input is never a claim of measurement.
        output.update(
            economics_evidence="unavailable", economics_scope_basis="unavailable",
            campaign_product_coverage="unverified", profit=None, spend=None, revenue=None, roas=None,
            cohort_coverage_complete_through_cutoff=False, cohort_cutoff_at=None,
            cohort_measurement_basis="unavailable", cohort_cutoff_freshness="unavailable",
            contribution_margin=None, retained_paid_orders=None,
        )
        return hold("invalid_or_incompatible_reviewed_campaign_economics")
