"""Wiring of the local compose stack: blank settings, state directories, stop and health."""
import os
import signal
import subprocess
import sys
from pathlib import Path

import yaml

import orchestrator.main as om

ROOT = Path(__file__).resolve().parents[1]

_NUMERIC_BLANKS = (
    "PROVIDER_STRIPE_MX_FEE_PCT", "PROVIDER_STRIPE_MX_FEE_FIXED_MXN",
    "PROVIDER_MERCADOPAGO_MX_FEE_PCT", "PROVIDER_MERCADOPAGO_MX_FEE_FIXED_MXN",
    "TIKTOK_BUDGET_DAILY", "TIKTOK_SCALE_WIN_STREAK", "TIKTOK_SCALE_MULTIPLIER",
    "TIKTOK_KILL_SPEND_RATIO", "TIKTOK_KILL_ROAS_FLOOR",
)


def _compose():
    return yaml.safe_load((ROOT / "docker-compose.yml").read_text())


def test_blank_numeric_settings_fall_back_to_defaults():
    env = {**os.environ, **{name: "" for name in _NUMERIC_BLANKS}}
    code = (
        "import backend.providers, backend.integrations.stripe_mx as s, "
        "backend.integrations.mercado_pago_mx as m, backend.integrations.tiktok_ads as t;"
        "print(s._FEE_PCT, m._FEE_PCT, t._BUDGET_DAILY, t._SCALE_WIN_STREAK)"
    )
    result = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env,
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stderr
    assert result.stdout.split()[-4:] == ["0.036", "0.0349", "50.0", "3"]


def test_app_services_wait_for_writable_state_directories():
    services = _compose()["services"]
    for name in ("api", "orchestrator"):
        assert services[name]["depends_on"]["state-init"] == {
            "condition": "service_completed_successfully"}
    assert services["state-init"]["user"] == "0"


def test_each_process_has_its_own_replay_database():
    services = _compose()["services"]
    assert services["api"]["environment"]["RUNTIME_REPLAY_DB"] == "state/runtime_replay.api.duckdb"
    assert "RUNTIME_REPLAY_DB" not in services["orchestrator"]["environment"]


def test_orchestrator_health_check_and_stop_signal():
    service = _compose()["services"]["orchestrator"]
    assert "http://127.0.0.1:9200/metrics" in service["healthcheck"]["test"]
    assert service["stop_signal"] == "SIGTERM"


def test_wait_for_next_tick_returns_once_shutdown_is_requested(monkeypatch):
    monkeypatch.setattr(om, "_shutdown_requested", False)
    monkeypatch.setattr(om, "TICK_INTERVAL", 3600.0)
    sleeps = []

    def _sleep(seconds):
        sleeps.append(seconds)
        om._shutdown_requested = True

    monkeypatch.setattr(om.time, "sleep", _sleep)
    om._wait_for_next_tick()
    assert sleeps == [0.5]


def test_sigint_requests_shutdown_and_leaves_a_second_interrupt_working(monkeypatch):
    monkeypatch.setattr(om, "_shutdown_requested", False)
    installed = []
    monkeypatch.setattr(om.signal, "signal", lambda *args: installed.append(args))
    om._handle_sigterm(signal.SIGINT, None)
    assert om._shutdown_requested is True
    assert installed == [(signal.SIGINT, signal.default_int_handler)]
