"""Tests for backend.integrations.meta_ads_client.update_ad_set_budget —
Meta's mirror of tiktok_ads.scale_budget (Tier 2)."""
import os

import pytest

pytestmark = pytest.mark.usefixtures("live_approved")

os.environ.setdefault("META_DRY_RUN", "true")


def test_update_ad_set_budget_dry_run():
    from backend.integrations.meta_ads_client import update_ad_set_budget
    result = update_ad_set_budget("as_123", new_budget=60.0, current_budget=40.0)
    assert result is True


class TestCreateAdSetTargeting:
    def test_default_targeting_unchanged(self, monkeypatch):
        import backend.integrations.meta_ads_client as meta
        captured = {}

        class FakeAdSet:
            def __init__(self, parent_id=None, fbid=None):
                pass

            def api_create(self, params=None, **kw):
                captured.update(params)
                return {"id": "as_1"}

        monkeypatch.setattr(meta, "_live", lambda: True)
        monkeypatch.setattr(meta, "_ensure_api", lambda: None)
        monkeypatch.setattr(meta, "AdSet", FakeAdSet)
        meta.create_ad_set("camp_1", name="as1")
        assert captured["targeting"] == {"geo_locations": {"countries": ["US"]}}

    def test_custom_targeting_passed_through(self, monkeypatch):
        import backend.integrations.meta_ads_client as meta
        captured = {}

        class FakeAdSet:
            def __init__(self, parent_id=None, fbid=None):
                pass

            def api_create(self, params=None, **kw):
                captured.update(params)
                return {"id": "as_1"}

        monkeypatch.setattr(meta, "_live", lambda: True)
        monkeypatch.setattr(meta, "_ensure_api", lambda: None)
        monkeypatch.setattr(meta, "AdSet", FakeAdSet)
        custom = {"geo_locations": {"countries": ["MX"]}, "age_min": 25, "age_max": 44}
        meta.create_ad_set("camp_1", name="as1", targeting=custom)
        assert captured["targeting"] == custom


class TestLiveRiskGateWiring:
    def test_live_gates_and_records_only_the_delta(self, monkeypatch):
        import backend.integrations.meta_ads_client as meta

        class FakeAdSet:
            def __init__(self, fbid=None, parent_id=None):
                self.fbid = fbid

            def api_update(self, params=None, **kw):
                return {"id": self.fbid}

        monkeypatch.setattr(meta, "_is_dry_run", lambda: False)
        monkeypatch.setattr(meta, "_live", lambda: True)
        monkeypatch.setattr(meta, "_ensure_api", lambda: None)
        monkeypatch.setattr(meta, "AdSet", FakeAdSet)

        recorded = []
        monkeypatch.setattr("backend.risk.gate.check_spend",
                           lambda amount: recorded.append(("check", amount)) or
                           {"allowed": True, "adjusted_amount": amount})
        monkeypatch.setattr("backend.risk.gate.record_spend",
                           lambda amount: recorded.append(("record", amount)))

        ok = meta.update_ad_set_budget("as_1", new_budget=60.0, current_budget=40.0)
        assert ok is True
        assert recorded == [("check", 20.0), ("record", 20.0)]

    def test_kill_switch_blocks_live_scale_up(self, monkeypatch):
        import backend.integrations.meta_ads_client as meta

        calls = []

        class FakeAdSet:
            def __init__(self, fbid=None, parent_id=None):
                self.fbid = fbid

            def api_update(self, params=None, **kw):
                calls.append(params)
                return {"id": self.fbid}

        monkeypatch.setattr(meta, "_is_dry_run", lambda: False)
        monkeypatch.setattr(meta, "_live", lambda: True)
        monkeypatch.setattr(meta, "_ensure_api", lambda: None)
        monkeypatch.setattr(meta, "AdSet", FakeAdSet)

        from backend.risk.gate import _engine
        _engine().activate_kill_switch(reason="test")
        try:
            ok = meta.update_ad_set_budget("as_1", new_budget=60.0, current_budget=40.0)
        finally:
            _engine().deactivate_kill_switch()

        assert ok is False
        assert calls == []

    def test_scale_down_never_gated(self, monkeypatch):
        import backend.integrations.meta_ads_client as meta

        class FakeAdSet:
            def __init__(self, fbid=None, parent_id=None):
                self.fbid = fbid

            def api_update(self, params=None, **kw):
                return {"id": self.fbid}

        monkeypatch.setattr(meta, "_is_dry_run", lambda: False)
        monkeypatch.setattr(meta, "_live", lambda: True)
        monkeypatch.setattr(meta, "_ensure_api", lambda: None)
        monkeypatch.setattr(meta, "AdSet", FakeAdSet)

        gate_calls = []
        monkeypatch.setattr("backend.risk.gate.check_spend",
                           lambda amount: gate_calls.append(amount) or
                           {"allowed": True, "adjusted_amount": amount})

        ok = meta.update_ad_set_budget("as_1", new_budget=20.0, current_budget=40.0)
        assert ok is True
        assert gate_calls == []
