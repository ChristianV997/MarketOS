"""The commerce launcher obeys the kill switch, the daily cap and real creatives."""
from __future__ import annotations

import threading
import time
import uuid

import pytest

from backend.commerce import CreativeBundle, LaunchExecutor
from backend.commerce import launch as launch_module
from backend.integrations import tiktok_ads
from backend.risk import gate as risk_gate
from core.risk.global_risk_engine import GlobalRiskEngine

pytestmark = pytest.mark.usefixtures("live_approved")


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
    monkeypatch.setattr(risk_gate, "_capital_context", lambda: (0.0, 0.0))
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


def _fails_first_ad_group(budgets: list) -> LaunchExecutor:
    def ad_group(*, campaign_id, name, budget):
        budgets.append(budget)
        return {"adgroup_id": "" if len(budgets) == 1 else "g1"}

    executor = _executor([])
    executor.create_ad_group = ad_group
    return executor


def test_a_resumed_launch_keeps_the_capped_budget(engine):
    budgets: list = []
    executor = _fails_first_ad_group(budgets)
    bundle = _bundle()

    with pytest.raises(RuntimeError, match="ad group"):
        executor.execute(bundle, budget=80.0, dry_run=False)
    plan, _ = executor.execute(bundle, budget=80.0, dry_run=False)

    assert budgets == [50.0, 50.0]
    assert plan.budget == 50.0
    assert engine.today_spend() == 50.0


def test_kill_switch_stops_a_resume(monkeypatch, engine):
    budgets: list = []
    executor = _fails_first_ad_group(budgets)
    bundle = _bundle()
    with pytest.raises(RuntimeError, match="ad group"):
        executor.execute(bundle, budget=20.0, dry_run=False)
    monkeypatch.setenv("MARKETOS_KILL_SWITCH", "1")

    with pytest.raises(RuntimeError, match="risk_gate_blocked"):
        executor.execute(bundle, budget=20.0, dry_run=False)

    assert budgets == [20.0]


@pytest.mark.parametrize("amount", [0.0, -5.0, float("nan")])
def test_a_non_positive_budget_is_refused(engine, amount):
    calls: list = []

    with pytest.raises(RuntimeError, match="non_positive_budget"):
        _executor(calls).execute(_bundle(), budget=amount, dry_run=False)

    assert calls == []
    assert risk_gate.check_spend(amount)["allowed"] is False


def test_tiktok_never_swaps_a_zero_budget_for_the_default(monkeypatch, engine):
    posted: list = []
    monkeypatch.setattr(tiktok_ads, "_post", lambda *a, **k: posted.append(a) or {})

    assert tiktok_ads.create_campaign(name="c", budget=0.0) == ""
    assert tiktok_ads.create_ad_group("c1", name="g", daily_budget=0.0) == ""
    result = tiktok_ads.launch_from_playbook(
        {"product": "Widget", "estimated_roas": 0.0, "video_ids": ["v1"]})

    assert result["reason"] == "risk_gate_blocked: non_positive_budget"
    assert posted == []


def test_injected_providers_count_even_when_tiktok_is_dry_run(monkeypatch, engine):
    monkeypatch.setattr(tiktok_ads, "_DRY_RUN", True)

    _executor([]).execute(_bundle(), budget=20.0, dry_run=False)

    assert engine.today_spend() == 20.0


def test_concurrent_paths_cannot_share_the_same_headroom(monkeypatch, engine):
    def slow_post(*_a, **_k):
        time.sleep(0.2)
        return {}

    monkeypatch.setattr(tiktok_ads, "_post", slow_post)
    executor = _executor([])

    def slow_campaign(*, name, budget):
        time.sleep(0.2)
        return {"campaign_id": f"c-{uuid.uuid4().hex}"}

    executor.create_campaign = slow_campaign
    threads = [
        threading.Thread(target=executor.execute, args=(_bundle(),), kwargs={"budget": 40.0, "dry_run": False}),
        threading.Thread(target=tiktok_ads.scale_budget, args=("c-other", 40.0)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert engine.today_spend() == 50.0
