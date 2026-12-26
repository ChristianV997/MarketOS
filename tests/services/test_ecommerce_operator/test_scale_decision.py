"""Tests for services.ecommerce_operator.scale_decision.make_kill_scale_decision.

Covers every decision value in schemas.DECISIONS and confirms the decision
uses contribution profit, not ROAS alone.
"""
import backend.core.persistence as pers
import pytest
from services.ecommerce_operator.experiment import create_commerce_experiment
from services.ecommerce_operator.launch_guard import evaluate_launch_readiness
from services.ecommerce_operator.scale_decision import make_kill_scale_decision
from services.ecommerce_operator.schemas import ContributionProfitResult


@pytest.fixture(autouse=True)
def _isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(pers, "STATE_DIR", str(tmp_path))


def _envelope_with_kill_criteria(**kill_criteria):
    return create_commerce_experiment("Widget", budget_ceiling=1000.0,
                                      kill_criteria={"minimum_cohort_maturation_days": 3, **kill_criteria})


def _reviewed(env, *, roas=3.0, **metrics):
    return ContributionProfitResult(
        product_name="Widget", measurement_verified=True,
        measurement_scope={"workspace_id": env.workspace_id, "product_name": "Widget", "currency": "USD"},
        decision_roas=roas, **dict({"actual_spend": 5.0, "contribution_profit": 10.0,
                                  "contribution_margin": 0.1, "actual_orders": 25}, **metrics),
    )


def _mature_event_result(env, monkeypatch):
    """Actual canonical reviewed-event cutoff fixture, no constructed scale flag."""
    from services.ecommerce_operator.reviewed_events import reconcile_reviewed_events
    from services.ecommerce_operator.schemas import ContributionScope
    from tests.services.test_ecommerce_operator.test_reviewed_events import (
        fixture_rows, flatten, mature_reviews_for,
    )
    monkeypatch.setattr("services.ecommerce_operator.scale_decision._MIN_EVIDENCE_ORDERS", 1)
    scope = ContributionScope(env.workspace_id, "Widget", "USD", "2026-01-01", "2026-02-01", "UTC")
    groups = fixture_rows(scope)
    return reconcile_reviewed_events(env, scope=scope, events=flatten(groups), source_reviews=mature_reviews_for(scope, groups))


class TestBlockedDecision:
    def test_blocked_experiment_yields_blocked_decision(self):
        env = create_commerce_experiment("Widget")  # no prerequisites -> will be blocked
        evaluate_launch_readiness(env)
        contribution = ContributionProfitResult(product_name="Widget")

        decision = make_kill_scale_decision(env, contribution, roas=2.0)

        assert decision.decision == "blocked"


class TestKillDecision:
    def test_negative_contribution_profit_kills_regardless_of_roas(self):
        env = _envelope_with_kill_criteria(min_roas=1.0)
        contribution = _reviewed(env, roas=5.0, actual_spend=100.0, contribution_profit=-50.0, contribution_margin=-0.1,
        )
        # High ROAS alone must not save it — this is the "not just ROAS" requirement.
        decision = make_kill_scale_decision(env, contribution, roas=5.0)
        assert decision.decision == "kill"

    def test_auto_kill_raw_signal_kills(self):
        env = _envelope_with_kill_criteria(min_roas=0.5)
        contribution = _reviewed(env, roas=0.5, actual_spend=50.0, contribution_profit=10.0, contribution_margin=0.05,
        )
        # spend > 10 and roas < 0.8 triggers agents.auto_kill.should_kill
        decision = make_kill_scale_decision(env, contribution, roas=0.5)
        assert decision.decision == "kill"


class TestIterateOfferDecision:
    def test_low_contribution_margin_iterates_offer_not_creative(self):
        env = _envelope_with_kill_criteria(min_roas=0.5, min_contribution_margin=0.2)
        contribution = _reviewed(env, roas=2.0, actual_spend=5.0, contribution_profit=5.0, contribution_margin=0.05,
        )
        decision = make_kill_scale_decision(env, contribution, roas=2.0)
        assert decision.decision == "iterate_offer"


class TestIterateCreativeDecision:
    def test_low_roas_with_good_margin_iterates_creative(self):
        env = _envelope_with_kill_criteria(min_roas=2.0, min_contribution_margin=0.05)
        contribution = _reviewed(env, roas=1.0, actual_spend=5.0, contribution_profit=20.0, contribution_margin=0.4)
        decision = make_kill_scale_decision(env, contribution, roas=1.0)
        assert decision.decision == "iterate_creative"


