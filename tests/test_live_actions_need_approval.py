"""No approval step exists yet, so live ad launches and scale-ups are refused.

Pausing and budget cuts only reduce spend and must keep working.
"""
from __future__ import annotations

import pytest

from backend.integrations import adobe_ajo, meta_ads_client, tiktok_ads
from backend.risk import gate
from core.risk.global_risk_engine import GlobalRiskEngine


@pytest.fixture(autouse=True)
def open_caps(monkeypatch):
    """Caps wide open, so only the missing approval can refuse."""
    engine = GlobalRiskEngine(max_daily_spend=1_000_000.0)
    monkeypatch.setattr(gate, "_engine", lambda: engine)
    monkeypatch.setattr(gate, "_capital_context", lambda: (0.0, 0.0))
    return engine


@pytest.fixture
def live_tiktok(monkeypatch):
    """A live TikTok client on the real SDK with only the HTTP transport faked.

    Returns the write calls that would have left the machine. The campaign's
    budget on the platform is 10.
    """
    import json

    from business_api_client import rest

    sent: list[str] = []

    def transport(_self, method, url, *_args, **_kwargs):
        if method != "GET":
            sent.append(url.rstrip("/").split("/open_api/")[-1].split("/", 1)[-1])
        data = {"list": [{"campaign_id": "1", "budget": 10.0}]}
        body = json.dumps({"code": 0, "message": "OK", "data": data, "request_id": "r"})
        return type("Raw", (), {"status": 200, "data": body, "getheaders": lambda _: {},
                                "getheader": lambda _, name, default=None: default})()

    monkeypatch.setattr(rest.RESTClientObject, "request", transport)
    monkeypatch.setattr(tiktok_ads, "_DRY_RUN", False)
    monkeypatch.setenv("TIKTOK_ACCESS_TOKEN", "test-token")
    return sent


@pytest.fixture
def live_meta(monkeypatch):
    """A live Meta client whose ad set has a budget of 10; writes are recorded."""
    sent: list[str] = []

    class Stub:
        def __init__(self, *_args, **_kwargs):
            pass

        def api_get(self, fields):
            return {"daily_budget": "1000"}

        def api_update(self, params):
            sent.append(f"update {params}")

        def create_campaign(self, **_kwargs):
            sent.append("create")

        create_ad_set = create_ad = create_ad_creative = create_campaign

    for name in ("Campaign", "AdSet", "AdAccount"):
        monkeypatch.setattr(meta_ads_client, name, Stub)
    monkeypatch.setattr(meta_ads_client, "_is_dry_run", lambda: False)
    monkeypatch.setattr(meta_ads_client, "_live", lambda: True)
    monkeypatch.setattr(meta_ads_client, "_ensure_api", lambda: sent.append("sdk_init"))
    monkeypatch.setattr(meta_ads_client, "_call_with_guards", lambda _label, fn, **_k: fn())
    return sent


def test_nothing_is_approved():
    assert gate.live_action_approved() is False


def test_gate_refuses_a_live_amount_but_still_answers_a_proposal():
    assert gate.check_spend(10.0)["reason"] == "live_action_not_approved"
    assert gate.check_caps(10.0)["allowed"] is True


def test_tiktok_creates_nothing(live_tiktok):
    assert tiktok_ads.create_campaign(name="c", budget=10) == ""
    assert tiktok_ads.create_ad_group("1", name="g", daily_budget=10) == ""
    assert tiktok_ads.create_ad("1", "v", name="a") == ""
    assert tiktok_ads.launch_from_playbook({"product": "p", "video_ids": ["v"]})["status"] == "error"
    assert tiktok_ads.scale_budget("1", 20.0, current_budget=10.0) is False
    assert live_tiktok == []


def test_tiktok_can_still_pause_and_cut(live_tiktok):
    assert tiktok_ads.pause_campaign("1") is True
    assert tiktok_ads.scale_budget("1", 5.0, current_budget=10.0) is True
    assert live_tiktok == ["campaign/status/update", "campaign/update"]


