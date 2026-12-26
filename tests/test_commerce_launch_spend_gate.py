"""The commerce launcher obeys the kill switch, the daily cap and real creatives."""
from __future__ import annotations

import uuid

import pytest

from backend.commerce import CreativeBundle, LaunchExecutor
from backend.commerce import launch as launch_module
from backend.integrations import tiktok_ads
from backend.risk import gate as risk_gate
from core.risk.global_risk_engine import GlobalRiskEngine


def _bundle() -> CreativeBundle:
    uid = uuid.uuid4().hex
    return CreativeBundle(
        artifact_id=f"bundle-{uid}", workspace="commerce",
        product_id=uid, product_name="Widget", creative_id=uid,
    )


def _executor(calls: list) -> LaunchExecutor:
    def campaign(*, name, budget):
        calls.append(("campaign", budget))
        return {"campaign_id": f"c-{len(calls)}"}

    return LaunchExecutor(
        create_campaign=campaign,
        create_ad_group=lambda **_k: {"adgroup_id": "g1"},
        create_ad=lambda **_k: {"ad_id": "a1"},
        metrics_provider=lambda _ids: {},
    )


@pytest.fixture
def engine(monkeypatch):
    engine = GlobalRiskEngine(max_daily_spend=50.0)
    monkeypatch.setattr(risk_gate, "_engine", lambda: engine)
    monkeypatch.setattr(tiktok_ads, "_DRY_RUN", False)
    return engine


def test_kill_switch_stops_the_launch_before_any_call(monkeypatch, engine):
    monkeypatch.setenv("MARKETOS_KILL_SWITCH", "1")
    calls: list = []

    with pytest.raises(RuntimeError, match="risk_gate_blocked"):
        _executor(calls).execute(_bundle(), budget=20.0, dry_run=False)

    assert calls == []


def test_live_launches_are_capped_and_counted(engine):
    calls: list = []
    executor = _executor(calls)

    plan, _ = executor.execute(_bundle(), budget=80.0, dry_run=False)
    with pytest.raises(RuntimeError, match="risk_gate_blocked"):
        executor.execute(_bundle(), budget=20.0, dry_run=False)

    assert calls == [("campaign", 50.0)]
    assert plan.budget == 50.0
    assert engine.today_spend() == 50.0


def test_default_backend_refuses_placeholder_creatives_when_live(monkeypatch, engine):
    posted: list = []
    monkeypatch.setattr(tiktok_ads, "_post", lambda *a, **k: posted.append(a) or {})

    with pytest.raises(RuntimeError, match="video_ids_required"):
        LaunchExecutor().execute(_bundle(), budget=20.0, dry_run=False)

    assert posted == []
    assert engine.today_spend() == 0
