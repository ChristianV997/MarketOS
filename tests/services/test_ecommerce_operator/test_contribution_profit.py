"""Reviewed contribution and unknown-input regression cases."""
from dataclasses import replace

import backend.core.persistence as pers
import pytest
from backend.economics.kernel import EvidenceRef
from backend.workspaces.artifact_store import ArtifactStore
from backend.workspaces.registry import get_workspace_registry
from services.ecommerce_operator.contribution_profit import reconcile_contribution_profit, reconcile_reviewed_statement
from services.ecommerce_operator.experiment import create_commerce_experiment
from services.ecommerce_operator.scale_decision import make_kill_scale_decision
from services.ecommerce_operator.schemas import ContributionScope, ScopedContributionEvidence


@pytest.fixture(autouse=True)
def _isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(pers, "STATE_DIR", str(tmp_path))


@pytest.fixture
def reviewed():
    env = create_commerce_experiment("Widget")
    scope = ContributionScope(env.workspace_id, "Widget", "USD", "2026-01-01", "2026-02-01", "UTC")
    values = dict(campaign_revenue={"camp1": 500., "camp2": 300.}, ground_truth_revenue=600.,
                  actual_spend=200., actual_orders=25, refunds=20., chargebacks=10.,
                  supplier_costs=150., payment_fees=30., other_variable_costs=0.)
    refs = {k: ScopedContributionEvidence(scope, EvidenceRef(
        evidence_id=k, source_type="reviewed_export", document_ref=f"ref-{k}",
        evidence_state="verified", human_confirmed=True,
    )) for k in values}
    return env, dict(values, scope=scope, evidence=refs)


def test_duplicate_platform_claims_capped_refunds_once(reviewed):
    env, inputs = reviewed
    result = reconcile_contribution_profit(env, **inputs)
    assert result.actual_revenue_raw == 800
    assert result.actual_revenue_reconciled == 600
    assert result.net_receipts == 570
    assert result.contribution_profit == 190
    assert result.contribution_margin == pytest.approx(190 / 570)
    assert result.decision_roas == 3
    assert result.measurement_verified
    assert result.reconciliation["applied"]
    assert make_kill_scale_decision(env, result, roas=0.01).roas == 3


def test_platform_underclaim_does_not_reduce_receipts(reviewed):
    env, inputs = reviewed
    inputs["campaign_revenue"] = {"camp1": 100}
    result = reconcile_contribution_profit(env, **inputs)
    assert result.actual_revenue_reconciled == 100
    assert result.unattributed_gross_revenue == 500
    assert result.contribution_profit == 190


@pytest.mark.parametrize("field", ["ground_truth_revenue", "refunds", "chargebacks", "payment_fees", "supplier_costs",
                                   "other_variable_costs", "actual_spend", "actual_orders"])
def test_missing_amount_is_unknown_and_cannot_scale(reviewed, field):
    env, inputs = reviewed
    inputs[field] = None
    result = reconcile_contribution_profit(env, **inputs)
    assert not result.measurement_verified
    assert result.contribution_profit is None
    assert result.actual_revenue_reconciled is None
    assert f"missing_or_invalid:{field}" in result.evidence_blockers
    assert make_kill_scale_decision(env, result, roas=999).decision == "blocked"


@pytest.mark.parametrize("changed", [{"workspace_id":"other"}, {"product_name":"Other"}, {"currency":"MXN"},
                                     {"period_start":"2025-12-01"}, {"timezone":"America/Mexico_City"}])
def test_per_source_scope_mismatch(reviewed, changed):
    env, inputs = reviewed
    source = inputs["evidence"]["payment_fees"]
    inputs["evidence"]["payment_fees"] = replace(source, scope=replace(source.scope, **changed))
    assert reconcile_contribution_profit(env, **inputs).contribution_profit is None


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf"), True])
def test_invalid_cost_denies_measurement(reviewed, value):
    env, inputs = reviewed
    inputs["payment_fees"] = value
    assert reconcile_contribution_profit(env, **inputs).contribution_profit is None


