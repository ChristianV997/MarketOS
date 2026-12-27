from backend.contracts.events import Event
from backend.events.adapters.legacy import LegacyRuntimeReplayAdapter,LegacyWorkflowEventStoreAdapter
from backend.events.repository import JsonlEventRepository
import os
import pytest

def _event(i): return Event(f"e{i}",None,"workflow",f"wf{i}","step",1,float(i),source="test",payload={"i":i})

def test_jsonl_round_trip_order_and_torn_line(tmp_path):
    path=tmp_path/"events.jsonl"; repo=JsonlEventRepository(path);repo.append_many([_event(1),_event(2)])
    with path.open("a",encoding="utf-8") as handle: handle.write('{"broken"')
    loaded=JsonlEventRepository(path)
    assert [x.event_id for x in loaded.stream()]==["e1","e2"]
    assert len(path.read_text(encoding="utf-8").splitlines()) == 3


def test_jsonl_failed_sync_does_not_publish_or_poison_retry(tmp_path, monkeypatch):
    path = tmp_path / "events.jsonl"
    repo = JsonlEventRepository(path)
    repo.append(_event(1))
    before = path.read_bytes()
    fsync = os.fsync
    calls = 0

    def fail_once(fd):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise OSError("fixture sync failure")
        return fsync(fd)

    monkeypatch.setattr(os, "fsync", fail_once)
    with pytest.raises(OSError, match="fixture sync failure"):
        repo.append(_event(2))
    assert repo.get("e2") is None and path.read_bytes() == before
    result = repo.append(_event(2))
    assert result.appended and not result.idempotent
    assert JsonlEventRepository(path).get("e2").replay_hash() == _event(2).replay_hash()
    assert repo.append(_event(2)).idempotent


def test_jsonl_refuses_append_after_torn_tail(tmp_path):
    path = tmp_path / "events.jsonl"
    repo = JsonlEventRepository(path)
    repo.append(_event(1))
    with path.open("ab") as handle:
        handle.write(b'{"broken"')
    before = path.read_bytes()
    with pytest.raises(OSError, match="jsonl_incomplete_tail"):
        repo.append(_event(2))
    assert repo.get("e2") is None and path.read_bytes() == before


def test_jsonl_failed_rollback_disables_instance(tmp_path, monkeypatch):
    repo = JsonlEventRepository(tmp_path / "events.jsonl")

    def fail_sync(fd):
        raise OSError("fixture sync failure")

    monkeypatch.setattr(os, "fsync", fail_sync)
    with pytest.raises(OSError, match="fixture sync failure"):
        repo.append(_event(1))
    assert repo.get("e1") is None
    with pytest.raises(OSError, match="jsonl_repository_unusable"):
        repo.append(_event(1))


@pytest.mark.parametrize("path", [
    r"\\server\share\events.jsonl", r"\\?\C:\events.jsonl",
    "//server/share/events.jsonl", "https://example.invalid/events.jsonl",
    "file:///tmp/events.jsonl", "file:events.jsonl", "../events.jsonl",
])
def test_jsonl_rejects_nonlocal_or_redirected_path_syntax(path):
    with pytest.raises(ValueError, match="jsonl_path_not_local"):
        JsonlEventRepository(path)


def test_jsonl_rejects_linked_parent_before_loading(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    link = tmp_path / "link"
    try:
        link.symlink_to(real, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks unavailable")
    with pytest.raises(ValueError, match="jsonl_path_not_local"):
        JsonlEventRepository(link / "events.jsonl")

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
