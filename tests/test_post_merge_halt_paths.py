"""The local halt switch and error redaction on paths outside the main gates."""
from __future__ import annotations

from backend.commercial_intelligence import intelligence_runner
from backend.orchestration.transaction import LaunchTransaction


def test_launch_transaction_launches_nothing_while_halted(monkeypatch):
    monkeypatch.setenv("MARKETOS_KILL_SWITCH", "1")
    calls: list[str] = []
    tx = LaunchTransaction()
    tx.launchers = {name: lambda *a, _n=name, **k: calls.append(_n) for name in ("tiktok", "meta")}

    result = tx.execute({"product": "widget", "page": {"url": "https://x"}, "ad_copy": {}}, budget_daily=50)

    assert result.status == "failed"
    assert calls == []


def test_intelligence_cycle_warning_carries_no_exception_text(monkeypatch):
    def boom(*_args, **_kwargs):
        raise RuntimeError("secret-path-/etc/canary")

    monkeypatch.setattr(intelligence_runner, "analyze_market_category", boom)

    warnings = intelligence_runner.run_commercial_intelligence_cycle()["warnings"]

    assert warnings == ["commercial_intelligence_partial:RuntimeError"]
