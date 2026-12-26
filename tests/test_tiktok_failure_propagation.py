"""Offline regressions for TikTok helper failures; no provider or credentials."""

from types import SimpleNamespace

import pytest

from backend.integrations import tiktok_ads as ads


@pytest.fixture
def offline(monkeypatch):
    monkeypatch.setattr(ads, "_DRY_RUN", True)
    monkeypatch.setattr(ads, "_roas_streaks", {})
    monkeypatch.setattr(ads, "_KILL_SPEND_RATIO", 1.2)
    monkeypatch.setattr(ads, "_KILL_ROAS_FLOOR", 0.8)
    monkeypatch.setattr(ads, "_post", lambda *_: pytest.fail("unexpected provider call"))
    monkeypatch.delenv("TIKTOK_ACCESS_TOKEN", raising=False)
    monkeypatch.delenv("TIKTOK_ADVERTISER_ID", raising=False)


def test_pause_exception_is_not_reported_as_killed(offline, monkeypatch):
    def fail_post(path, payload):
        assert path == "/campaign/status/update/"
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(ads, "_post", fail_post)
    ads._roas_streaks["cid"] = [2.0]
    assert ads.check_and_act("cid", 130, 100, 0.5) == "pause_failed"
    assert ads._roas_streaks["cid"] == [2.0]


def test_adgroup_exception_stops_launch(offline, monkeypatch):
    calls = []

    def fail_group(path, payload):
        calls.append(path)
        if path == "/campaign/create/":
            return {"code": 0, "data": {"campaign_id": "cid"}}
        if path == "/adgroup/create/":
            raise RuntimeError("synthetic failure")
        pytest.fail("ad creation must not follow a failed adgroup")

    monkeypatch.setattr(ads, "_post", fail_group)
    result = ads.launch_from_playbook({"product": "widget", "top_hooks": ["hook"]})
    assert result["status"] == "error"
    assert result["reason"] == "adgroup_create_failed"
    assert calls == ["/campaign/create/", "/adgroup/create/"]


def test_scale_denial_is_not_reported_as_scaled(offline, monkeypatch):
    monkeypatch.setattr(ads, "_SCALE_WIN_STREAK", 1)
    monkeypatch.setattr(ads, "_DRY_RUN", False)
    monkeypatch.setattr("backend.risk.gate.check_spend", lambda _: {
        "allowed": False, "reason": "synthetic_denial",
    })
    assert ads.check_and_act("cid", 50, 100, 2) == "scale_failed"


def test_launch_denied_before_any_create(offline, monkeypatch):
    monkeypatch.setattr(ads, "_DRY_RUN", False)
    monkeypatch.setattr("backend.risk.gate.check_spend", lambda _: {
        "allowed": False, "reason": "synthetic_denial",
    })
    result = ads.launch_from_playbook({"product": "widget"})
    assert result == {"status": "error", "reason": "risk_gate_blocked: synthetic_denial"}


def test_missing_group_id_is_not_fabricated(offline, monkeypatch):
    calls = []

    def missing_id(path, payload):
        calls.append(path)
        if path == "/campaign/create/":
            return {"code": 0, "data": {"campaign_id": "cid"}}
        if path == "/adgroup/create/":
            return {"code": 0, "data": {}}
        pytest.fail("ad creation must not follow a missing adgroup ID")

    monkeypatch.setattr(ads, "_post", missing_id)
    result = ads.launch_from_playbook({"product": "widget"})
    assert result == {"status": "error", "reason": "adgroup_create_failed", "campaign_id": "cid"}
    assert calls == ["/campaign/create/", "/adgroup/create/"]


def test_ad_failure_returns_partial_ids_not_success(offline, monkeypatch):
    def fail_ad(path, payload):
        if path == "/campaign/create/":
            return {"code": 0, "data": {"campaign_id": "cid"}}
        if path == "/adgroup/create/":
            return {"code": 0, "data": {"adgroup_id": "agid"}}
        raise RuntimeError("synthetic failure")

    monkeypatch.setattr(ads, "_post", fail_ad)
    result = ads.launch_from_playbook({"product": "widget", "top_hooks": ["a"]})
    assert result == {
        "status": "error", "reason": "ad_create_failed",
        "campaign_id": "cid", "adgroup_id": "agid", "ad_ids": [],
    }


def test_provider_rejection_is_not_treated_as_success(offline):
    response = SimpleNamespace(code=40001, message="synthetic private detail", data={})
    with pytest.raises(RuntimeError, match="^tiktok_provider_rejected$"):
        ads._unwrap(response)