class TestContinueTestDecision:
    def test_insufficient_orders_continues_test(self):
        env = _envelope_with_kill_criteria(min_roas=0.5, min_contribution_margin=0.05)
        contribution = _reviewed(env, actual_spend=5.0, contribution_profit=20.0,
            contribution_margin=0.4, actual_orders=3,
        )
        decision = make_kill_scale_decision(env, contribution, roas=3.0)
        assert decision.decision == "continue_test"


class TestScaleApprovedDecision:
    def test_strong_metrics_and_evidence_scale_approved(self, monkeypatch):
        env = _envelope_with_kill_criteria(min_roas=0.5, min_contribution_margin=0.05)
        contribution = _mature_event_result(env, monkeypatch)
        decision = make_kill_scale_decision(env, contribution, roas=3.0)
        assert decision.decision == "scale_approved"


class TestScaleCautiouslyDecision:
    def test_risk_gate_cap_yields_scale_cautiously(self, monkeypatch):
        monkeypatch.setattr(
            "backend.risk.gate.check_spend",
            lambda amount: {"allowed": True, "adjusted_amount": amount / 2, "reason": "daily_cap_reached", "triggered_cap": "daily"},
        )
        env = _envelope_with_kill_criteria(min_roas=0.5, min_contribution_margin=0.05)
        contribution = _mature_event_result(env, monkeypatch)
        decision = make_kill_scale_decision(env, contribution, roas=3.0, proposed_scale_amount=100.0)
        assert decision.decision == "scale_cautiously"


class TestDecisionReasonAndOutputsAndNeverRaises:
    def test_decision_reason_is_nonempty_string(self):
        env = _envelope_with_kill_criteria(min_roas=0.5)
        contribution = _reviewed(env, roas=1.0, contribution_profit=10.0)
        decision = make_kill_scale_decision(env, contribution, roas=1.0)
        assert isinstance(decision.decision_reason, str) and decision.decision_reason

    def test_decision_recorded_on_envelope_outputs(self):
        env = _envelope_with_kill_criteria(min_roas=0.5)
        contribution = _reviewed(env, contribution_profit=10.0, actual_orders=25)
        decision = make_kill_scale_decision(env, contribution, roas=3.0)
        assert env.outputs["scale_decision"] == decision.to_dict()

    def test_never_raises_when_auto_kill_check_fails(self, monkeypatch):
        monkeypatch.setattr("agents.auto_kill.should_kill", lambda event: (_ for _ in ()).throw(RuntimeError("boom")))
        env = _envelope_with_kill_criteria(min_roas=0.5)
        contribution = _mature_event_result(env, monkeypatch)
        decision = make_kill_scale_decision(env, contribution, roas=3.0)
        assert decision.decision in (
            "kill", "iterate_offer", "iterate_creative", "continue_test", "scale_cautiously", "scale_approved",
        )

@pytest.mark.parametrize("key,value", [
    ("min_roas", "2"), ("min_roas", float("nan")), ("min_roas", -1),
    ("min_contribution_margin", 2), ("min_contribution_margin", True),
    ("max_spend_before_kill", float("inf")), ("max_spend_before_kill", -5),
])
def test_invalid_thresholds_block(key, value):
    env = _envelope_with_kill_criteria(**{key: value})
    assert make_kill_scale_decision(env, _reviewed(env), roas=3).decision == "blocked"


def test_high_roas_cannot_bypass_test_spend_threshold():
    env = _envelope_with_kill_criteria(min_roas=1, max_spend_before_kill=20)
    result = _reviewed(env, actual_spend=20, roas=3)
    assert make_kill_scale_decision(env, result, roas=3).decision == "blocked"
    assert make_kill_scale_decision(env, _reviewed(env, actual_spend=15), roas=3, proposed_scale_amount=10).decision == "blocked"


def test_incremental_scale_cannot_exceed_remaining_experiment_budget(monkeypatch):
    env = _envelope_with_kill_criteria()
    env.inputs["budget_ceiling"] = 100
    result = _mature_event_result(env, monkeypatch)
    assert make_kill_scale_decision(env, result, roas=3, proposed_scale_amount=100).decision == "blocked"


@pytest.mark.parametrize("response", [None, {}, {"allowed":True,"adjusted_amount":float("nan"),"reason":"ok"},
                                      {"allowed":True,"adjusted_amount":101,"reason":"ok"},
                                      {"allowed":True,"adjusted_amount":-1,"reason":"ok"}])
def test_invalid_risk_response_blocks(monkeypatch, response):
    monkeypatch.setattr("backend.risk.gate.check_spend", lambda amount: response)
    env = _envelope_with_kill_criteria()
    result = _mature_event_result(env, monkeypatch)
    decision = make_kill_scale_decision(env, result, roas=3, proposed_scale_amount=100)
    assert decision.decision == "blocked"
    assert "risk gate denied" in decision.decision_reason
