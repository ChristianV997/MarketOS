from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy
from dataclasses import replace
import threading

import pytest

from backend.contracts.events import Event
from backend.events.adapters.supabase import SupabaseEventRepository, SupabaseEventRepositoryError
from backend.events.repository import EventIdentityConflict


class FakeResponse:
    def __init__(self, data, count=None): self.data = data; self.count = count


class FakeQuery:
    def __init__(self, client):
        self.client = client
        self.filters = {}
        self.pending = None
        self.count = None
        self.orders = []
        self.bounds = None

    def upsert(self, row, *, on_conflict, ignore_duplicates, returning):
        assert on_conflict == "event_id" and ignore_duplicates is True and returning == "representation"
        self.pending = deepcopy(row)
        return self

    def select(self, _columns, count=None): self.count = count; return self
    def eq(self, key, value): self.filters[key] = value; return self
    def limit(self, _value): self.bounds = (0, _value - 1); return self
    def order(self, key, desc=False): self.orders.append((key, desc)); return self
    def range(self, start, end): self.bounds = (start, end); return self

    def execute(self):
        with self.client.lock:
            if self.pending:
                existing = any(row["event_id"] == self.pending["event_id"] for row in self.client.rows)
                if existing:
                    return FakeResponse([])
                self.client.rows.append(self.pending)
                if self.client.fail_after_insert:
                    raise TimeoutError("synthetic lost insert response")
                return FakeResponse([deepcopy(self.pending)])
            rows = [deepcopy(row) for row in self.client.rows
                    if all(row.get(key) == value for key, value in self.filters.items())]
            total = len(rows)
            for key, desc in reversed(self.orders):
                rows.sort(key=lambda row: row[key], reverse=desc)
            if self.bounds is not None:
                start, end = self.bounds
                self.client.reads.append((start, end, self.orders[:]))
                rows = rows[start:min(end + 1, start + self.client.server_cap)]
            return FakeResponse(rows, total if self.count == "exact" else None)


class FakeClient:
    def __init__(self):
        self.rows = []
        self.lock = threading.Lock()
        self.fail_after_insert = False
        self.server_cap = 2
        self.reads = []

    def table(self, _name): return FakeQuery(self)


def event() -> Event:
    return Event("mvp-event-1", "mvp", "public_signal", "signal-1", "public_signal_observed", 1, 1.0, source="test", payload={"title": "fixture"}, metadata={"dry_run": True})


def test_adapter_fails_closed_without_configuration_or_network() -> None:
    repository = SupabaseEventRepository(url="", key="")
    assert repository.configured is False
    with pytest.raises(SupabaseEventRepositoryError, match="unconfigured"):
        repository.append(event())


def test_adapter_is_explicit_and_supports_event_repository_shape_with_fake_client() -> None:
    repository = SupabaseEventRepository(client=FakeClient())
    result = repository.append(event())
    assert result.appended
    assert repository.get("mvp-event-1") == event()
    assert list(repository.stream())[0].replay_hash() == event().replay_hash()
    assert repository.append(event()).idempotent


def test_schema_is_workspace_scoped_and_security_first() -> None:
    schema = open("deploy/supabase/schema.sql", encoding="utf-8").read()
    for table in ("workspaces", "canonical_events", "public_signals", "artifacts", "run_envelopes", "source_readiness"):
        assert f"public.{table}" in schema
        assert f"alter table public.{table} enable row level security" in schema
    for index in ("event_type", "aggregate", "workspace_occurred", "correlation"):
        assert index in schema
    assert "service-role key" in schema.lower()


def test_restart_retry_and_conflicting_content_preserve_first_row():
    client = FakeClient()
    original = event()
    first = SupabaseEventRepository(client=client)
    assert first.append(original).appended
    restarted = SupabaseEventRepository(client=client)
    assert restarted.append(original).idempotent
    for repository in (first, restarted):
        for changed in (replace(original, workspace_id="other-workspace"),
                        replace(original, payload={"title": "different"})):
            with pytest.raises(EventIdentityConflict):
                repository.append(changed)
    assert client.rows == [original.to_dict()]


def test_concurrent_writers_share_primary_key_without_overwrite():
    client = FakeClient()
    barrier = threading.Barrier(2)
    def append(row):
        barrier.wait(timeout=2)
        try:
            return SupabaseEventRepository(client=client).append(row)
        except EventIdentityConflict as exc:
            return exc
    original = event()
    changed = replace(original, payload={"different": True})
    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = list(pool.map(append, [original, changed]))
    assert sum(isinstance(x, EventIdentityConflict) for x in (first, second)) == 1
    assert sum(getattr(x, "appended", False) for x in (first, second)) == 1
    assert len(client.rows) == 1
    assert client.rows[0] in [original.to_dict(), changed.to_dict()]


