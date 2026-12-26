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
    """A live TikTok client whose SDK calls are recorded, never sent."""
    from business_api_client.api.ad_api import AdApi
    from business_api_client.api.adgroup_api import AdgroupApi
    from business_api_client.api.campaign_creation_api import CampaignCreationApi

    sent: list[str] = []

    def record(name):
        def call(*_args, **_kwargs):
            sent.append(name)
            return type("Resp", (), {"code": 0, "message": "OK", "data": {}})()
        return call

    for api, method in ((CampaignCreationApi, "campaign_create"), (CampaignCreationApi, "campaign_status_update"),
                        (CampaignCreationApi, "campaign_update"), (AdgroupApi, "adgroup_create"), (AdApi, "ad_create")):
        monkeypatch.setattr(api, method, record(method))
    monkeypatch.setattr(tiktok_ads, "_DRY_RUN", False)
    monkeypatch.setenv("TIKTOK_ACCESS_TOKEN", "test-token")
    return sent


@pytest.fixture
def live_meta(monkeypatch):
    """A live Meta client; any SDK use would be recorded."""
    sent: list[str] = []
    monkeypatch.setattr(meta_ads_client, "_is_dry_run", lambda: False)
    monkeypatch.setattr(meta_ads_client, "_live", lambda: True)
    monkeypatch.setattr(meta_ads_client, "_ensure_api", lambda: sent.append("sdk_init"))
    monkeypatch.setattr(meta_ads_client, "_call_with_guards", lambda label, _fn, **_k: sent.append(label))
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
    assert live_tiktok == ["campaign_status_update", "campaign_update"]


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
    assert "1" in live_meta


def test_adobe_refuses_a_scale_up_only(monkeypatch):
    patched: list[dict] = []
    monkeypatch.setattr(adobe_ajo, "_is_configured", lambda: True)
    monkeypatch.setattr(adobe_ajo, "_patch_campaign", lambda _id, payload: patched.append(payload) or {})

    assert adobe_ajo.apply_decision("c1", "scale")["error"] == "live_action_not_approved"
    adobe_ajo.apply_decision("c1", "scale", budget_multiplier=0.5)
    adobe_ajo.apply_decision("c1", "pause")

    assert patched == [{"budgetMultiplier": 0.5}, {"status": "STOPPED"}]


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
