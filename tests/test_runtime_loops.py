"""The API's background loops: one of each, and no stale writes over the orchestrator's state."""
from __future__ import annotations

import asyncio
import time
from types import SimpleNamespace

import pytest

import backend.api as api
from api.routes import cycle_control


@pytest.fixture(autouse=True)
def _restore_runner_flag(monkeypatch):
    monkeypatch.setattr(api, "_bg_running", True)


def _run_lifespan(monkeypatch, *, orchestrated):
    saved: list = []
    threads: list = []
    monkeypatch.setattr(api, "_ORCHESTRATOR_HANDLES_CYCLES", orchestrated)
    monkeypatch.setattr(
        api.threading, "Thread",
        lambda **kwargs: threads.append(kwargs) or SimpleNamespace(start=lambda: None),
    )
    monkeypatch.setattr("backend.core.serializer.load", lambda _path: None)
    monkeypatch.setattr("backend.core.serializer.save", lambda *args: saved.append(args))
    monkeypatch.setattr(api, "_start_runtime_services", lambda: None)
    monkeypatch.setattr(api, "_stop_runtime_services", lambda: None)

    async def exercise():
        async with api._lifespan(api.app):
            pass

    asyncio.run(exercise())
    return saved, threads


def test_api_leaves_the_state_file_to_the_orchestrator(monkeypatch):
    saved, _ = _run_lifespan(monkeypatch, orchestrated=True)
    assert saved == []


def test_api_saves_state_when_it_drives_the_cycles(monkeypatch):
    saved, _ = _run_lifespan(monkeypatch, orchestrated=False)
    assert len(saved) == 1


def test_shutdown_stops_the_research_loop(monkeypatch):
    _, threads = _run_lifespan(monkeypatch, orchestrated=False)
    (stop,) = [t["args"][0] for t in threads if t["target"] is api._research_runner]
    assert stop.is_set()


def test_a_quick_pause_and_resume_leaves_one_cycle_runner(monkeypatch):
    cycles: list = []
    started: list = []

    def sleep(_seconds):
        if len(cycles) == 1:  # both clicks land while the first runner sleeps
            cycle_control.pause_runner(None)
            cycle_control.resume_runner(None)
        else:
            api._bg_running = False

    monkeypatch.setattr(api, "_ORCHESTRATOR_HANDLES_CYCLES", False)
    monkeypatch.setattr(api, "_PROMETHEUS_OK", False)
    monkeypatch.setattr(api, "time", SimpleNamespace(time=time.time, sleep=sleep))
    monkeypatch.setattr(api, "_state", api._state)
    monkeypatch.setattr(api, "_last_cycle_at", None)
    monkeypatch.setattr("backend.execution.loop.run_cycle", lambda state: cycles.append(1) or state)
    monkeypatch.setattr("backend.runtime.state.build_snapshot", lambda _state: None)  # it polls live signals
    monkeypatch.setattr("backend.events.emitter.emit_snapshot", lambda *a, **k: None)
    monkeypatch.setattr(
        cycle_control, "threading",
        SimpleNamespace(Thread=lambda **kwargs: SimpleNamespace(start=lambda: started.append(kwargs["target"]))),
    )

    api._background_runner(api._runner_generation)

    assert started == [api._background_runner]
    assert len(cycles) == 1  # the superseded runner exits instead of carrying on beside the new one


def test_a_runner_superseded_before_it_first_runs_does_nothing(monkeypatch):
    cycles: list = []
    started: list = []

    monkeypatch.setattr(api, "_ORCHESTRATOR_HANDLES_CYCLES", False)
    monkeypatch.setattr(api, "_PROMETHEUS_OK", False)
    monkeypatch.setattr(api, "time", SimpleNamespace(time=time.time, sleep=lambda _s: setattr(api, "_bg_running", False)))
    monkeypatch.setattr(api, "_state", api._state)
    monkeypatch.setattr(api, "_last_cycle_at", None)
    monkeypatch.setattr("backend.execution.loop.run_cycle", lambda state: cycles.append(1) or state)
    monkeypatch.setattr("backend.runtime.state.build_snapshot", lambda _state: None)
    monkeypatch.setattr("backend.events.emitter.emit_snapshot", lambda *a, **k: None)
    monkeypatch.setattr(
        cycle_control, "threading",
        SimpleNamespace(Thread=lambda **kwargs: SimpleNamespace(start=lambda: started.append(kwargs))),
    )

    for _ in range(2):  # both pause/resume clicks land before either new thread has run
        cycle_control.pause_runner(None)
        cycle_control.resume_runner(None)
    started[0]["target"](*started[0].get("args", ()))

    assert cycles == []


def test_the_research_loop_survives_a_pause(monkeypatch):
    ticks: list = []

    class Stop:
        waits = 0

        def is_set(self):
            return self.waits >= 2

        def wait(self, _seconds):
            self.waits += 1
            api._bg_running = True  # resumed during the first wait

    monkeypatch.setattr(api, "_bg_running", False)
    monkeypatch.setattr("backend.jobs.research_trend_v1.build_research_registry", lambda: None)
    monkeypatch.setattr(
        "backend.jobs.scheduler.IngestionScheduler",
        lambda _registry: SimpleNamespace(tick=lambda: ticks.append(1)),
    )
    monkeypatch.setattr("backend.research.TrendRecordStore", lambda path: None)
    monkeypatch.setattr(api, "_research_intelligence_keywords", lambda _store: [])

    api._research_runner(Stop())

    assert len(ticks) == 1


