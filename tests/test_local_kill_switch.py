"""The local halt switch: an operator can stop spend without an identity provider, and only stop it."""
from __future__ import annotations

import pytest

import backend.core.persistence as persistence
from backend.risk import gate
from core.risk import global_risk_engine as engine_module
from core.risk.global_risk_engine import GlobalRiskEngine

pytestmark = pytest.mark.usefixtures("live_approved")


@pytest.fixture(autouse=True)
def isolated_switch(monkeypatch, tmp_path):
    monkeypatch.delenv("MARKETOS_KILL_SWITCH", raising=False)
    monkeypatch.delenv("MARKETOS_KILL_SWITCH_FILE", raising=False)
    monkeypatch.setattr(persistence, "STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setattr(gate, "_capital_context", lambda: (0.0, 0.0))


@pytest.fixture
def engine(monkeypatch):
    fresh = GlobalRiskEngine()
    monkeypatch.setattr(engine_module, "global_risk_engine", fresh)
    return fresh


def assert_halted(engine):
    assert engine.kill_switch_active is True
    status = engine.status()
    assert status["kill_switch_active"] is True
    assert status["kill_switch_reason"]
    verdict = gate.check_spend(5.0)
    assert (verdict["allowed"], verdict["adjusted_amount"], verdict["triggered_cap"]) == (False, 0.0, "kill_switch")


def assert_open(engine):
    assert engine.kill_switch_active is False
    assert gate.check_spend(5.0)["allowed"] is True


def test_no_switch_leaves_spend_open(engine):
    assert_open(engine)


@pytest.mark.parametrize("value", ["1", "true", "YES", "on", "halt"])
def test_environment_switch_halts_at_check_time(engine, monkeypatch, value):
    assert_open(engine)
    monkeypatch.setenv("MARKETOS_KILL_SWITCH", value)
    assert_halted(engine)


@pytest.mark.parametrize("value", ["", "0", "false", "No", "off"])
def test_environment_switch_off_values_do_not_halt(engine, monkeypatch, value):
    monkeypatch.setenv("MARKETOS_KILL_SWITCH", value)
    assert_open(engine)


def test_default_file_in_the_state_directory_halts_until_removed(engine, tmp_path):
    switch = tmp_path / "state" / "KILL_SWITCH"
    switch.parent.mkdir()
    switch.touch()
    assert_halted(engine)
    switch.unlink()
    assert_open(engine)


def test_file_path_can_be_overridden(engine, monkeypatch, tmp_path):
    monkeypatch.setenv("MARKETOS_KILL_SWITCH_FILE", str(tmp_path / "halt-now"))
    assert_open(engine)
    (tmp_path / "halt-now").write_text("0")  # presence halts, whatever the content
    assert_halted(engine)


def test_dangling_symlink_counts_as_present(engine, monkeypatch, tmp_path):
    link = tmp_path / "halt-link"
    try:
        link.symlink_to(tmp_path / "missing")
    except OSError as exc:
        if getattr(exc, "winerror", None) == 1314:
            pytest.skip("symlink creation requires Windows Developer Mode or elevation")
        raise
    monkeypatch.setenv("MARKETOS_KILL_SWITCH_FILE", str(link))
    assert_halted(engine)


def test_unreadable_switch_state_fails_closed(engine, monkeypatch):
    def refuse(path, *args, **kwargs):
        raise PermissionError(13, "denied", path)

    monkeypatch.setattr(engine_module.os, "lstat", refuse)
    assert_halted(engine)


def test_local_switch_cannot_resume_an_activated_switch(engine, monkeypatch):
    engine.activate_kill_switch(reason="operator")
    monkeypatch.setenv("MARKETOS_KILL_SWITCH", "0")
    assert_halted(engine)
    assert engine.status()["kill_switch_reason"] == "operator"


def test_deactivate_does_not_lift_the_local_switch(engine, monkeypatch):
    monkeypatch.setenv("MARKETOS_KILL_SWITCH", "1")
    engine.deactivate_kill_switch()
    assert_halted(engine)
