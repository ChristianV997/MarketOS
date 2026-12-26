"""The local halt switch and error redaction on paths outside the main gates."""
from __future__ import annotations

import threading

import pytest

from backend.commercial_intelligence import intelligence_runner
from backend.integrations import adobe_ajo
from backend.launch import orchestrator as launch_orchestrator
from backend.orchestration import transaction
from backend.risk import gate as risk_gate
from backend.orchestration.transaction import LaunchTransaction
from core.risk.global_risk_engine import GlobalRiskEngine

pytestmark = pytest.mark.usefixtures("live_approved")


@pytest.fixture(autouse=True)
def no_leftover_drawdown(monkeypatch):
    monkeypatch.setattr(risk_gate, "_capital_context", lambda: (0.0, 0.0))


def test_launch_transaction_launches_nothing_while_halted(monkeypatch):
    monkeypatch.setenv("MARKETOS_KILL_SWITCH", "1")
    calls: list[str] = []
    tx = LaunchTransaction(
        launchers={name: lambda *a, _n=name, **k: calls.append(_n) for name in ("tiktok", "meta")})

    result = tx.execute({"product": "widget", "page": {"url": "https://x"}, "ad_copy": {}}, budget_daily=50)

    assert result.status == "failed"
    assert calls == []


def test_intelligence_cycle_warning_carries_no_exception_text(monkeypatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("secret-path-/etc/canary")

    monkeypatch.setattr(intelligence_runner, "analyze_market_category", boom)

    warnings = intelligence_runner.run_commercial_intelligence_cycle()["warnings"]

    assert warnings == ["commercial_intelligence_partial:RuntimeError"]


def test_live_transaction_launches_count_against_the_daily_cap(monkeypatch):
    engine = GlobalRiskEngine(max_daily_spend=50.0)
    monkeypatch.setattr(risk_gate, "_engine", lambda: engine)
    monkeypatch.setattr(launch_orchestrator, "_platform_is_live", lambda _platform: True)
    launched: list[float] = []

    def launcher(_product, _url, budget, _copy):
        launched.append(budget)
        return {"platform": "tiktok", "status": "live", "campaign_id": "c1", "budget": budget}

    tx = LaunchTransaction(launchers={"tiktok": launcher})
    build = {"product": "widget", "page": {"url": "https://x"}, "ad_copy": {}}

    first = tx.execute(build, budget_daily=50, platforms=("tiktok",))
    second = tx.execute(build, budget_daily=50, platforms=("tiktok",))

    assert (first.status, second.status) == ("ok", "failed")
    assert launched == [50.0]
    assert engine.today_spend() == 50.0


def test_kill_switch_stops_ajo_scale_but_not_pause(monkeypatch):
    monkeypatch.setenv("MARKETOS_KILL_SWITCH", "1")

    assert adobe_ajo.apply_decision("c1", "scale")["status"] == "blocked"
    assert adobe_ajo.apply_decision("c1", "pause")["status"] != "blocked"


def test_a_launch_still_running_after_the_join_counts_against_the_cap(monkeypatch):
    engine = GlobalRiskEngine(max_daily_spend=50.0)
    monkeypatch.setattr(risk_gate, "_engine", lambda: engine)
    monkeypatch.setattr(launch_orchestrator, "_platform_is_live", lambda _platform: True)
    monkeypatch.setattr(transaction, "_LAUNCH_JOIN_SECONDS", 0.05)
    release = threading.Event()

    def hung(_product, _url, budget, _copy):
        release.wait(timeout=10)
        return {"platform": "tiktok", "status": "live", "campaign_id": "c1", "budget": budget}

    build = {"product": "widget", "page": {"url": "https://x"}, "ad_copy": {}}
    try:
        result = LaunchTransaction(launchers={"tiktok": hung}).execute(
            build, budget_daily=50, platforms=("tiktok",))
    finally:
        release.set()

    assert result.status == "failed"
    assert result.campaigns[0]["error"] == "launch_timeout"
    assert engine.today_spend() == 50.0