def test_lost_response_is_not_success_but_exact_explicit_retry_is_idempotent():
    client = FakeClient()
    client.fail_after_insert = True
    repository = SupabaseEventRepository(client=client)
    with pytest.raises(SupabaseEventRepositoryError, match="append failed"):
        repository.append(event())
    assert client.rows == [event().to_dict()]
    client.fail_after_insert = False
    assert SupabaseEventRepository(client=client).append(event()).idempotent


@pytest.mark.parametrize("response", [None, {"data": None}, {"data": "bad"}, {"data": [{}]}, {"data": [{}, {}]}])
def test_invalid_insert_representation_fails_closed(response):
    class BrokenQuery(FakeQuery):
        def execute(self): return response
    class BrokenClient(FakeClient):
        def table(self, _name): return BrokenQuery(self)
    with pytest.raises(SupabaseEventRepositoryError):
        SupabaseEventRepository(client=BrokenClient()).append(event())


@pytest.mark.parametrize("response", [None, {"data": []}, {"data": [{}, {}]}])
def test_empty_insert_without_exact_readback_fails_closed(response):
    class BrokenQuery(FakeQuery):
        def execute(self): return FakeResponse([]) if self.pending else response
    class BrokenClient(FakeClient):
        def table(self, _name): return BrokenQuery(self)
    with pytest.raises(SupabaseEventRepositoryError):
        SupabaseEventRepository(client=BrokenClient()).append(event())


def test_paginated_stream_tail_and_filters_use_exact_count_and_server_cap():
    client = FakeClient()
    repository = SupabaseEventRepository(client=client)
    rows = [replace(event(), event_id=f"event-{i}", occurred_at=float(i // 2),
                    event_type="other" if i == 4 else "public_signal_observed")
            for i in range(7)]
    repository.append_many(list(reversed(rows)))
    assert list(repository.stream()) == rows
    assert [start for start, _, _ in client.reads] == [0, 2, 4, 6]
    assert all(end - start < 500 and order == [("occurred_at", False), ("event_id", False)]
               for start, end, order in client.reads)
    client.reads.clear()
    assert list(repository.stream(event_type="public_signal_observed", aggregate_id="signal-1", limit=3)) == rows[:3]
    assert [start for start, _, _ in client.reads] == [0, 2]
    client.reads.clear()
    assert repository.tail(3) == rows[-3:]
    assert [start for start, _, _ in client.reads] == [0, 2]
    assert all(order == [("occurred_at", True), ("event_id", True)]
               for _, _, order in client.reads)
    assert repository.replay(since=1.0, until=2.0) == rows[2:6]
    assert repository.replay(limit=2) == rows[:2]


def test_zero_and_negative_limits_do_not_touch_unconfigured_client():
    repository = SupabaseEventRepository(url="", key="")
    for value in (0, -1):
        assert list(repository.stream(limit=value)) == []
        assert repository.tail(value) == []


@pytest.mark.parametrize("mode", ["missing-count", "bad-count", "count-drift", "empty-page",
                                  "malformed", "missing-field", "duplicate", "wrong-filter",
                                  "out-of-order", "oversized", "bad-nullable", "boolean-timestamp", "nonfinite-payload"])
def test_bad_later_page_never_yields_valid_prefix(mode):
    rows = [replace(event(), event_id=f"event-{i}", occurred_at=float(i)).to_dict()
            for i in range(4)]

    class BrokenQuery(FakeQuery):
        def execute(self):
            result = super().execute()
            if self.bounds[0] == 0:
                return result
            if mode == "missing-count": result.count = None
            if mode == "bad-count": result.count = True
            if mode == "count-drift": result.count += 1
            if mode == "empty-page": result.data = []
            if mode == "malformed": result.data = [None]
            if mode == "missing-field": result.data[0].pop("actor")
            if mode == "duplicate": result.data[0] = rows[0]
            if mode == "wrong-filter": result.data[0]["event_type"] = "other"
            if mode == "out-of-order": result.data[0]["occurred_at"] = -1
            if mode == "oversized": result.data.append(rows[-1])
            if mode == "bad-nullable": result.data[0]["workspace_id"] = 12
            if mode == "boolean-timestamp": result.data[0]["occurred_at"] = True
            if mode == "nonfinite-payload": result.data[0]["payload"]["amount"] = float("nan")
            return result

    class BrokenClient(FakeClient):
        def table(self, _name): return BrokenQuery(self)

    client = BrokenClient()
    client.rows = deepcopy(rows)
    iterator = SupabaseEventRepository(client=client).stream(event_type="public_signal_observed")
    with pytest.raises(SupabaseEventRepositoryError):
        next(iterator)


def test_empty_result_requires_exact_zero_count():
    repository = SupabaseEventRepository(client=FakeClient())
    assert list(repository.stream()) == []
