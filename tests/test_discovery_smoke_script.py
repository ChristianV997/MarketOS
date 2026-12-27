"""Offline wording/count checks for scripts/run_discovery_smoke_test.py."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "run_discovery_smoke_test.py"


def _row(name, count, error=None, status="mock_fallback", fetched=True):
    return {
        "name": name, "credential_env_vars": [], "requires_auth": False,
        "status": status, "last_fetch_ts": 1.0 if fetched else None,
        "last_fetch_count": count, "last_error": error,
    }


def _run(monkeypatch, capsys, *args, signals, rows):
    from backend.discovery.registry import discovery_registry
    from core.signals import signal_engine

    monkeypatch.setattr(signal_engine, "get", lambda **_: signals)
    monkeypatch.setattr(discovery_registry, "status_report",
                        lambda: [dict(row) for row in rows])
    monkeypatch.setattr(sys, "argv", [str(_SCRIPT), *args])
    monkeypatch.setattr(sys, "path", list(sys.path))
    spec = importlib.util.spec_from_file_location("discovery_smoke_script", _SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert sys.path[0] == str(_SCRIPT.parents[1])
    assert module.main() == 0
    return capsys.readouterr().out


def test_no_data_is_not_reported_as_mock_data(monkeypatch, capsys):
    out = _run(monkeypatch, capsys, signals=[], rows=[
        _row("alibaba", 0, error="nonoperational_source_rows_excluded", status="error"),
        _row("amazon_bestsellers", 0),
        _row("reddit", None, status="not_registered", fetched=False),
    ])
    assert "100% mock" not in out
    assert "Mock sources" not in out
    assert "mock_fallback" not in out
    assert "no operational signals" in out
    assert "Sources with signals: 0/3   |   Errored: 1/3   |   No data: 2/3" in out


def test_delivering_sources_are_counted(monkeypatch, capsys):
    signal = {"product": "widget", "score": 0.9, "source": "reddit"}
    out = _run(monkeypatch, capsys, signals=[signal], rows=[
        _row("amazon_bestsellers", 4),  # registry still labels this mock_fallback
        _row("reddit", 1, status="live"),
    ])
    assert "Total signals: 1" in out
    assert "Sources with signals: 2/2   |   Errored: 0/2   |   No data: 0/2" in out
    assert "WARNING" not in out


@pytest.mark.parametrize("count,error,expected", [
    (3, None, "ok"), (0, None, "no_data"), (0, "boom", "error"),
])
def test_json_status_matches_the_fetch_outcome(monkeypatch, capsys, count, error, expected):
    out = _run(monkeypatch, capsys, "--json", signals=[], rows=[_row("s", count, error)])
    assert json.loads(out)["sources"][0]["status"] == expected
