"""Learning must count each observation once, and only observations that happened."""
from __future__ import annotations

import types

import pytest


def _row(event_id=None, *, product="Widget", roas=2.0, prediction=3.0, hook="Hook A"):
    row = {"product": product, "hook": hook, "angle": "Angle X", "roas": roas,
           "ctr": 0.03, "cvr": 0.02, "cost": 10.0, "prediction": prediction}
    if event_id:
        row["event_id"] = event_id
    return row


def _use_rows(monkeypatch, rows):
    import backend.api as api
    monkeypatch.setattr(api, "_state", types.SimpleNamespace(
        event_log=types.SimpleNamespace(rows=rows)))


# ── 1. simulation calibration ────────────────────────────────────────────────

@pytest.fixture
def sim(monkeypatch):
    import simulation.calibration as cal
    import simulation.calibrator as calibrator
    import simulation.engine as eng
    import core.signals as signals

    store = cal.CalibrationStore()
    corrector = calibrator.SimulationCalibrator()
    monkeypatch.setattr(cal, "calibration_store", store)
    monkeypatch.setattr(calibrator, "simulation_calibrator", corrector)
    monkeypatch.setattr(eng.simulation_engine, "warm_up", lambda *a, **k: True)
    monkeypatch.setattr(signals.signal_engine, "get", lambda: [])
    return types.SimpleNamespace(store=store, corrector=corrector, cal=cal)


def test_simulation_compares_the_rows_own_prediction_with_its_outcome(sim, monkeypatch):
    from simulation.integration import _run_simulation
    _use_rows(monkeypatch, [_row("a", roas=2.0, prediction=3.0)])

    assert _run_simulation()["outcomes_recorded"] == 1

    assert sim.store.summary()["mae"] == 1.0
    assert sim.corrector.correct("Widget", 3.0) < 3.0


@pytest.mark.parametrize("prediction", [None, "n/a", float("nan")])
def test_row_without_a_usable_prediction_is_not_a_perfect_one(sim, monkeypatch, prediction):
    from simulation.integration import _run_simulation
    _use_rows(monkeypatch, [_row("a", prediction=prediction)])

    result = _run_simulation()

    assert (result["status"], result["outcomes_recorded"]) == ("ok", 0)
    assert sim.store.summary()["total_records"] == 0


def test_repeated_simulation_ticks_record_each_row_once(sim, monkeypatch):
    from simulation.integration import _run_simulation
    rows = [_row(f"e{i}") for i in range(5)]
    _use_rows(monkeypatch, rows)

    for _ in range(10):
        result = _run_simulation()

    assert sim.store.total_paired == 5
    assert result["calibrated"] is False
    assert sim.corrector._global.total_updates == 5

    restarted = sim.cal.CalibrationStore()
    restarted.restore(sim.store.snapshot())
    monkeypatch.setattr(sim.cal, "calibration_store", restarted)
    assert _run_simulation()["outcomes_recorded"] == 0
    assert restarted.total_paired == 5


def test_event_rows_never_evict_observed_outcomes():
    from simulation.calibration import CalibrationStore
    store = CalibrationStore(max_records=3)
    store.record_prediction("Real", 2.0)
    assert store.record_outcome("Real", actual_roas=1.0)

    for i in range(10):
        store.record("Sim", 1.5, 1.0, key=f"e{i}")

    products = [r["product"] for r in store.recent_errors()]
    assert products == ["Real", "Sim", "Sim"]


def test_restore_drops_the_old_actual_versus_actual_pairs():
    from simulation.calibration import CalibrationStore
    store = CalibrationStore()
    store.restore({"records": [
        {"product": "Sim", "predicted": 1.2, "actual": 1.2, "ts": 1.0},
        {"product": "Real", "predicted": 2.0, "actual": 1.0, "ts": 2.0},
    ], "total_paired": 2})
    assert [r["product"] for r in store.recent_errors()] == ["Real"]
    assert store.total_paired == 1

    # A pair written by the fixed store is kept, even an exact one.
    store.record("Exact", 1.0, 1.0)
    again = CalibrationStore()
    again.restore(store.snapshot())
    assert again.total_paired == 2


