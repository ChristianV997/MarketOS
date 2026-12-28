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


def test_a_late_restore_does_not_roll_back_newer_work(tmp_path, monkeypatch):
    """The checkpoint is locked at startup and readable two ticks later."""
    import backend.api as api
    from backend.core import serializer

    path = str(tmp_path / "state.db")
    saved = SystemState()
    saved.capital, saved._peak_capital, saved.total_cycles = 700.0, 1000.0, 40
    save(saved, path)
    before = (tmp_path / "state.db").read_bytes()

    ticks, loads, cycles, ran = [], [], [], []
    real_load = serializer.load

    def _locked_until_third_tick(target):
        loads.append(target)
        if len(ticks) < 2:
            raise OSError("file is locked")
        return real_load(target)

    def _losing_cycle(state):
        cycles.append((len(ticks), state.capital))
        state.capital -= 10.0
        state.total_cycles += 1
        return state

    def _emit_tick(**_):
        ticks.append(1)
        if len(ticks) == 3:  # nothing wrote to the file while it was unreadable
            assert (tmp_path / "state.db").read_bytes() == before
        if len(ticks) == 4:
            om._shutdown_requested = True

    def _protective():
        ran.append(len(ticks))
        return {"status": "ok"}

    monkeypatch.setattr(serializer, "load", _locked_until_third_tick)
    monkeypatch.setattr("backend.execution.loop.run_cycle", _losing_cycle)
    monkeypatch.setattr("backend.events.emitter.emit_tick", _emit_tick)
    monkeypatch.setattr("backend.aws.heartbeat.push_heartbeat", lambda **_: None)
    monkeypatch.setattr("backend.observability.sentry_init.init_sentry", lambda **_: None)
    monkeypatch.setattr(api, "_state", SystemState())
    monkeypatch.setattr(om, "STATE_PATH", path)
    monkeypatch.setattr(om, "TICK_INTERVAL", 0)
    monkeypatch.setattr(om, "CHECKPOINT_EVERY_N_TICKS", 4)
    monkeypatch.setattr(om, "_RESTORE_RETRY_S", 0)
    monkeypatch.setattr(om, "_checkpoint_unreadable", False)
    monkeypatch.setattr(om, "_shutdown_requested", False)
    monkeypatch.setattr(om, "_ORCHESTRATOR_STANDBY", False)
    monkeypatch.setattr(om, "_init_prometheus", lambda: None)
    monkeypatch.setattr(om, "_pause_ads_while_halted", lambda: None)
    monkeypatch.setattr(om, "signal", MagicMock())
    monkeypatch.setattr(om, "phase_controller",
                        MagicMock(tick=lambda _: om.Phase.RESEARCH, status=lambda: {"signal_count": 0}))
    monkeypatch.setattr(om, "_PHASE_WORKERS",
                        {om.Phase.RESEARCH: [om._run_execution_cycle, _protective]})

    om.run()

    assert len(loads) > om._RESTORE_ATTEMPTS  # it did fail at startup and load later
    assert ran == [1, 2, 3, 4]  # work that does not need the state is not held
    # Every cycle that ran is still counted, on top of the saved state.
    assert api._state.total_cycles == 40 + len(cycles)
    assert api._state.capital == 700.0 - 10.0 * len(cycles)
    assert cycles == [(3, 700.0), (4, 690.0)]
    final = load(path)
    assert (final.capital, final._peak_capital, final.total_cycles) == (680.0, 1000.0, 42)


def test_spending_workers_wait_for_the_restored_state():
    assert om._NEEDS_RESTORED_STATE == {
        om._run_execution_cycle, om._run_commerce_cycle, om._run_dropship_pipeline, om._run_scaling}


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