def test_meta_creates_nothing(live_meta):
    assert meta_ads_client.create_campaign("c") == ""
    assert meta_ads_client.create_ad_set("1", "s") == ""
    assert meta_ads_client.create_ad("1", "a") == ""
    assert meta_ads_client.create_ads_batch("1", [{"name": "a"}]) == []
    assert meta_ads_client.update_ad_set_budget("1", 20.0, current_budget=10.0) is False
    assert live_meta == []


def test_meta_can_still_pause_and_cut(live_meta):
    assert meta_ads_client.pause_campaign("1") is True
    assert meta_ads_client.update_ad_set_budget("1", 5.0, current_budget=10.0) is True
    assert live_meta == ["sdk_init", "update {'status': 'PAUSED'}", "sdk_init", "update {'daily_budget': 500}"]


@pytest.mark.parametrize("new, recorded", [(15.0, 20.0), (float("nan"), 20.0), (5.0, float("inf"))])
def test_a_cut_that_would_raise_the_platform_budget_is_refused(live_tiktok, live_meta, new, recorded):
    """The platform holds 10, whatever our stale or bad record says."""
    assert tiktok_ads.scale_budget("1", new, current_budget=recorded) is False
    assert meta_ads_client.update_ad_set_budget("1", new, current_budget=recorded) is False
    assert live_tiktok == []
    assert [entry for entry in live_meta if entry != "sdk_init"] == []


def test_a_cut_is_refused_when_the_platform_budget_cannot_be_read(live_tiktok, live_meta, monkeypatch):
    monkeypatch.setattr(tiktok_ads, "_platform_budget", lambda _id: None)
    monkeypatch.setattr(meta_ads_client, "_platform_daily_budget", lambda _id: None)

    assert tiktok_ads.scale_budget("1", 5.0, current_budget=10.0) is False
    assert meta_ads_client.update_ad_set_budget("1", 5.0, current_budget=10.0) is False
    assert live_tiktok == []


def test_adobe_refuses_a_scale_up_only(monkeypatch):
    patched: list[dict] = []
    monkeypatch.setattr(adobe_ajo, "_is_configured", lambda: True)
    monkeypatch.setattr(adobe_ajo, "_patch_campaign", lambda _id, payload: patched.append(payload) or {})

    assert adobe_ajo.apply_decision("c1", "scale")["error"] == "live_action_not_approved"
    assert adobe_ajo.scale_campaign("c1", budget_multiplier=1.0)["error"] == "live_action_not_approved"
    adobe_ajo.apply_decision("c1", "scale", budget_multiplier=0.5)
    adobe_ajo.scale_campaign("c1", budget_multiplier=0.0)
    adobe_ajo.apply_decision("c1", "pause")

    assert patched == [{"budgetMultiplier": 0.5}, {"budgetMultiplier": 0.0}, {"status": "STOPPED"}]


def test_kill_switch_does_not_block_an_adobe_cut(monkeypatch, open_caps):
    patched: list[dict] = []
    monkeypatch.setattr(adobe_ajo, "_is_configured", lambda: True)
    monkeypatch.setattr(adobe_ajo, "_patch_campaign", lambda _id, payload: patched.append(payload) or {})
    monkeypatch.setenv("MARKETOS_KILL_SWITCH", "1")

    adobe_ajo.scale_campaign("c1", budget_multiplier=0.5)

    assert patched == [{"budgetMultiplier": 0.5}]


def test_a_refused_budget_is_not_recorded_as_the_campaigns_budget(monkeypatch):
    from types import SimpleNamespace

    from backend.optimization import budget_scaling
    from orchestrator import main

    refused, accepted = SimpleNamespace(budget=10.0), SimpleNamespace(budget=10.0)
    monkeypatch.setattr(main, "_campaign_artifacts", {"a": refused, "b": accepted})
    monkeypatch.setattr(budget_scaling, "compute_scaling_decisions", lambda: [
        {"campaign_id": "a", "action": "scale_up", "new_budget": 20.0},
        {"campaign_id": "b", "action": "scale_down", "new_budget": 5.0}])
    monkeypatch.setattr(budget_scaling, "apply_scaling_decisions",
                        lambda _decisions: {"not_actuated": ["a"]})

    main._run_budget_scaling.__wrapped__()

    assert (refused.budget, accepted.budget) == (10.0, 5.0)


