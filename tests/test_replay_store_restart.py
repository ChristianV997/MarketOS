"""RuntimeReplayStore across process restarts: the broker's sequence restarts at 1 each run."""
import pytest

pytest.importorskip("duckdb")

from backend.contracts.base import BaseArtifact
from backend.contracts.registry import ArtifactRegistry
from backend.pubsub.broker import EventEnvelope
from backend.runtime import replay_store as replay_store_module
from backend.runtime.replay_store import RuntimeReplayStore

T0 = 1_700_000_000.0


def _env(event_id, sequence_id, ts, type_="tick", payload=None):
    return EventEnvelope(event_id=event_id, type=type_, ts=ts, source="test",
                         payload=payload or {}, sequence_id=sequence_id)


def _run(path, name, count, ts):
    """One process lifetime: open the store, publish *count* events, exit."""
    store = RuntimeReplayStore(db_path=path)
    for i in range(1, count + 1):
        store.append(_env(f"{name}-{i}", i, ts + i))
    return store


def _close(store):
    store._conn.close()
    store._conn = None


def _ids(rows):
    return [r["event_id"] for r in rows]


@pytest.fixture
def path(tmp_path):
    return str(tmp_path / "replay.duckdb")


def test_reads_put_the_current_run_after_the_previous_one(path):
    _close(_run(path, "old", 20, T0))
    store = _run(path, "new", 5, T0 + 1000)

    assert _ids(store.recent(5)) == [f"new-{i}" for i in range(1, 6)]
    assert _ids(store.recent(7)) == ["old-19", "old-20"] + [f"new-{i}" for i in range(1, 6)]
    assert _ids(store.tail(2, event_type="tick")) == ["new-4", "new-5"]
    expected = [f"old-{i}" for i in range(1, 21)] + [f"new-{i}" for i in range(1, 6)]
    assert _ids(store.since(T0)) == expected
    assert _ids(store.since(T0, event_type="tick")) == expected
    # The stored sequence numbers themselves are untouched.
    assert [r["sequence_id"] for r in store.recent(2)] == [4, 5]


def test_run_order_does_not_depend_on_the_clock(path):
    _close(_run(path, "old", 5, T0 + 5000))
    store = _run(path, "new", 3, T0)  # clock was set back before the restart
    assert _ids(store.recent(3)) == ["new-1", "new-2", "new-3"]


def test_prune_after_restart_deletes_the_oldest_events(path, monkeypatch):
    monkeypatch.setattr(replay_store_module, "_MAX_ROWS", 1000)
    _close(_run(path, "old", 1000, T0))
    store = _run(path, "new", 500, T0 + 10_000)  # the 500th append prunes

    assert store.count() == 1000
    ids = _ids(store.recent(1000))
    assert ids == [f"old-{i}" for i in range(501, 1001)] + [f"new-{i}" for i in range(1, 501)]


def test_prune_still_removes_sequenced_events_before_artifact_records(path, monkeypatch):
    monkeypatch.setattr(replay_store_module, "_MAX_ROWS", 100)
    first = RuntimeReplayStore(db_path=path)
    first.append(_env("artifact", None, T0, type_="artifact.base.registered"))
    _close(first)
    store = _run(path, "new", 500, T0 + 1000)
    assert store.count() == 100
    assert _ids(store.recent(100))[0] == "artifact"


def test_old_events_without_a_sequence_number_do_not_crowd_out_new_ones(path, monkeypatch):
    monkeypatch.setattr(replay_store_module, "_MAX_ROWS", 100)
    first = RuntimeReplayStore(db_path=path)
    for i in range(100):
        first.append(_env(f"old-{i}", None, T0 + i))
    _close(first)
    store = _run(path, "new", 500, T0 + 1000)
    assert _ids(store.recent(100)) == [f"new-{i}" for i in range(401, 501)]


def test_artifact_records_beyond_their_cap_leave_room_for_new_events(path, monkeypatch):
    monkeypatch.setattr(replay_store_module, "_MAX_ROWS", 100)
    first = RuntimeReplayStore(db_path=path)
    for i in range(200):
        first.append(_env(f"art-{i}", None, T0 + i, type_="artifact.base.registered"))
    _close(first)
    store = _run(path, "new", 500, T0 + 1000)
    assert _ids(store.recent(100)) == (
        [f"art-{i}" for i in range(110, 200)] + [f"new-{i}" for i in range(491, 501)])


def test_prune_keeps_new_events_after_the_clock_is_set_back(path, monkeypatch):
    monkeypatch.setattr(replay_store_module, "_MAX_ROWS", 100)
    store = RuntimeReplayStore(db_path=path)
    for i in range(1000):
        ts = T0 + i if i < 500 else T0 - 3600 + i
        store.append(_env(f"e{i}", i + 1, ts))
    assert _ids(store.recent(100)) == [f"e{i}" for i in range(900, 1000)]


