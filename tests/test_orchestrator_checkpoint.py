"""Tests for orchestrator.main's restart-safe checkpointing.

Covers periodic checkpoint writes, SIGTERM handling, and the tick loop's
shutdown/checkpoint interplay — without touching commerce/scraping workers.
"""
import signal
import socket
import threading
from unittest.mock import MagicMock, patch

import pytest

import orchestrator.main as om
from core.system.phase_controller import Phase


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail any test here that resolves or dials a host, even if the error is
    swallowed by the code under test."""
    attempts = []

    def _deny(*args, **kwargs):
        attempts.append(args[:2])
        raise OSError("network disabled in test")

    monkeypatch.setattr(socket, "getaddrinfo", _deny)
    monkeypatch.setattr(socket.socket, "connect", _deny)
    monkeypatch.setattr(socket.socket, "connect_ex", _deny)
    # _write_checkpoint would push to S3 wherever a heartbeat bucket is set.
    monkeypatch.setattr("backend.aws.heartbeat.push_heartbeat", lambda **_: None)
    yield
    assert attempts == [], f"test reached the network: {attempts}"


# ── _write_checkpoint ─────────────────────────────────────────────────────────

def test_write_checkpoint_calls_serializer_save(monkeypatch):
    save_mock = MagicMock()
    monkeypatch.setattr("backend.core.serializer.save", save_mock)
    om._write_checkpoint(6)
    save_mock.assert_called_once()


def test_write_checkpoint_failure_does_not_raise(monkeypatch):
    monkeypatch.setattr(
        "backend.core.serializer.save",
        MagicMock(side_effect=RuntimeError("disk full")),
    )
    # Must not raise.
    om._write_checkpoint(6)


def test_write_checkpoint_increments_metrics_on_success(monkeypatch):
    monkeypatch.setattr("backend.core.serializer.save", MagicMock())
    with patch("backend.observability.metrics.checkpoint_writes_total") as writes_mock, \
         patch("backend.observability.metrics.checkpoint_last_write_ts") as ts_mock:
        om._write_checkpoint(6)
        writes_mock.inc.assert_called_once()
        ts_mock.set.assert_called_once()


def test_write_checkpoint_increments_failure_metric_on_error(monkeypatch):
    monkeypatch.setattr(
        "backend.core.serializer.save",
        MagicMock(side_effect=RuntimeError("boom")),
    )
    with patch("backend.observability.metrics.checkpoint_failures_total") as fail_mock:
        om._write_checkpoint(6)
        fail_mock.inc.assert_called_once()


# ── _restore_checkpoint ───────────────────────────────────────────────────────

def test_restore_checkpoint_assigns_loaded_state(monkeypatch):
    import backend.api as api

    sentinel_state = object()
    monkeypatch.setattr("backend.core.serializer.load", MagicMock(return_value=sentinel_state))
    monkeypatch.setattr(api, "_state", api._state)  # let monkeypatch capture + auto-revert _state
    from backend.orchestration.event_store import event_store
    monkeypatch.setattr(event_store, "incomplete_workflows", MagicMock(return_value=[]))
    om._restore_checkpoint()
    assert api._state is sentinel_state


def test_restore_checkpoint_handles_no_saved_state(monkeypatch):
    monkeypatch.setattr("backend.core.serializer.load", MagicMock(return_value=None))
    from backend.orchestration.event_store import event_store
    monkeypatch.setattr(event_store, "incomplete_workflows", MagicMock(return_value=[]))
    # Must not raise even when there's nothing to restore.
    om._restore_checkpoint()


def test_restore_checkpoint_logs_incomplete_workflows(monkeypatch, caplog):
    monkeypatch.setattr("backend.core.serializer.load", MagicMock(return_value=None))
    from backend.orchestration.event_store import event_store
    monkeypatch.setattr(event_store, "incomplete_workflows", MagicMock(return_value=[{"workflow_id": "wf-1"}]))
    with caplog.at_level("WARNING"):
        om._restore_checkpoint()
    assert any("incomplete_workflows" in r.message for r in caplog.records)


def test_restore_checkpoint_survives_serializer_failure(monkeypatch):
    monkeypatch.setattr(
        "backend.core.serializer.load",
        MagicMock(side_effect=RuntimeError("corrupt file")),
    )
    from backend.orchestration.event_store import event_store
    monkeypatch.setattr(event_store, "incomplete_workflows", MagicMock(return_value=[]))
    # Must not raise.
    om._restore_checkpoint()


# ── SIGTERM handling ───────────────────────────────────────────────────────────

def test_handle_sigterm_sets_shutdown_flag(monkeypatch):
    monkeypatch.setattr(om, "_shutdown_requested", False)
    om._handle_sigterm(signal.SIGTERM, None)
    assert om._shutdown_requested is True


# ── run() loop integration ────────────────────────────────────────────────────

def test_run_loop_exits_cleanly_on_shutdown_request(monkeypatch):
    """Simulate a SIGTERM mid-run: the loop should stop within a tick and
    perform a final checkpoint, without touching any commerce/scraping
    workers, the event bus, or any provider."""
    monkeypatch.setattr(om, "_shutdown_requested", False)
    monkeypatch.setattr(om, "_ORCHESTRATOR_STANDBY", False)
    monkeypatch.setattr(om, "TICK_INTERVAL", 0.01)
    monkeypatch.setattr(om, "_PHASE_WORKERS", {})
    monkeypatch.setattr(om, "_init_prometheus", lambda: None)
    monkeypatch.setattr(om, "_restore_checkpoint", lambda: None)
    monkeypatch.setattr(om, "_collect_metrics", lambda: {})
    monkeypatch.setattr(om, "phase_controller", MagicMock(tick=lambda _: Phase.RESEARCH))
    monkeypatch.setattr(om, "signal", MagicMock())  # avoid re-registering real handlers
    monkeypatch.setattr("backend.observability.sentry_init.init_sentry", lambda **_: None)
    checkpoint_calls = []
    monkeypatch.setattr(om, "_write_checkpoint", lambda tick: checkpoint_calls.append(tick))

    # Request shutdown from inside the first tick, not on a wall-clock timer.
    ticks = []

    def _emit_tick_then_shutdown(**kwargs):
        ticks.append(kwargs)
        om._handle_sigterm(signal.SIGTERM, None)

    monkeypatch.setattr("backend.events.emitter.emit_tick", _emit_tick_then_shutdown)

    run_thread = threading.Thread(target=om.run, daemon=True)
    run_thread.start()
    run_thread.join(timeout=30)

    assert not run_thread.is_alive(), "orchestrator.run() did not exit after shutdown request"
    assert len(ticks) == 1
    assert checkpoint_calls == [1]