def test_simulated_commerce_launch_needs_no_approval(monkeypatch):
    from backend.commerce import launch
    from tests.test_commerce_launch_spend_gate import _bundle

    monkeypatch.setattr(tiktok_ads, "_DRY_RUN", True)
    monkeypatch.setattr(launch, "_get_launch_state", lambda _plan: None)
    monkeypatch.setattr(launch, "_save_launch_state", lambda *a, **k: None)
    monkeypatch.setattr(launch, "_register_campaign_lineage", lambda *a, **k: None)

    plan, _outcome = launch.LaunchExecutor().execute(_bundle(), budget=20.0, dry_run=False)

    assert plan.status == "launched"


def test_a_mixed_transaction_refuses_only_the_live_leg(monkeypatch):
    from backend.launch import orchestrator
    from backend.orchestration.transaction import LaunchTransaction

    monkeypatch.setattr(orchestrator, "_platform_is_live", lambda platform: platform == "tiktok")
    calls: list[str] = []

    def launcher(name):
        return lambda *a: calls.append(name) or {"platform": name, "status": "live",
                                                 "campaign_id": name, "budget": 1.0}

    tx = LaunchTransaction(launchers={"tiktok": launcher("tiktok"), "meta": launcher("meta")})
    result = tx.execute({"product": "widget"}, budget_daily=10, platforms=("tiktok", "meta"))

    assert (result.status, calls) == ("partial", ["meta"])


def test_direct_platform_helpers_send_nothing(monkeypatch):
    import requests

    from core.ads.meta import create_ad
    from core.ads.tiktok import create_campaign

    monkeypatch.setattr(requests, "post", lambda *a, **k: pytest.fail("sent"))

    assert create_campaign("t", {}) == {"error": "live_action_not_approved"}
    assert create_ad("act", "t", {}) == {"error": "live_action_not_approved"}


def test_live_transaction_launches_nothing(monkeypatch):
    from backend.launch import orchestrator
    from backend.orchestration.transaction import LaunchTransaction

    monkeypatch.setattr(orchestrator, "_platform_is_live", lambda _platform: True)
    calls: list[str] = []
    tx = LaunchTransaction(launchers={"tiktok": lambda *a: calls.append("tiktok")})

    result = tx.execute({"product": "widget"}, budget_daily=10, platforms=("tiktok",))

    assert (result.status, calls) == ("failed", [])


def test_half_built_commerce_campaign_is_not_finished(monkeypatch):
    from types import SimpleNamespace

    from backend.commerce import launch
    from tests.test_commerce_launch_spend_gate import _bundle, _executor

    calls: list = []
    monkeypatch.setattr(launch, "_get_launch_state",
                        lambda _plan: SimpleNamespace(campaign_id="c1", adgroup_id="", ad_ids=(), budget=20.0))
    monkeypatch.setattr(launch, "_save_launch_state", lambda *a, **k: None)

    with pytest.raises(RuntimeError, match="live_action_not_approved"):
        _executor(calls).execute(_bundle(), budget=20.0, dry_run=False)

    assert calls == []


@pytest.mark.parametrize("provider", ["create_campaign", "create_ad_group", "create_ad"])
def test_any_injected_launch_provider_counts_as_live(monkeypatch, provider):
    from backend.commerce import launch

    monkeypatch.setattr(tiktok_ads, "_DRY_RUN", True)

    assert launch.LaunchExecutor(**{provider: lambda **_: {}})._injected_provider is True
    assert launch.LaunchExecutor()._injected_provider is False