def test_sequence_still_decides_order_within_one_run(path):
    store = RuntimeReplayStore(db_path=path)
    # Concurrent publishers may reach the store out of order and with skewed timestamps.
    for seq, ts in ((2, T0), (3, T0 + 5), (1, T0 + 9)):
        store.append(_env(f"e{seq}", seq, ts))
    assert _ids(store.recent(10)) == ["e1", "e2", "e3"]
    assert _ids(store.since(T0)) == ["e1", "e2", "e3"]


def test_database_from_before_run_ids_is_upgraded_in_place(path):
    import duckdb
    conn = duckdb.connect(path)
    conn.execute("""
        CREATE TABLE runtime_events (event_id VARCHAR, type VARCHAR NOT NULL, ts DOUBLE NOT NULL,
            source VARCHAR, event_version INTEGER DEFAULT 1, correlation_id VARCHAR,
            sequence_id BIGINT, payload TEXT);
        CREATE INDEX ix_runtime_events_ts ON runtime_events (ts);
        CREATE INDEX ix_runtime_events_type ON runtime_events (type);
        CREATE INDEX ix_runtime_events_sequence ON runtime_events (sequence_id);
    """)
    for event_id, seq, ts in (("a-8", 8, T0), ("a-9", 9, T0 + 1), ("b-1", 1, T0 + 50), ("b-2", 2, T0 + 51)):
        conn.execute("INSERT INTO runtime_events VALUES (?, 'tick', ?, 's', 1, NULL, ?, '{}')",
                     [event_id, ts, seq])
    conn.close()

    store = _run(path, "c", 1, T0 + 100)
    assert _ids(store.recent(10)) == ["a-8", "a-9", "b-1", "b-2", "c-1"]
    _close(store)
    assert _ids(_run(path, "d", 1, T0 + 200).recent(2)) == ["c-1", "d-1"]


@pytest.mark.parametrize("later_ts", [T0, T0 - 60], ids=["same-timestamp", "clock-set-back"])
def test_hydration_keeps_the_latest_artifact_version_across_a_restart(path, monkeypatch, later_ts):
    def register(store, version, ts):
        artifact = BaseArtifact(artifact_id="art-1", metadata={"version": version})
        store.append(_env(f"v{version}", None, ts, type_="artifact.base.registered",
                          payload=artifact.to_dict()))

    store = RuntimeReplayStore(db_path=path)
    register(store, 1, T0)
    _close(store)
    store = RuntimeReplayStore(db_path=path)
    register(store, 2, later_ts)
    monkeypatch.setattr(replay_store_module, "runtime_replay_store", store)

    registry = ArtifactRegistry()
    assert registry.hydrate_from_replay() == 2
    assert registry.get("art-1").metadata["version"] == 2


def test_same_timestamp_events_keep_insertion_order(path):
    store = RuntimeReplayStore(db_path=path)
    for i in range(20):
        store.append(_env(f"e{i}", None, T0))
    expected = [f"e{i}" for i in range(20)]
    assert _ids(store.recent(20)) == expected
    assert _ids(store.since(T0)) == expected


def test_short_runs_do_not_grow_the_log_past_its_cap(path, monkeypatch):
    monkeypatch.setattr(replay_store_module, "_MAX_ROWS", 100)
    for run in range(6):  # no run reaches the every-500-appends prune
        _close(_run(path, f"r{run}", 60, T0 + run * 1000))
    store = RuntimeReplayStore(db_path=path)
    assert store.count() == 100
    assert _ids(store.recent(100))[-60:] == [f"r5-{i}" for i in range(1, 61)]


@pytest.mark.parametrize("event_type", [None, "note"])
def test_event_logged_without_a_sequence_number_is_the_newest(path, event_type):
    store = _run(path, "new", 10, T0)
    store.append(_env("logged", None, T0 + 100, type_="note"))
    assert _ids(store.recent(1, event_type=event_type)) == ["logged"]
    assert _ids(store.since(T0))[-1] == "logged"
    store.append(_env("later", 11, T0 + 101))
    assert _ids(store.recent(3)) == ["new-10", "logged", "later"]
    assert _ids(store.since(T0))[-3:] == ["new-10", "logged", "later"]


def test_events_dropped_while_another_process_holds_the_file_are_counted(path):
    import subprocess
    import sys

    from backend.observability.metrics import event_log_write_failures_total

    failures = event_log_write_failures_total.labels(backend="replay_store")
    holder = subprocess.Popen(
        [sys.executable, "-c",
         "import duckdb, sys; c = duckdb.connect(sys.argv[1]); print(flush=True); sys.stdin.read()", path],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert holder.stdout.readline() == "\n"
        store = RuntimeReplayStore(db_path=path)
        before = failures._value.get()
        for i in range(3):
            store.append(_env(f"lost-{i}", i + 1, T0 + i))
        assert failures._value.get() - before == 3
    finally:
        holder.communicate(timeout=30)

    store.append(_env("kept", 4, T0 + 4))  # recovers once the other process is gone
    assert _ids(store.recent(10)) == ["kept"]
