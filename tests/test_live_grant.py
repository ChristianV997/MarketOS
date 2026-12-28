"""The operator's grant file is the only thing that approves live ad spend, and any doubt means refused."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from backend.risk import gate, live_grant


def _grant(**changes):
    now = datetime.now(timezone.utc)
    data = {"version": 1, "granted_by": "owner", "platforms": ["tiktok"], "max_daily_budget": 10,
            "issued_at": (now - timedelta(minutes=1)).isoformat(), "expires_at": (now + timedelta(hours=1)).isoformat()}
    data.update(changes)
    return data


@pytest.fixture
def grant_file(tmp_path, monkeypatch):
    """A grant path the app treats as read-only (tests may run as root, which can write anything)."""
    path = tmp_path / "live_grant.json"
    monkeypatch.setattr(live_grant, "GRANT_PATH", path)
    monkeypatch.setattr(live_grant, "_app_could_have_written", lambda _path: False)

    def write(data):
        path.write_text(data if isinstance(data, str) else json.dumps(data))
        return path

    return write


def test_no_file_approves_nothing(tmp_path, monkeypatch):
    monkeypatch.setattr(live_grant, "GRANT_PATH", tmp_path / "absent.json")

    assert live_grant.current_grant() is None
    assert gate.live_action_approved("tiktok", 1) is False
    assert gate.check_spend(1)["allowed"] is False


def test_a_current_grant_covers_only_its_platform_and_budget(grant_file):
    grant_file(_grant())

    assert gate.live_action_approved("tiktok", 10) is True
    assert gate.live_action_approved("tiktok") is True
    assert gate.live_action_approved("tiktok", 10.01) is False
    assert gate.live_action_approved("tiktok", 0) is False
    assert gate.live_action_approved("tiktok", float("nan")) is False
    assert gate.live_action_approved("meta", 1) is False
    assert gate.live_action_approved() is False


def test_deleting_the_file_revokes_at_once(grant_file):
    path = grant_file(_grant())
    assert gate.live_action_approved("tiktok") is True

    path.unlink()

    assert gate.live_action_approved("tiktok") is False


def _past(hours):
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()


def _ahead(hours):
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


@pytest.mark.parametrize("data", [
    "{not json", "[]", "x" * 5000,
    _grant(version=2), _grant(extra=True), _grant(granted_by=" "),
    _grant(platforms=[]), _grant(platforms=["tiktok", "google"]), _grant(platforms="tiktok"),
    _grant(max_daily_budget=0), _grant(max_daily_budget=True), _grant(max_daily_budget="10"),
    _grant(issued_at=_past(3), expires_at=_past(1)),
    _grant(issued_at=_ahead(1), expires_at=_ahead(2)),
    _grant(expires_at=_ahead(25)),
    _grant(issued_at="2026-01-01T00:00:00"),
], ids=lambda _: "bad")
def test_a_doubtful_file_is_no_grant(grant_file, data):
    grant_file(data)

    assert live_grant.current_grant() is None
    assert gate.live_action_approved("tiktok") is False


def test_a_file_the_app_can_write_is_ignored(tmp_path, monkeypatch):
    path = tmp_path / "live_grant.json"
    path.write_text(json.dumps(_grant()))
    monkeypatch.setattr(live_grant, "GRANT_PATH", path)
    monkeypatch.setattr(live_grant.os, "access", lambda *_args: True)

    assert live_grant.current_grant() is None


def test_the_daily_maximum_covers_spend_already_recorded(grant_file, monkeypatch):
    grant_file(_grant())

    class Engine:
        def today_spend(self):
            return 8.0

    monkeypatch.setattr(gate, "check_caps", lambda amount: {"allowed": True, "adjusted_amount": amount, "reason": "", "triggered_cap": ""})
    monkeypatch.setattr(gate, "_engine", lambda: Engine())

    assert gate.check_spend(2)["allowed"] is True
    assert gate.check_spend(2.5) == {"allowed": False, "adjusted_amount": 0.0, "reason": gate.NOT_APPROVED, "triggered_cap": "approval"}
