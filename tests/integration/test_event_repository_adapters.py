from backend.contracts.events import Event
from backend.events.adapters.legacy import LegacyRuntimeReplayAdapter,LegacyWorkflowEventStoreAdapter
from backend.events.repository import JsonlEventRepository

def _event(i): return Event(f"e{i}",None,"workflow",f"wf{i}","step",1,float(i),source="test",payload={"i":i})

def test_jsonl_round_trip_order_and_torn_line(tmp_path):
    path=tmp_path/"events.jsonl"; repo=JsonlEventRepository(path);repo.append_many([_event(1),_event(2)])
    with path.open("a",encoding="utf-8") as handle: handle.write('{"broken"')
    loaded=JsonlEventRepository(path)
    assert [x.event_id for x in loaded.stream()]==["e1","e2"]
    assert len(path.read_text(encoding="utf-8").splitlines()) == 3

def test_legacy_workflow_adapter_normalizes_without_writing():
    class Store:
        def _iter_events(self): return iter([{"workflow_id":"wf","event":"workflow_started","ts":1,"data":{"safe":True}}])
    adapter=LegacyWorkflowEventStoreAdapter(Store());event=adapter.stream()[0]
    assert event.aggregate_type=="workflow" and adapter.read_only

def test_legacy_replay_adapter_normalizes_without_external_service():
    class Store:
        def tail(self,n,event_type=None): return [{"event_id":"r1","type":"tick","ts":1,"source":"test","payload":"{\"x\": 1}"}]
    event=LegacyRuntimeReplayAdapter(Store()).tail()[0]
    assert event.payload=={"x":1}


def test_torn_tail_is_readable_but_blocks_append_without_mutating_file(tmp_path):
    import pytest
    from backend.events.repository import EventRepositoryStorageError

    path = tmp_path / "events.jsonl"
    JsonlEventRepository(path).append(_event(1))
    with path.open("ab") as handle:
        handle.write(b'{"torn":')
    original = path.read_bytes()
    repo = JsonlEventRepository(path)
    assert [event.event_id for event in repo.stream()] == ["e1"]
    with pytest.raises(EventRepositoryStorageError):
        repo.append(_event(2))
    assert path.read_bytes() == original


def test_valid_unterminated_final_record_remains_visible_after_append(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_text(_event(1).canonical_json(), encoding="utf-8")
    JsonlEventRepository(path).append(_event(2))
    assert [event.event_id for event in JsonlEventRepository(path).stream()] == ["e1", "e2"]


def test_cold_restart_preserves_exact_duplicate_and_rejects_conflicting_identity(tmp_path):
    import pytest
    from dataclasses import replace
    from backend.events.repository import EventIdentityConflict, EventRepositoryStorageError

    path = tmp_path / "events.jsonl"
    event = _event(1)
    JsonlEventRepository(path).append(event)
    repo = JsonlEventRepository(path)
    assert repo.append(event).idempotent
    conflict = replace(event, workspace_id="different")
    with pytest.raises(EventIdentityConflict):
        repo.append(conflict)
    with path.open("ab") as handle:
        handle.write(conflict.canonical_json().encode())
    with pytest.raises(EventIdentityConflict):
        JsonlEventRepository(path)
    path.write_bytes(event.canonical_json().encode() + b"\n{broken}\n")
    with pytest.raises(EventRepositoryStorageError):
        JsonlEventRepository(path)


def test_failed_fsync_does_not_publish_memory_and_blocks_blind_retry(tmp_path, monkeypatch):
    import pytest
    from backend.events import repository
    path = tmp_path / "events.jsonl"
    repo = JsonlEventRepository(path)
    repo.append(_event(1))
    def fail(_fd):
        raise OSError("simulated fsync failure")
    monkeypatch.setattr(repository.os, "fsync", fail)
    with pytest.raises(repository.EventRepositoryStorageError):
        repo.append(_event(2))
    assert repo.get("e2") is None
    with pytest.raises(repository.EventRepositoryStorageError):
        repo.append(_event(3))
    monkeypatch.undo()
    # The write occurred before fsync raised. An operator may inspect and
    # reopen; this complete record then accepts only an exact retry.
    reopened = JsonlEventRepository(path)
    assert reopened.append(_event(2)).idempotent
    assert [event.event_id for event in reopened.stream()] == ["e1", "e2"]


def test_external_writer_change_blocks_stale_repository(tmp_path):
    import pytest
    from backend.events.repository import EventRepositoryStorageError
    path = tmp_path / "events.jsonl"
    first = JsonlEventRepository(path)
    stale = JsonlEventRepository(path)
    first.append(_event(1))
    with pytest.raises(EventRepositoryStorageError):
        stale.append(_event(2))
    assert [x.event_id for x in JsonlEventRepository(path).stream()] == ["e1"]


def test_single_instance_thread_order_matches_cold_restart(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    path = tmp_path / "events.jsonl"
    repo = JsonlEventRepository(path)
    with ThreadPoolExecutor(max_workers=4) as executor:
        list(executor.map(repo.append, [_event(i) for i in range(1, 25)]))
    assert [e.event_id for e in repo.stream()] == [e.event_id for e in JsonlEventRepository(path).stream()]


def test_batch_exact_duplicates_and_prior_committed_prefix_survive_conflict(tmp_path):
    import pytest
    from dataclasses import replace
    from backend.events.repository import EventIdentityConflict

    path = tmp_path / "events.jsonl"
    repo = JsonlEventRepository(path)
    results = repo.append_many([_event(1), _event(1)])
    assert [result.appended for result in results] == [True, False]
    assert results[1].idempotent
    with pytest.raises(EventIdentityConflict, match="conflicting canonical event identity"):
        repo.append_many([_event(2), replace(_event(1), payload={"sensitive": "do not expose"}), _event(3)])
    assert [row.event_id for row in JsonlEventRepository(path).stream()] == ["e1", "e2"]
