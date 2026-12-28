"""The drawdown stop survives a restart: the capital peak is saved with the state."""
from __future__ import annotations

import json

import duckdb
import pytest

import backend.api as api
from backend.core.serializer import load, save
from backend.core.state import SystemState
from backend.risk import gate
from core.risk.global_risk_engine import GlobalRiskEngine


@pytest.fixture(params=["state.db", "state.json"])
def path(request, tmp_path):
    return str(tmp_path / request.param)


@pytest.fixture(autouse=True)
def engine(monkeypatch):
    engine = GlobalRiskEngine(max_daily_spend=1000.0, max_drawdown=0.30)
    monkeypatch.setattr(gate, "_engine", lambda: engine)


def _state(capital, peak=None):
    state = SystemState()
    state.capital = capital
    if peak is not None:
        state._peak_capital = peak
    return state


def _drop_peak(path):
    """Turn a saved file into one written before the peak was saved."""
    if path.endswith(".db"):
        with duckdb.connect(path) as con:
            con.execute("DROP TABLE capital_peak")
    else:
        with open(path) as f:
            data = json.load(f)
        del data["peak_capital"]
        with open(path, "w") as f:
            json.dump(data, f)


@pytest.mark.parametrize("read_only", [False, True])
def test_the_drawdown_stop_survives_a_restart(path, monkeypatch, read_only):
    monkeypatch.setattr(api, "_state", _state(600.0, peak=1000.0))
    assert gate.check_caps(10.0)["triggered_cap"] == "drawdown"

    save(api._state, path)
    monkeypatch.setattr(api, "_state", load(path, read_only=read_only))

    assert api._current_peak_capital() == 1000.0
    assert gate.check_caps(10.0)["triggered_cap"] == "drawdown"


def test_the_peak_survives_repeated_restarts(path):
    save(_state(600.0, peak=1000.0), path)
    save(load(path), path)
    assert load(path)._peak_capital == 1000.0


def test_a_gain_since_the_last_cycle_raises_the_saved_peak(path):
    save(_state(1200.0, peak=1000.0), path)
    assert load(path)._peak_capital == 1200.0


@pytest.mark.parametrize("read_only", [False, True])
def test_a_file_without_a_peak_still_loads(path, read_only):
    save(_state(600.0, peak=1000.0), path)
    _drop_peak(path)

    loaded = load(path, read_only=read_only)

    assert (loaded.capital, loaded._peak_capital) == (600.0, 600.0)


def test_an_old_file_gains_the_peak_on_the_next_save(path):
    save(_state(600.0), path)
    _drop_peak(path)
    save(_state(600.0, peak=1000.0), path)
    assert load(path)._peak_capital == 1000.0
