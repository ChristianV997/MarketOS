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

    api._background_runner()

    assert started == [api._background_runner]
    assert len(cycles) == 1  # the superseded runner exits instead of carrying on beside the new one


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
