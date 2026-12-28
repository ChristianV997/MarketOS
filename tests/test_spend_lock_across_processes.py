"""Two processes must not both spend the same room under the daily cap."""
from __future__ import annotations

import time
import os
import subprocess
import sys
import threading
from pathlib import Path

import pytest

from backend.core import persistence
from backend.risk import gate

ROOT = Path(__file__).resolve().parents[1]

# Approval and the TikTok call are replaced in the child only: nothing is sent.
_LAUNCH = """
import sys, time
from backend.core import persistence
persistence.STATE_DIR = sys.argv[1]
from backend.integrations import tiktok_ads
from backend.risk import gate
gate.live_action_approved = lambda *args: True
tiktok_ads._DRY_RUN = False

def create(name, objective, budget):
    time.sleep(0.5)
    return "c_1"

tiktok_ads.create_campaign = create
print("ready", flush=True)
sys.stdin.readline()
print("launched" if tiktok_ads.create_campaign_within_cap("x", budget=10.0) else "refused")
"""


@pytest.fixture
def state(monkeypatch, tmp_path):
    monkeypatch.setattr(persistence, "STATE_DIR", str(tmp_path / "state"))
    return tmp_path / "state"


def test_only_one_process_gets_the_last_of_the_cap(state, tmp_path):
    env = {"PATH": os.environ.get("PATH", ""), "PYTHONPATH": str(ROOT), "HOME": str(tmp_path),
           "USERPROFILE": str(tmp_path), "MARKETOS_CONFIG_PATH": str(tmp_path / "credentials.json")}
    args = [sys.executable, "-c", _LAUNCH, str(state)]
    children = [subprocess.Popen(args, cwd=tmp_path, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                 text=True) for _ in range(3)]
    for child in children:  # none starts before all have finished importing
        assert child.stdout.readline() == "ready\n"
    for child in children:
        child.stdin.write("go\n")
        child.stdin.flush()
    answers = [child.communicate(timeout=90)[0].split()[-1] for child in children]
    assert sorted(answers) == ["launched", "refused", "refused"]


def test_live_spend_is_refused_when_other_processes_cannot_be_kept_out(state, live_approved):
    state.parent.mkdir(exist_ok=True)
    state.write_text("a file where the state folder should be")
    with gate.spend_lock:  # entering still works, for dry runs
        assert gate.check_spend(1.0)["reason"] == "spend_lock_unavailable"
    assert not gate.spend_lock.unshared


def test_it_can_be_taken_again_by_its_holder_and_is_freed_after_an_error(state):
    with pytest.raises(ValueError):
        with gate.spend_lock, gate.spend_lock:
            raise ValueError
    taken = []

    def other():
        with gate.spend_lock:
            taken.append(not gate.spend_lock.unshared)

    thread = threading.Thread(target=other)
    thread.start()
    thread.join(10)
    assert taken == [True]


def test_a_mixed_transaction_refuses_its_live_leg_while_the_lock_is_unshared(monkeypatch, tmp_path):
    from backend.launch import orchestrator
    from backend.orchestration import transaction
    from backend.risk import gate

    launched = []
    monkeypatch.setattr(orchestrator, "_platform_is_live", lambda platform: platform == "tiktok")
    monkeypatch.setattr(gate, "live_action_approved", lambda *a, **k: True)
    monkeypatch.setattr(gate, "check_caps",
                        lambda amount: {"allowed": True, "adjusted_amount": amount, "reason": "ok"})
    monkeypatch.setattr(type(gate.spend_lock), "unshared", property(lambda self: True))
    tx = transaction.LaunchTransaction()
    tx._launchers = {p: (lambda *a, p=p: launched.append(p) or {"platform": p, "status": "live"})
                     for p in ("tiktok", "meta")}

    tx.execute({"product": "p"}, budget_daily=5.0)

    assert launched == ["meta"]


def test_an_onboarding_launch_waiting_for_the_lock_does_not_stall_other_requests(monkeypatch):
    import asyncio
    from types import SimpleNamespace

    import backend.dropship
    from api import onboarding

    def slow_launch(product_ids, budget_daily):
        time.sleep(0.5)  # as if another process held the spend lock
        return {"launched": False, "reason": "none"}

    monkeypatch.setattr(backend.dropship, "run_selected_products", slow_launch)
    monkeypatch.setitem(onboarding._sessions, "s1", SimpleNamespace(
        step=3, store_info=SimpleNamespace(budget_daily=5.0), launched_campaigns=0))

    async def main():
        ticks = 0

        async def other_requests():
            nonlocal ticks
            while True:
                await asyncio.sleep(0.05)
                ticks += 1

        ticker = asyncio.create_task(other_requests())
        result = await onboarding.launch_campaigns(session_id="s1", product_ids=["p"])
        ticker.cancel()
        return result, ticks

    result, ticks = asyncio.run(main())

    assert result["reason"] == "none"
    assert ticks >= 3
