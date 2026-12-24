"""Legacy automatic campaign proposals cannot authorize provider actions."""
import pytest


def _decision(campaign_id="c1", platform="tiktok", action="kill",
              current_budget=40.0, new_budget=0.0):
    return {"campaign_id": campaign_id, "platform": platform, "action": action,
            "current_budget": current_budget, "new_budget": new_budget}


def test_maintain_is_skipped():
    from backend.optimization.budget_actuator import apply_decision
    assert apply_decision(_decision(action="maintain"))["status"] == "skipped"


def test_missing_campaign_id_is_skipped():
    from backend.optimization.budget_actuator import apply_decision
    assert apply_decision(_decision(campaign_id="", action="kill"))["status"] == "skipped"


def test_unknown_platform_is_an_error():
    from backend.optimization.budget_actuator import apply_decision
    result = apply_decision(_decision(platform="bogus", action="kill"))
    assert result["status"] == "error"
    assert "unknown_platform" in result["error"]


@pytest.mark.parametrize("platform", ["meta", "tiktok"])
@pytest.mark.parametrize("action", ["kill", "scale_up", "scale_down"])
@pytest.mark.parametrize("flags", [{}, {"execution_authorized": True,
                                        "approval_id": "unverified-id",
                                        "decision_mode": "live", "profit": 100.0}])
def test_unscoped_decisions_cannot_call_providers(monkeypatch, platform, action, flags):
    calls = []
    for module, names in [
        ("tiktok_ads", ("pause_campaign", "scale_budget")),
        ("meta_ads_client", ("pause_campaign", "update_ad_set_budget")),
    ]:
        for name in names:
            monkeypatch.setattr(f"backend.integrations.{module}.{name}",
                                lambda *a, **kw: calls.append(a) or True)
    monkeypatch.setenv("BUDGET_APPLY_LIVE", "true")
    from backend.optimization.budget_actuator import apply_decision
    result = apply_decision({**_decision(platform=platform, action=action), **flags},
                            adgroup_id="claimed-adset")
    assert result["status"] == "blocked"
    assert result["reason"] == "verified_campaign_economics_and_approval_required"
    assert calls == []


def test_batch_summarizes_blocked_and_skipped():
    from backend.optimization.budget_actuator import apply_decisions_live
    decisions = [_decision(action="kill"), _decision(action="scale_up", campaign_id="c2",
                                                     platform="meta"),
                 _decision(action="maintain", campaign_id="c3")]
    result = apply_decisions_live(decisions, adgroup_ids={"c2": "as_2"})
    assert result["total"] == 3
    assert result["applied"] == 0
    assert result["blocked"] == 2
    assert result["errors"] == 0
    assert [r["status"] for r in result["results"]] == ["blocked", "blocked", "skipped"]
