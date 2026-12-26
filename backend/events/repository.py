"""Local canonical event repositories; one writer instance per JSONL path.

Append batches remain sequential, not transactions. No network calls.
The external file revision check is diagnostic, not atomic compare-and-swap;
callers must ensure one writer even across processes.
"""
from __future__ import annotations

import json
import os
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Protocol, Sequence

from backend.contracts.events import Event


class EventIdentityConflict(ValueError):
    """An existing event ID identifies different canonical content."""


class EventRepositoryStorageError(RuntimeError):
    """Local journal cannot be safely read or extended."""


@dataclass(frozen=True)
class AppendResult:
    event_id: str
    appended: bool
    idempotent: bool = False


class EventRepository(Protocol):
    def append(self, event: Event) -> AppendResult: ...
    def append_many(self, events: Sequence[Event]) -> list[AppendResult]: ...
    def get(self, event_id: str) -> Event | None: ...
    def stream(self, event_type: str | None = None, aggregate_id: str | None = None, limit: int | None = None) -> Iterator[Event]: ...
    def replay(self, since: float | None = None, until: float | None = None, **filters) -> list[Event]: ...
    def tail(self, n: int = 100, event_type: str | None = None) -> list[Event]: ...


def _snapshot(event: Event) -> Event:
    # A frozen Event still holds mutable nested dicts. A canonical round trip
    # isolates caller-owned data and establishes the exact comparison bytes.
    return Event.from_dict(json.loads(event.canonical_json()))


class InMemoryEventRepository:
    """Test/golden-fixture repository with content-checked idempotency."""

    def __init__(self):
        self._events: list[Event] = []
        self._by_id: dict[str, Event] = {}
        self._lock = threading.Lock()

    def _duplicate(self, event: Event) -> AppendResult | None:
        existing = self._by_id.get(event.event_id)
        if existing is None:
            return None
        if existing.canonical_json() != event.canonical_json():
            raise EventIdentityConflict("conflicting canonical event identity")
        return AppendResult(event.event_id, False, True)

    def _publish(self, event: Event) -> AppendResult:
        self._events.append(event)
        self._by_id[event.event_id] = event
        return AppendResult(event.event_id, True)

    def append(self, event: Event) -> AppendResult:
        snapshot = _snapshot(event)
        with self._lock:
            return self._duplicate(snapshot) or self._publish(snapshot)

    def append_many(self, events: Sequence[Event]) -> list[AppendResult]:
        return [self.append(event) for event in events]

    def get(self, event_id: str) -> Event | None:
        with self._lock:
            event = self._by_id.get(event_id)
            return _snapshot(event) if event is not None else None

    def stream(self, event_type=None, aggregate_id=None, limit=None) -> Iterator[Event]:
        with self._lock:
            rows = [
                x for x in self._events
                if (event_type is None or x.event_type == event_type)
                and (aggregate_id is None or x.aggregate_id == aggregate_id)
            ]
            snapshots = [_snapshot(row) for row in (rows[:max(0, limit)] if limit is not None else rows)]
        yield from snapshots

    def replay(self, since=None, until=None, **filters) -> list[Event]:
        return [
            x for x in self.stream(**filters)
            if (since is None or x.occurred_at >= since) and (until is None or x.occurred_at <= until)
        ]

    def tail(self, n=100, event_type=None) -> list[Event]:
        return list(self.stream(event_type=event_type))[-n:] if n > 0 else []


class JsonlEventRepository(InMemoryEventRepository):
    """Local JSONL adapter; retain a torn final line but refuse new writes.

    A well-formed conflicting ID or malformed complete line is corruption,
    not an ignorable retry. File flush/fsync precedes memory publication.
    Locking covers threads sharing this instance, not distributed writers.
    """

    def __init__(self, path: str | Path):
        super().__init__()
        self.path = Path(path)
        self._write_blocked = False
        self._needs_separator = False
        self._file_version = None
        self._load()

    def _version(self):
        try:
            stat = self.path.stat()
        except FileNotFoundError:
            return None
        return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns)

    def _load(self):
        try:
            before = self._version()
            if before is None:
                return
            raw = self.path.read_bytes()
            after = self._version()
            if before != after:
                raise EventRepositoryStorageError("journal changed while loading")
            self._file_version = after
        except OSError:
            raise EventRepositoryStorageError("cannot read canonical journal") from None
        lines = raw.splitlines(keepends=True)
        for index, line in enumerate(lines):
            terminated = line.endswith(b"\n")
            if not line.strip():
                continue
            try:
                event = Event.from_dict(json.loads(line.decode("utf-8")))
            except (ValueError, TypeError, UnicodeError, RecursionError):
                if index == len(lines) - 1 and not terminated:
                    self._write_blocked = True
                    break
                raise EventRepositoryStorageError("malformed complete canonical journal record") from None
            # Deliberately outside parse exception handler: a valid conflicting
            # event is corruption even when it happens to be the final line.
            InMemoryEventRepository.append(self, event)
        self._needs_separator = bool(raw and not raw.endswith(b"\n"))

    def append(self, event: Event) -> AppendResult:
        snapshot = _snapshot(event)
        with self._lock:
            if self._write_blocked:
                raise EventRepositoryStorageError("journal requires operator recovery before append")
            try:
                if self._version() != self._file_version:
                    self._write_blocked = True
                    raise EventRepositoryStorageError("journal changed outside this writer")
                duplicate = self._duplicate(snapshot)
                if duplicate is not None:
                    return duplicate
                self.path.parent.mkdir(parents=True, exist_ok=True)
                content = (("\n" if self._needs_separator else "") + snapshot.canonical_json() + "\n").encode("utf-8")
                with self.path.open("ab") as handle:
                    if handle.write(content) != len(content):
                        raise OSError("short journal write")
                    handle.flush()
                    os.fsync(handle.fileno())
                self._file_version = self._version()
            except OSError:
                # The file may contain a partial or complete record by now;
                # do not publish memory, retry blindly, or silently truncate.
                self._write_blocked = True
                raise EventRepositoryStorageError("canonical journal append failed; reopen after review") from None
            self._needs_separator = False
            return self._publish(snapshot)