def test_fixture_evidence_and_shared_payment_evidence_block(reviewed):
    env, inputs = reviewed
    evidence = inputs["evidence"]["refunds"]
    inputs["evidence"]["refunds"] = replace(evidence, reference=replace(evidence.reference, evidence_state="fixture"))
    assert not reconcile_contribution_profit(env, **inputs).measurement_verified
    inputs["evidence"]["refunds"] = evidence
    inputs["evidence"]["ground_truth_revenue"] = inputs["evidence"]["campaign_revenue"]
    result = reconcile_contribution_profit(env, **inputs)
    assert "payment_and_platform_evidence_not_independent" in result.evidence_blockers


def test_foreign_scope_redacts_raw_claims_and_spend(reviewed):
    env, inputs = reviewed
    inputs["scope"] = replace(inputs["scope"], workspace_id="other")
    result = reconcile_contribution_profit(env, **inputs)
    assert result.actual_spend is None
    assert result.actual_revenue_raw is None


def test_unverified_raw_spend_visible():
    env = create_commerce_experiment("Widget")
    result = reconcile_contribution_profit(env, campaign_revenue={"camp1": 500}, ground_truth_revenue=None, actual_spend=100)
    assert result.actual_revenue_raw == 500
    assert result.actual_spend == 100
    assert env.actual_spend == 0  # raw observation is not verified experiment spend
    assert result.contribution_profit is None


def test_artifact_saved(reviewed):
    env, inputs = reviewed
    result = reconcile_contribution_profit(env, **inputs)
    workspace = get_workspace_registry().get(env.workspace_id)
    assert ArtifactStore(workspace).load(env.experiment_id, "contribution_profit.json") == result.to_dict()
    assert env.outputs["contribution_profit_result"] == result.to_dict()


def test_reconciliation_exception_never_fallbacks(reviewed, monkeypatch):
    monkeypatch.setattr("backend.metrics.attribution.reconcile_revenue",
                        lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("boom")))
    env, inputs = reviewed
    result = reconcile_contribution_profit(env, **inputs)
    assert result.contribution_profit is None
    assert result.actual_revenue_reconciled is None
    assert result.evidence_blockers == ["reconciliation_failed"]


def test_zero_reviewed_revenue_undefined_margin(reviewed):
    env, inputs = reviewed
    inputs.update(campaign_revenue={}, ground_truth_revenue=0, refunds=0, chargebacks=0,
                  supplier_costs=0, payment_fees=0, actual_orders=0)
    result = reconcile_contribution_profit(env, **inputs)
    assert result.contribution_profit == -200
    assert result.contribution_margin is None
    assert result.measurement_verified


def test_refund_conflict_blocks(reviewed):
    env, inputs = reviewed
    inputs["refunds"] = 599
    assert "refunds_and_chargebacks_exceed_gross_receipts" in reconcile_contribution_profit(env, **inputs).evidence_blockers

def test_reviewed_statement_adapter_and_fail_closed_parse(reviewed):
    env, inputs = reviewed
    statement = {**inputs, "scope": inputs["scope"].to_dict(), "evidence": {
        name: {"scope": item.scope.to_dict(), "reference": item.reference.to_dict()}
        for name, item in inputs["evidence"].items()
    }}
    result = reconcile_reviewed_statement(env, statement)
    assert result.contribution_profit == 190
    decision = make_kill_scale_decision(env, result, roas=0.01)
    assert decision.decision == "blocked"
    assert "cohort" in decision.decision_reason
    assert decision.to_dict()["live_execution_authorized"] is False
    invalid = reconcile_reviewed_statement(env, {"scope": {}})
    assert invalid.contribution_profit is None
    assert make_kill_scale_decision(env, invalid, roas=99).decision == "blocked"


def test_foreign_period_raw_spend_not_presented_as_scope_actual(reviewed):
    env, inputs = reviewed
    source = inputs["evidence"]["actual_spend"]
    inputs["evidence"]["actual_spend"] = replace(source, scope=replace(source.scope, period_start="2025-12-01"))
    result = reconcile_contribution_profit(env, **inputs)
    assert result.actual_spend is None
    assert not result.measurement_verified

def test_direct_statement_fixture_label_not_promoted_by_review_flags(reviewed):
    env, inputs = reviewed
    evidence = inputs["evidence"]["refunds"]
    inputs["evidence"]["refunds"] = replace(
        evidence, reference=replace(evidence.reference, source_type="synthetic_review")
    )
    result = reconcile_contribution_profit(env, **inputs)
    assert not result.measurement_verified
    assert "unverified_evidence:refunds" in result.evidence_blockers
