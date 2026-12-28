"""Saved state: capped history, an unreadable checkpoint and a failing cycle."""
from unittest.mock import MagicMock

import pytest

import orchestrator.main as om
from backend.core.db_serializer import load, query, save
from backend.core.state import SystemState
from backend.data.event_log import EventLog


def _rows(start, count):
    return [{"roas": 1.0, "n": n} for n in range(start, start + count)]


def test_history_keeps_saving_after_the_in_memory_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(EventLog, "MAX_ROWS", 100)
    path = str(tmp_path / "state.db")
    state = SystemState()
    state.event_log.log_batch(_rows(0, 100))
    save(state, path)
    state.event_log.log_batch(_rows(100, 30))
    save(state, path)
    save(state, path)  # nothing new: no duplicates

    assert query(path, "SELECT COUNT(*) FROM event_log") == [(130,)]

    restored = load(path)
    restored.event_log.log_batch(_rows(130, 5))
    save(restored, path)

    assert query(path, "SELECT COUNT(*) FROM event_log") == [(135,)]
    assert load(path).event_log.rows[-1]["n"] == 134


def test_an_unreadable_checkpoint_is_not_overwritten(monkeypatch):
    monkeypatch.setattr(om, "_checkpoint_unreadable", False)
    monkeypatch.setattr(om, "_RESTORE_RETRY_S", 0)
    monkeypatch.setattr("backend.aws.heartbeat.push_heartbeat", lambda **_: None)
    load_mock = MagicMock(side_effect=OSError("file is locked"))
    save_mock = MagicMock()
    monkeypatch.setattr("backend.core.serializer.load", load_mock)
    monkeypatch.setattr("backend.core.serializer.save", save_mock)

    assert om._restore_state() == "none"
    assert load_mock.call_count == om._RESTORE_ATTEMPTS
    om._write_checkpoint(6)
    save_mock.assert_not_called()

    load_mock.side_effect = None
    load_mock.return_value = None
    om._write_checkpoint(12)
    save_mock.assert_called_once()


def test_a_failing_cycle_is_reported_as_an_error(monkeypatch):
    calls = []

    def _fail(state):
        calls.append(state)
        raise ValueError("bad row")

    monkeypatch.setattr("backend.execution.loop.run_cycle", _fail)
    result = om._run_execution_cycle()

    assert result["status"] == "error"
    assert len(calls) == 1  # not run again on a blank state


def test_api_does_not_open_the_orchestrators_state_file_for_writing(monkeypatch, tmp_path):
    import asyncio
    from types import SimpleNamespace

    import backend.api as api

    path = tmp_path / "state.db"
    path.write_bytes(b"")
    opened = []
    monkeypatch.setattr(api, "STATE_PATH", str(path))
    monkeypatch.setattr(api, "_checkpoint_seen", None, raising=False)
    monkeypatch.setattr(api, "_ORCHESTRATOR_HANDLES_CYCLES", True)
    monkeypatch.setattr(api, "_bg_running", True)
    monkeypatch.setattr(api.threading, "Thread", lambda **_: SimpleNamespace(start=lambda: None))
    monkeypatch.setattr(api, "_start_runtime_services", lambda: None)
    monkeypatch.setattr(api, "_stop_runtime_services", lambda: None)
    monkeypatch.setattr("backend.core.serializer.load",
                        lambda _path, read_only=False: opened.append(read_only))

    async def exercise():
        async with api._lifespan(api.app):
            pass

    asyncio.run(exercise())
    assert opened == [True]
