"""Two writers of one state file, a crash mid-write, and racing order transitions."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading

import pytest

from backend.core import persistence
from backend.data.repositories.order_repository import CommerceOrder, OrderRepository
from backend.operations.operations_registry import OperationsRegistry
from backend.workspaces.client_workspace import ClientWorkspace
from backend.workspaces.registry import WorkspaceRegistry


def leftovers(directory):
    return [name for name in os.listdir(directory) if name.endswith(".tmp")]


def test_two_writers_never_share_a_temp_file(tmp_path):
    path, failures = str(tmp_path / "state.json"), []

    def write(value):
        for _ in range(60):
            if not persistence.save_json_atomic(path, {"who": value, "pad": "x" * 5000}):
                failures.append(value)

    threads = [threading.Thread(target=write, args=(n,)) for n in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert failures == [] and json.loads((tmp_path / "state.json").read_text())["who"] in range(6)
    assert leftovers(tmp_path) == []


@pytest.mark.parametrize("broken", ["fsync", "replace"])
def test_a_failed_write_keeps_the_old_file(tmp_path, monkeypatch, broken):
    path = str(tmp_path / "state.json")
    assert persistence.save_json_atomic(path, {"v": 1})

    def fail(*_):
        raise OSError("disk full")

    monkeypatch.setattr(persistence.os, broken, fail)
    assert persistence.save_json_atomic(path, {"v": 2}) is False
    assert persistence.save_snapshot(path, lambda: {"v": 3}) is False
    monkeypatch.undo()
    assert persistence.load_json(path) == {"v": 1} and leftovers(tmp_path) == []


def test_a_slow_snapshot_cannot_put_old_state_back(tmp_path):
    path, state, started, release = str(tmp_path / "s.json"), {"n": 1}, threading.Event(), threading.Event()

    def slow():
        old = dict(state)
        started.set()
        release.wait(5)
        return old

    first = threading.Thread(target=persistence.save_snapshot, args=(path, slow))
    first.start()
    started.wait(5)
    state["n"] = 2
    second = threading.Thread(target=persistence.save_snapshot, args=(path, lambda: dict(state)))
    second.start()
    second.join(0.2)
    release.set()
    first.join(5)
    second.join(5)
    assert persistence.load_json(path) == {"n": 2}


def test_registry_saves_from_many_threads_all_survive_a_restart(tmp_path):
    path = tmp_path / "ops.json"
    registry = OperationsRegistry(path)

    class Plan:
        def __init__(self, plan_id):
            self.plan_id = plan_id

        def to_dict(self):
            return {"plan_id": self.plan_id}

    def add(worker):
        for n in range(25):
            registry.register_plan(Plan(f"{worker}-{n}"))

    threads = [threading.Thread(target=add, args=(n,)) for n in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(json.loads(path.read_text())["plans"]) == 150 and leftovers(tmp_path) == []


@pytest.fixture
def repo(tmp_path):
    repository = OrderRepository(str(tmp_path / "orders.db"))
    repository.record_order(CommerceOrder(order_id="o1", source="stripe", brand_id="b", product_id="p", qty=1,
                                          amount=1.0, currency="usd", customer_id="c1"))
    return repository


def test_only_one_of_two_racing_transitions_wins(repo, monkeypatch):
    read, both_read = repo.get_order, threading.Barrier(2)

    def get_order(order_id):
        order = read(order_id)
        both_read.wait(5)
        return order

    monkeypatch.setattr(repo, "get_order", get_order)
    results = []
    threads = [threading.Thread(target=lambda name=name: results.append(
        repo.update_fulfillment("o1", "PLACED", supplier_order_id=name))) for name in ("a", "b")]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == [False, True]


def refund_setup(repo, monkeypatch):
    import backend.commerce.orders as orders
    import backend.data.repositories.order_repository as module

    entries = {}

    class Roas:
        def ingest_orders(self, rows):
            entries.update({row.id: (row.total_price, row.created_at) for row in rows})

    monkeypatch.setattr(module, "order_repository", repo)
    monkeypatch.setattr(orders, "_get_roas_repo", lambda: Roas())
    return orders, entries


def test_a_refund_that_crashes_before_the_transition_can_be_redelivered(repo, monkeypatch):
    orders, entries = refund_setup(repo, monkeypatch)
    with monkeypatch.context() as crash:
        crash.setattr(repo, "update_fulfillment", lambda *a, **k: (_ for _ in ()).throw(KeyboardInterrupt))
        with pytest.raises(KeyboardInterrupt):
            orders.reverse_order("o1", "charge.refunded")
    assert repo.get_order("o1").fulfillment_status == "RECEIVED"
    assert orders.reverse_order("o1", "charge.refunded")["status"] == "ok"
    assert entries["refund_o1"][0] == -1.0


def test_a_refund_still_applies_when_the_order_moves_meanwhile(repo, monkeypatch):
    orders, _ = refund_setup(repo, monkeypatch)
    read, moved = repo.get_order, []

    def get_order(order_id):
        order = read(order_id)
        if len(moved) == 1:  # after reverse_order's own read, inside the first attempt
            moved.append(1)
            with repo._connect() as connection:
                connection.execute("UPDATE commerce_orders SET fulfillment_status = 'PLACED'")
        elif not moved:
            moved.append(1)
        return order

    monkeypatch.setattr(repo, "get_order", get_order)
    assert orders.reverse_order("o1", "charge.refunded")["status"] == "ok"
    assert read("o1").fulfillment_status == "REFUNDED"


def test_a_reversal_that_cannot_be_written_never_ships_and_is_not_lost(repo, monkeypatch):
    orders, entries = refund_setup(repo, monkeypatch)

    class Locked:
        def ingest_orders(self, rows):
            raise OSError("database is locked")

    with monkeypatch.context() as broken:
        broken.setattr(orders, "_get_roas_repo", lambda: Locked())
        with pytest.raises(OSError):
            orders.reverse_order("o1", "charge.refunded")
    assert repo.orders_by_status("RECEIVED") == [] and entries == {}
    orders.reverse_order("o1", "charge.refunded")  # Stripe sends it again
    first = dict(entries)
    orders.reverse_order("o1", "charge.dispute.created")
    assert entries == first and first["refund_o1"][0] == -1.0


def test_a_refunded_order_that_failed_is_never_placed_again(repo, monkeypatch):
    orders, _ = refund_setup(repo, monkeypatch)
    repo.update_fulfillment("o1", "FAILED")
    assert orders.reverse_order("o1", "charge.refunded")["status"] == "ok"
    assert repo.update_fulfillment("o1", "PLACED") is False


_ADD_WORKSPACES = """
import sys
from backend.workspaces.client_workspace import ClientWorkspace
from backend.workspaces.registry import WorkspaceRegistry
registry = WorkspaceRegistry(sys.argv[1])
for n in range(25):
    registry.register(ClientWorkspace(workspace_id=f"ws_{sys.argv[2]}_{n}", name=f"{sys.argv[2]}{n}"))
"""


def test_two_processes_do_not_drop_each_others_workspaces(tmp_path):
    path = tmp_path / "workspaces.json"
    writers = [subprocess.Popen([sys.executable, "-c", _ADD_WORKSPACES, str(path), name]) for name in ("a", "b", "c")]
    assert [writer.wait(timeout=60) for writer in writers] == [0, 0, 0]
    assert len(json.loads(path.read_text())) == 75


def test_an_unreadable_workspace_file_is_kept_not_replaced(tmp_path, caplog):
    path = tmp_path / "workspaces.json"
    path.write_text('{"ws_a": {"budget')
    WorkspaceRegistry(str(path)).register(ClientWorkspace(workspace_id="ws_b", name="b"))
    assert path.read_text() == '{"ws_a": {"budget' and "workspace_not_saved" in caplog.text


@pytest.mark.skipif(os.name == "nt", reason="POSIX file modes")
def test_the_lock_file_does_not_shut_out_another_user(tmp_path):
    before = os.umask(0o077)
    try:
        persistence.update_json(tmp_path / "state.json", lambda data: False)
    finally:
        os.umask(before)
    assert (tmp_path / "state.json.lock").stat().st_mode & 0o777 == 0o666
