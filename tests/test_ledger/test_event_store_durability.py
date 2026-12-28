"""EventStore with a second writer on the same file, and after a crash mid-write."""
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from filelock import FileLock

from backend.orchestration.event_store import EventStore

# The package re-exports the event_store instance under the module's own name.
event_store_module = importlib.import_module("backend.orchestration.event_store")
ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def path(tmp_path):
    return str(tmp_path / "events.jsonl")


def _ns(events):
    return [e["data"]["n"] for e in events]


def test_index_is_rebuilt_when_another_writer_appended_just_before(path):
    store, other = EventStore(path=path), EventStore(path=path)
    store.append("wf-1", "RefundIssued", data={"n": 1})
    assert _ns(store.events_of_type("RefundIssued")) == [1]  # index built

    other.append("wf-2", "RefundIssued", data={"n": 2})
    store.append("wf-3", "RefundIssued", data={"n": 3})  # no read in between

    assert _ns(store.events_of_type("RefundIssued")) == [1, 2, 3]


def test_own_appends_do_not_force_a_rebuild(path, monkeypatch):
    store = EventStore(path=path)
    store.append("wf-1", "OrderCreated", data={"n": 1})
    store.events_of_type("OrderCreated")
    monkeypatch.setattr(store, "_iter_events", lambda: pytest.fail("index was rebuilt"))
    store.append("wf-2", "OrderCreated", data={"n": 2})
    assert _ns(store.events_of_type("OrderCreated")) == [1, 2]


@pytest.mark.parametrize("index_first", [False, True])
def test_append_after_a_torn_final_line_is_kept(path, index_first):
    EventStore(path=path).append("wf-1", "RefundIssued", data={"n": 1})
    with open(path, "ab") as fh:
        fh.write(b'{"ts": 1.0, "workflow_id": "wf-2", "event": "Refu')
    before = Path(path).read_bytes()

    store = EventStore(path=path)
    if index_first:
        assert _ns(store.events_of_type("RefundIssued")) == [1]
    store.append("wf-3", "RefundIssued", data={"n": 3})
    store.append("wf-4", "RefundIssued", data={"n": 4})

    assert _ns(store.events_of_type("RefundIssued")) == [1, 3, 4]
    assert _ns(EventStore(path=path).events_of_type("RefundIssued")) == [1, 3, 4]
    after = Path(path).read_bytes()
    assert after.startswith(before + b"\n")  # existing bytes are never rewritten
    assert b"\n\n" not in after


def test_complete_final_line_without_newline_is_not_lost(path):
    record = {"ts": 1.0, "workflow_id": "wf-1", "event": "RefundIssued", "data": {"n": 1}}
    Path(path).write_text(json.dumps(record))
    store = EventStore(path=path)
    store.append("wf-2", "RefundIssued", data={"n": 2})
    assert _ns(store.events_of_type("RefundIssued")) == [1, 2]


def test_event_is_still_written_when_the_lock_is_stuck(path, monkeypatch):
    monkeypatch.setattr(event_store_module, "_LOCK_TIMEOUT_S", 0.05)
    store = EventStore(path=path)
    with FileLock(f"{os.path.abspath(path)}.lock"):
        store.append("wf-1", "RefundIssued", data={"n": 1})
    assert _ns(store.events_of_type("RefundIssued")) == [1]


def test_concurrent_processes_lose_nothing(path):
    code = (
        "import sys\n"
        "from backend.orchestration.event_store import EventStore\n"
        "s = EventStore(path=sys.argv[1])\n"
        "for i in range(100):\n"
        "    s.append(sys.argv[2], 'RefundIssued', data={'n': i, 'pad': 'x' * 9000})\n"
        "    assert sum(e['workflow_id'] == sys.argv[2] for e in s.events_of_type('RefundIssued')) == i + 1\n"
    )
    env = {**os.environ, "PYTHONPATH": str(ROOT)}
    writers = [subprocess.Popen([sys.executable, "-c", code, path, f"wf-{w}"], env=env, cwd=ROOT)
               for w in range(3)]
    store = EventStore(path=path)
    for i in range(100):
        store.append("wf-local", "RefundIssued", data={"n": i})
        store.events_of_type("RefundIssued")
    assert [w.wait(timeout=60) for w in writers] == [0, 0, 0]
    assert len(store.events_of_type("RefundIssued")) == 400
    assert len(Path(path).read_text().splitlines()) == 400