def _run_orchestrated_runner(monkeypatch, tmp_path, between_passes):
    """Two passes of the API's runner over a real checkpoint file written as the orchestrator does."""
    import backend.learning.bandit_update as bandit
    import backend.learning.calibration as calibration
    import backend.learning.calibration_log as calibration_log
    import backend.regime.confidence as confidence
    from backend.core.serializer import save
    from backend.core.state import SystemState

    for holder, name in (  # loading a checkpoint replaces these process-wide stores
        (bandit.bandit_memory, "history"), (calibration.calibration_model, "errors"),
        (calibration_log.calibration_log, "history"), (confidence.regime_confidence, "history"),
    ):
        monkeypatch.setattr(holder, name, getattr(holder, name))
    path = str(tmp_path / "state.db")

    def checkpoint(total_cycles):
        state = SystemState()
        state.total_cycles = total_cycles
        save(state, path)

    checkpoint(1)
    seen: list = []
    passes: list = []

    def sleep(_seconds):
        passes.append(1)
        seen.append(api._state.total_cycles)
        if len(passes) == 1:
            between_passes(checkpoint, path)
        else:
            api._bg_running = False

    monkeypatch.setattr(api, "STATE_PATH", path)
    monkeypatch.setattr(api, "_ORCHESTRATOR_HANDLES_CYCLES", True)
    monkeypatch.setattr(api, "_checkpoint_seen", None, raising=False)
    monkeypatch.setattr(api, "_state", SystemState())
    monkeypatch.setattr(api, "time", SimpleNamespace(time=time.time, sleep=sleep))
    monkeypatch.setattr("backend.runtime.state.build_snapshot", lambda _state: None)
    monkeypatch.setattr("backend.events.emitter.emit_snapshot", lambda *a, **k: None)

    api._background_runner(api._runner_generation)
    return seen


def test_api_follows_the_orchestrators_checkpoints(monkeypatch, tmp_path):
    seen = _run_orchestrated_runner(monkeypatch, tmp_path, lambda checkpoint, _path: checkpoint(7))
    assert seen == [1, 7]


def test_an_unreadable_checkpoint_keeps_the_last_good_state(monkeypatch, tmp_path):
    def corrupt(_checkpoint, path):
        with open(path, "wb") as handle:
            handle.write(b"half written")

    assert _run_orchestrated_runner(monkeypatch, tmp_path, corrupt) == [1, 1]


@pytest.mark.parametrize("orchestrated, expected", [(False, ["start"]), (True, [])])
def test_sleep_consolidation_runs_in_the_api_only_when_it_drives_cycles(monkeypatch, orchestrated, expected):
    started: list = []
    monkeypatch.setattr(api, "_ORCHESTRATOR_HANDLES_CYCLES", orchestrated)
    monkeypatch.setattr(
        "backend.runtime.sleep.replay_scheduler.get_scheduler",
        lambda: SimpleNamespace(start=lambda: started.append("start")),
    )
    monkeypatch.setattr("backend.runtime.task_inventory.start_heartbeat_broadcaster", lambda **_: None)
    monkeypatch.setattr(
        "backend.contracts.registry.get_registry",
        lambda: SimpleNamespace(hydrate_from_replay=lambda: None),
    )

    api._start_runtime_services()

    assert started == expected


def test_orchestrator_consolidates_memory_in_every_phase():
    """With the API leaving sleep consolidation to it, no phase may go without."""
    import orchestrator.main as orchestrator

    missing = [
        phase.name for phase, workers in orchestrator._PHASE_WORKERS.items()
        if orchestrator._run_sleep_consolidation not in workers
    ]
    assert missing == []


def test_each_cycle_publishes_the_tick_the_dashboard_charts_plot(monkeypatch):
    from backend.runtime.state import RuntimeSnapshot

    ticks: list = []
    snapshot = RuntimeSnapshot(phase="RESEARCH", capital=912.0, avg_roas=1.7, win_rate=0.5, signal_count=3)
    monkeypatch.setattr(api, "_ORCHESTRATOR_HANDLES_CYCLES", False)
    monkeypatch.setattr(api, "_PROMETHEUS_OK", False)
    monkeypatch.setattr(api, "_bg_running", True)
    monkeypatch.setattr(api, "time", SimpleNamespace(time=time.time, sleep=lambda _s: setattr(api, "_bg_running", False)))
    monkeypatch.setattr(api, "_state", api._state)
    monkeypatch.setattr(api, "_last_cycle_at", None)
    monkeypatch.setattr("backend.execution.loop.run_cycle", lambda state: state)
    monkeypatch.setattr("backend.runtime.state.build_snapshot", lambda _state: snapshot)
    monkeypatch.setattr("backend.events.emitter.emit_snapshot", lambda *a, **k: None)
    monkeypatch.setattr("backend.events.emitter.emit_tick", lambda *a, **k: ticks.append((a, k)))

    api._background_runner(api._runner_generation)

    assert ticks == [(("RESEARCH",), {
        "avg_roas": 1.7, "capital": 912.0, "win_rate": 0.5, "signal_count": 3, "source": "api"})]