# ── 2. feedback collection ───────────────────────────────────────────────────

@pytest.fixture
def feedback(monkeypatch, tmp_path):
    import core.content.feedback_ledger as ledger_mod
    import core.content.patterns as pat_mod
    import core.content.playbook as pb_mod

    path = str(tmp_path / "counted.json")
    playbooks, patterns = pb_mod.PlaybookMemory(), pat_mod.PatternStore()
    for store in (playbooks, patterns):
        monkeypatch.setattr(store, "_persist", lambda: None)
    monkeypatch.setattr(pb_mod, "playbook_memory", playbooks)
    monkeypatch.setattr(pat_mod, "pattern_store", patterns)

    def restart():
        monkeypatch.setattr(ledger_mod, "feedback_ledger", ledger_mod.FeedbackLedger(path))

    restart()
    return types.SimpleNamespace(playbooks=playbooks, patterns=patterns, restart=restart)


def _collect():
    from orchestrator.main import _run_feedback_collection
    result = _run_feedback_collection()
    assert result["status"] == "ok", result
    return result


def test_one_event_stays_one_piece_of_evidence(feedback, monkeypatch):
    from backend.decision.organic_gate import gate_launch
    _use_rows(monkeypatch, [_row("a")])

    for _ in range(15):
        _collect()
        feedback.restart()

    playbook = feedback.playbooks.get("Widget")
    assert playbook.evidence_count == 1
    assert not gate_launch(playbook)
    assert feedback.patterns.get_observation_count("Hook A") == 1


def test_distinct_events_all_count_even_after_the_log_is_trimmed(feedback, monkeypatch):
    rows = [_row(f"e{i}") for i in range(10)]
    _use_rows(monkeypatch, rows)
    _collect()
    del rows[:7]
    rows.append(_row("new"))
    _collect()
    assert feedback.playbooks.get("Widget").evidence_count == 11


def test_losing_rows_count_once_and_keep_the_winning_hooks(feedback, monkeypatch):
    rows = [_row("w", roas=3.0)]
    _use_rows(monkeypatch, rows)
    _collect()
    rows.append(_row("l", roas=1.0, hook="Weak hook"))
    _collect()
    _collect()

    playbook = feedback.playbooks.get("Widget")
    assert (playbook.evidence_count, playbook.estimated_roas) == (2, 2.0)
    assert playbook.top_hooks[0] == "Hook A"


def test_losses_seen_before_the_first_win_still_lower_the_estimate(feedback, monkeypatch):
    rows = [_row("l", roas=1.0)]
    _use_rows(monkeypatch, rows)
    _collect()
    assert feedback.playbooks.all() == []
    rows.append(_row("w", roas=3.0))
    _collect()
    assert feedback.playbooks.get("Widget").estimated_roas == 2.0


# ── row identity ─────────────────────────────────────────────────────────────

def test_rows_saved_before_ids_existed_survive_a_database_round_trip(tmp_path):
    from backend.core.db_serializer import load, save
    from backend.core.state import SystemState
    from backend.data.event_identity import event_row_key

    state = SystemState()
    row = _row(roas=1.2347, prediction=1.1113)
    row.update(cost=123.4567, revenue=152.43, variant=3)
    before = event_row_key(row)
    state.event_log.rows = [row]
    save(state, str(tmp_path / "state.db"))
    restored = load(str(tmp_path / "state.db")).event_log.rows[0]
    restored["velocity"] = 0.1  # learning adds fields after the row is logged
    assert event_row_key(restored) == before


def test_execution_cycle_gives_every_row_its_own_id(tmp_path):
    from backend.core.db_serializer import load, save
    from backend.core.state import SystemState
    from backend.execution.loop import run_cycle

    state = run_cycle(run_cycle(SystemState()))
    ids = [r["event_id"] for r in state.event_log.rows]
    assert ids and len(set(ids)) == len(ids)
    save(state, str(tmp_path / "state.db"))
    assert [r["event_id"] for r in load(str(tmp_path / "state.db")).event_log.rows] == ids
