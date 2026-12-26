"""Reviewed product-period contribution; incomplete ledger data is diagnostic only."""
from __future__ import annotations

import logging
import math
import re
from decimal import Decimal
from typing import Any, Mapping

from backend.economics.kernel import EvidenceRef, Money, realized_contribution
from backend.experiments.audit_log import log_transition
from backend.experiments.envelope import CommercialRunEnvelope
from backend.workspaces.artifact_store import ArtifactStore
from backend.workspaces.registry import get_workspace_registry

from .schemas import ContributionProfitResult, ContributionScope, ScopedContributionEvidence

_log = logging.getLogger(__name__)
_FIELDS = ("campaign_revenue", "ground_truth_revenue", "actual_spend", "actual_orders",
           "refunds", "chargebacks", "supplier_costs", "payment_fees", "other_variable_costs")


def _reviewable_source_type(value: Any) -> bool:
    """Known fixture/demo/assumed labels cannot become reviewed by changing flags.

    This is a conservative label check, not authentication of source documents.
    """
    if not isinstance(value, str) or not value.strip():
        return False
    tokens = re.split(r"[^a-z0-9]+", re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", value).lower())
    # Run-together compounds ("fixturedata", "testexport") must not slip through.
    return not any(
        any(root in token for root in ("fixture", "simulat", "synthetic", "mock", "fake"))
        or token.startswith(("unknown", "assumed", "modeled", "modelled", "estimated"))
        or re.fullmatch(r"(demo|test)(data|export|mode|run|rows?)?\d*", token)
        for token in tokens
    )



def _amount(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    try:
        result = float(value)
    except (ValueError, OverflowError):
        return None
    return result if math.isfinite(result) and result >= 0 else None


def _save(envelope: CommercialRunEnvelope, result: ContributionProfitResult) -> ContributionProfitResult:
    # Raw observations stay in the result; do not certify them as experiment spend.
    if result.actual_spend is not None and result.measurement_verified:
        envelope.actual_spend = result.actual_spend
    workspace = get_workspace_registry().get(envelope.workspace_id)
    payload = result.to_dict()
    envelope.outputs["contribution_profit_result"] = payload
    if workspace is not None:
        ArtifactStore(workspace).save(envelope.experiment_id, "contribution_profit.json", payload)
    log_transition(envelope, "contribution_profit_reconciled", data=payload)
    return result


def reconcile_contribution_profit(envelope: CommercialRunEnvelope, **inputs: Any) -> ContributionProfitResult:
    """Public entry point; keyword inputs are those of ``_reconcile_contribution_profit``.

    Cohort maturity cannot be passed in: only ``reviewed_events`` derives it,
    from reviewed rows, and calls the private path with it.
    """
    return _reconcile_contribution_profit(envelope, None, **inputs)


def _reconcile_contribution_profit(
    envelope: CommercialRunEnvelope, _event_aggregation: Mapping[str, Any] | None, /, *,
    campaign_revenue: dict[str, float],
    ground_truth_revenue: float | None, actual_spend: float | None = None,
    actual_orders: int | None = None, refunds: float | None = None,
    supplier_costs: float | None = None, payment_fees: float | None = None,
    has_data: bool = True, chargebacks: float | None = None,
    other_variable_costs: float | None = None, scope: ContributionScope | None = None,
    evidence: Mapping[str, ScopedContributionEvidence] | None = None,
) -> ContributionProfitResult:
    """Ground truth is gross captures; refunds/chargebacks are separate disjoint amounts.

    Each evidence reference attests completeness, scope, source deduplication
    and operator review. This function does NOT fetch or verify the underlying
    documents, infer causal attribution, or authorize provider writes.
    """
    product = (envelope.inputs or {}).get("product_name", "")
    blockers: list[str] = []
    amounts = {k: _amount(v) for k, v in dict(
        ground_truth_revenue=ground_truth_revenue, actual_spend=actual_spend,
        refunds=refunds, chargebacks=chargebacks, supplier_costs=supplier_costs,
        payment_fees=payment_fees, other_variable_costs=other_variable_costs,
    ).items()}
    orders = actual_orders if type(actual_orders) is int and actual_orders >= 0 else None
    valid_campaigns = (isinstance(campaign_revenue, dict)
                       and all(isinstance(k, str) and k.strip() and _amount(v) is not None
                               for k, v in campaign_revenue.items()))
    raw = _amount(sum(_amount(v) for v in campaign_revenue.values())) if valid_campaigns else None
    for key, value in {**amounts, "actual_orders": orders, "campaign_revenue": raw}.items():
        if value is None:
            blockers.append(f"missing_or_invalid:{key}")
    if not has_data:
        blockers.append("no_measurement_data")
    scope_matches = (isinstance(scope, ContributionScope) and scope.workspace_id == envelope.workspace_id
                     and scope.product_name == product)
    if not scope_matches:
        blockers.append("measurement_scope_missing_or_mismatched")
    refs = evidence if isinstance(evidence, Mapping) else {}
    ids: dict[str, str] = {}
    for key in _FIELDS:
        item = refs.get(key)
        if not (scope_matches and isinstance(item, ScopedContributionEvidence) and item.scope == scope
                and isinstance(item.reference, EvidenceRef) and item.reference.evidence_state == "verified"
                and item.reference.human_confirmed and _reviewable_source_type(item.reference.source_type)
                and item.reference.document_ref.strip()):
            blockers.append(f"unverified_evidence:{key}")
        else:
            ids[key] = item.reference.evidence_id
    if "campaign_revenue" in ids and "ground_truth_revenue" in ids:
        if (ids["campaign_revenue"] == ids["ground_truth_revenue"]
                or refs["campaign_revenue"].reference.document_ref == refs["ground_truth_revenue"].reference.document_ref):
            blockers.append("payment_and_platform_evidence_not_independent")
    gross, refund, chargeback = (amounts[k] for k in ("ground_truth_revenue", "refunds", "chargebacks"))
    if all(v is not None for v in (gross, refund, chargeback)):
        if Decimal(str(refund)) + Decimal(str(chargeback)) > Decimal(str(gross)):
            blockers.append("refunds_and_chargebacks_exceed_gross_receipts")

    def raw_scope_safe(key: str) -> bool:
        item = refs.get(key)
        return (scope is None or scope_matches) and not (
            isinstance(item, ScopedContributionEvidence)
            and item.scope != scope
        )

    result = ContributionProfitResult(
        product_name=product, actual_spend=amounts["actual_spend"] if raw_scope_safe("actual_spend") else None,
        actual_revenue_raw=raw if raw_scope_safe("campaign_revenue") else None, has_data=has_data,
        measurement_scope=scope.to_dict() if scope_matches else None, evidence_ids=ids,
        evidence_blockers=blockers, reconciliation={"reason": "unverified_measurement", "applied": False},
    )
    if blockers:
        if _event_aggregation is not None:
            result.reconciliation["reviewed_event_aggregation"] = dict(_event_aggregation)
        return _save(envelope, result)
    try:
        from backend.metrics.attribution import reconcile_revenue
        rec = reconcile_revenue({k: float(v) for k, v in campaign_revenue.items()}, gross)
        attributed_value = _amount(rec.reconciled_total_revenue)
        if attributed_value is None or attributed_value > gross + 1e-7:
            raise ValueError("invalid reconciliation")
        money = {key: Money(value, scope.currency) for key, value in amounts.items()}
        captured = money["ground_truth_revenue"]
        net, contribution = realized_contribution(
            captured, refunds=money["refunds"], chargebacks=money["chargebacks"],
            supplier_costs=money["supplier_costs"], payment_fees=money["payment_fees"],
            other_variable_costs=money["other_variable_costs"], ad_spend=money["actual_spend"],
        )
        attributed = Money(min(gross, attributed_value), scope.currency)
        spend = money["actual_spend"]
        derived = dict(
            actual_revenue_reconciled=float(attributed.amount),
            gross_captured_revenue=gross, net_receipts=float(net.amount),
            unattributed_gross_revenue=float((captured - attributed).amount),
            contribution_profit=float(contribution.amount),
            contribution_margin=float(contribution.divide(net.amount).amount) if net.amount > 0 else None,
            decision_roas=float(attributed.divide(spend.amount).amount) if spend.amount > 0 else None,
        )
        if any(v is not None and not math.isfinite(v) for v in derived.values()):
            raise ValueError("nonfinite result")
        for name, value in derived.items():
            setattr(result, name, value)
        result.actual_orders = orders
        for name in ("refunds", "chargebacks", "supplier_costs", "payment_fees", "other_variable_costs"):
            setattr(result, name, amounts[name])
        maturity = bool(_event_aggregation and _event_aggregation.get("cohort_coverage_complete_through_cutoff") is True)
        result.reconciliation = {
            **rec.to_dict(), "attribution_basis": "capped_aggregate_platform_claims_not_causal",
            "measurement_basis": ("reviewed_capture_cohort_through_cutoff" if maturity
                                  else "reviewed_historical_period_flow"),
            "cohort_cutoff_at": _event_aggregation.get("cohort_cutoff_at") if maturity else None,
        }
        result.measurement_verified = True
        result.status = "reviewed_measurement"
    except Exception as exc:  # noqa: BLE001
        _log.warning("contribution_reconciliation_failed error=%s", type(exc).__name__)
        result = ContributionProfitResult(
            product_name=product, actual_spend=amounts["actual_spend"], actual_revenue_raw=raw,
            has_data=has_data, measurement_scope=scope.to_dict(), evidence_ids=ids,
            evidence_blockers=["reconciliation_failed"], reconciliation={"reason": "reconciliation_failed", "applied": False},
        )
    if _event_aggregation is not None:
        result.reconciliation["reviewed_event_aggregation"] = dict(_event_aggregation)
    return _save(envelope, result)


def reconcile_reviewed_statement(envelope: CommercialRunEnvelope,
                                 statement: Mapping[str, Any]) -> ContributionProfitResult:
    """Offline operator-reviewed statement adapter for the existing Python service."""
    return _reconcile_statement(envelope, statement, None)


def _reconcile_statement(envelope: CommercialRunEnvelope, statement: Mapping[str, Any],
                         event_aggregation: Mapping[str, Any] | None) -> ContributionProfitResult:
    try:
        if not isinstance(statement, Mapping) or set(statement) - (set(_FIELDS) | {"scope", "evidence"}):
            raise ValueError("unexpected statement field")
        scope = ContributionScope(**statement["scope"])
        evidence = {name: ScopedContributionEvidence(
            ContributionScope(**item["scope"]), EvidenceRef.from_dict(item["reference"]),
        ) for name, item in statement["evidence"].items()}
        if set(evidence) - set(_FIELDS):
            raise ValueError("unexpected statement evidence")
        values = {key: statement.get(key) for key in _FIELDS}
    except (AttributeError, KeyError, TypeError, ValueError):
        return _save(envelope, ContributionProfitResult(
            product_name=(envelope.inputs or {}).get("product_name", ""),
            evidence_blockers=["invalid_reviewed_statement"],
        ))
    return _reconcile_contribution_profit(envelope, event_aggregation, **values, scope=scope, evidence=evidence)


def from_ledger(envelope: CommercialRunEnvelope) -> ContributionProfitResult:
    """Legacy ledger has all-time workspace totals, no verified source identity,
    currency, period or fee coverage. Cash collected is ALREADY net refunds."""
    observation: dict[str, Any] = {}
    blockers = ["ledger_product_period_currency_unverified", "ledger_source_event_identity_unverified",
                "ledger_payment_refund_cost_fee_completeness_unverified"]
    try:
        from backend.ledger.projections import compute_projection, raw_events_for_workspace
        snapshot = compute_projection(envelope.workspace_id)
        events = raw_events_for_workspace(envelope.workspace_id)
        has_data = any(events.values())
        observation = {
            "scope": "workspace_all_time_unverified", "workspace_id": envelope.workspace_id,
            "raw_ad_spend": snapshot.total_ad_spend if events["AdSpendObserved"] else None,
            "raw_order_count": snapshot.order_count if events["OrderCreated"] else None,
            "raw_recognized_revenue": snapshot.recognized_revenue if events["OrderCreated"] else None,
            "raw_net_cash_collected": snapshot.cash_collected if events["PaymentCaptured"] else None,
            "raw_refunds": snapshot.total_refunds if events["RefundIssued"] else None,
            "raw_chargebacks": snapshot.total_chargebacks if events["ChargebackOpened"] else None,
            "raw_supplier_costs": snapshot.total_supplier_costs if events["SupplierCostObserved"] else None,
        }
        # Raw diagnostics can include malformed ledger values; do not serialize NaN/Infinity.
        for key, value in observation.items():
            if isinstance(value, float) and not math.isfinite(value):
                observation[key] = None
                blockers.append(f"invalid_raw_observation:{key}")
        if not has_data:
            blockers.append("no_ledger_events")
    except Exception as exc:  # noqa: BLE001
        _log.debug("contribution_ledger_projection_failed error=%s", type(exc).__name__)
        has_data = False
        blockers.append("ledger_projection_failed")
    return _save(envelope, ContributionProfitResult(
        product_name=(envelope.inputs or {}).get("product_name", ""), has_data=has_data,
        raw_workspace_observations=observation, evidence_blockers=blockers,
        reconciliation={"reason": "unverified_legacy_ledger", "applied": False},
    ))
