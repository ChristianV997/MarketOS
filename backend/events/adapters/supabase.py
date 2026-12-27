"""Optional Supabase adapter for canonical events.

It is deliberately not the default repository.  A caller must construct it
explicitly with a fake client (tests) or credentials (operator-owned runtime).
The adapter never falls back to a network client and never changes legacy
Supabase state tables.
"""
from __future__ import annotations

import json
import os
from typing import Any, Iterator, Sequence

from backend.contracts.events import Event
from backend.events.repository import AppendResult, EventIdentityConflict


class SupabaseEventRepositoryError(RuntimeError):
    """Configuration or transport error for the optional canonical adapter."""


def _strict_rows(response: Any) -> list[dict[str, Any]]:
    # An empty SQL result is evidence only if its response shape is valid.
    rows = response.get("data") if isinstance(response, dict) else getattr(response, "data", None)
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise SupabaseEventRepositoryError("invalid canonical event response")
    return rows


_PAGE_SIZE = 500


class SupabaseEventRepository:
    """Canonical `EventRepository` adapter backed by `canonical_events`.

    The service-role key must remain server-only.  The default schema enables
    RLS and exposes no public policy; direct browser access is intentionally
    outside this foundation.
    """

    def __init__(
        self,
        *,
        url: str | None = None,
        key: str | None = None,
        client: Any | None = None,
        table: str = "canonical_events",
    ) -> None:
        self.url = url if url is not None else os.getenv("SUPABASE_URL", "")
        self.key = key if key is not None else os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")
        self._client = client
        self.table = table

    @property
    def configured(self) -> bool:
        return self._client is not None or bool(self.url and self.key)

    def _get_client(self) -> Any:
        if self._client is not None:
            return self._client
        if not self.url or not self.key:
            raise SupabaseEventRepositoryError("Supabase canonical event adapter is unconfigured; set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY")
        try:
            from supabase import create_client  # Lazy import: no SDK/client on ordinary imports.
        except ImportError as exc:  # pragma: no cover - dependency is declared but optional installs exist.
            raise SupabaseEventRepositoryError("Supabase client package is unavailable") from exc
        self._client = create_client(self.url, self.key)
        return self._client

    @staticmethod
    def _row(event: Event) -> dict[str, Any]:
        return event.to_dict()

    @staticmethod
    def _event(row: dict[str, Any]) -> Event:
        return Event.from_dict({key: row.get(key) for key in Event.__dataclass_fields__})

    @classmethod
    def _verified_event(cls, row: dict[str, Any], event_id: str | None = None) -> Event:
        if not Event.__dataclass_fields__.keys() <= row.keys():
            raise SupabaseEventRepositoryError("incomplete canonical event response")
        # Validate the SQL envelope types before Event's permissive JSON
        # normalization can turn a malformed response into plausible evidence.
        if type(row["schema_version"]) is not int or type(row["occurred_at"]) not in (int, float):
            raise SupabaseEventRepositoryError("invalid canonical event field type")
        if any(row[key] is not None and not isinstance(row[key], str)
               for key in ("workspace_id", "causation_id", "correlation_id", "experiment_id", "actor")):
            raise SupabaseEventRepositoryError("invalid canonical event field type")
        # Reject non-JSON values and nonfinite numbers instead of letting the
        # canonical envelope normalize them silently.
        json.dumps({key: row[key] for key in Event.__dataclass_fields__}, allow_nan=False)
        observed = cls._event(row)
        if event_id is not None and observed.event_id != event_id:
            raise SupabaseEventRepositoryError("unexpected canonical event identity")
        return observed

    def append(self, event: Event) -> AppendResult:
        # No process-local shortcut: PostgreSQL's primary key is the arbiter.
        # Ignore conflicts atomically instead of ever updating existing data.
        # The stored representation must match the snapshot exactly.
        snapshot = Event.from_dict(json.loads(event.canonical_json()))
        try:
            table = self._get_client().table(self.table)
            response = table.upsert(
                self._row(snapshot), on_conflict="event_id",
                ignore_duplicates=True, returning="representation",
            ).execute()
            rows = _strict_rows(response)
            if len(rows) > 1:
                raise SupabaseEventRepositoryError("ambiguous canonical append response")
            if rows:
                observed = self._verified_event(rows[0], snapshot.event_id)
            else:
                # ON CONFLICT DO NOTHING returns no inserted row. An exact
                # readback, not the empty response, proves idempotent retry.
                observed = self.get(snapshot.event_id)
                if observed is None:
                    raise SupabaseEventRepositoryError("canonical conflict row unavailable for verification")
            if observed.canonical_json() != snapshot.canonical_json():
                raise EventIdentityConflict("conflicting canonical event identity")
            return AppendResult(snapshot.event_id, appended=bool(rows), idempotent=not rows)
        except (SupabaseEventRepositoryError, EventIdentityConflict):
            raise
        except Exception as exc:
            # The write may have committed before a transport failure. Do not
            # report success or retry blindly; a future explicit retry will
            # verify exact stored content without overwriting the first row.
            raise SupabaseEventRepositoryError(f"Supabase canonical append failed: {type(exc).__name__}") from None

    def append_many(self, events: Sequence[Event]) -> list[AppendResult]:
        return [self.append(event) for event in events]

    def get(self, event_id: str) -> Event | None:
        try:
            response = self._get_client().table(self.table).select("*").eq("event_id", event_id).limit(2).execute()
            rows = _strict_rows(response)
            if len(rows) > 1:
                raise SupabaseEventRepositoryError("ambiguous canonical get response")
            return self._verified_event(rows[0], event_id) if rows else None
        except SupabaseEventRepositoryError:
            raise
        except Exception as exc:
            raise SupabaseEventRepositoryError(f"Supabase canonical get failed: {type(exc).__name__}") from None

    def _read_events(
        self, event_type: str | None, aggregate_id: str | None,
        limit: int | None, *, descending: bool = False,
    ) -> list[Event]:
        """Read a bounded page at a time, verify the result before returning.

        Exact counts and page identity/order checks catch many common
        truncation and drift failures, but separate HTTP requests are not a
        transactional snapshot. Certification requires a stable source.
        """
        requested = None if limit is None else max(0, int(limit))
        if requested == 0:
            return []
        events: list[Event] = []
        seen: set[str] = set()
        total = None
        try:
            while total is None or len(events) < min(total, requested if requested is not None else total):
                offset = len(events)
                size = min(_PAGE_SIZE, requested - offset) if requested is not None else _PAGE_SIZE
                if total is not None:
                    size = min(size, total - offset)
                query = self._get_client().table(self.table).select("*", count="exact")
                query = query.order("occurred_at", desc=descending).order("event_id", desc=descending)
                if event_type is not None:
                    query = query.eq("event_type", event_type)
                if aggregate_id is not None:
                    query = query.eq("aggregate_id", aggregate_id)
                response = query.range(offset, offset + size - 1).execute()
                rows = _strict_rows(response)
                count = response.get("count") if isinstance(response, dict) else getattr(response, "count", None)
                if type(count) is not int or count < 0:
                    raise SupabaseEventRepositoryError("missing exact canonical event count")
                if total is None:
                    total = count
                elif count != total:
                    raise SupabaseEventRepositoryError("canonical event count changed during read")
                expected = min(size, total - offset)
                if len(rows) > expected or (not rows and expected > 0):
                    raise SupabaseEventRepositoryError("inconsistent canonical event page")
                for row in rows:
                    observed = self._verified_event(row)
                    if ((event_type is not None and observed.event_type != event_type)
                            or (aggregate_id is not None and observed.aggregate_id != aggregate_id)):
                        raise SupabaseEventRepositoryError("canonical event page violates requested filter")
                    if observed.event_id in seen:
                        raise SupabaseEventRepositoryError("duplicate canonical event identity in read")
                    # Text tie-break ordering follows the database's collation,
                    # which may not match Python's Unicode code-point ordering.
                    if events:
                        previous = events[-1].occurred_at
                        if (observed.occurred_at > previous if descending else observed.occurred_at < previous):
                            raise SupabaseEventRepositoryError("canonical event page out of order")
                    events.append(observed)
                    seen.add(observed.event_id)
            return events
        except SupabaseEventRepositoryError:
            raise
        except Exception as exc:
            raise SupabaseEventRepositoryError(f"Supabase canonical stream failed: {type(exc).__name__}") from None

    def stream(self, event_type: str | None = None, aggregate_id: str | None = None, limit: int | None = None) -> Iterator[Event]:
        # Do not expose a valid prefix as success if a later requested page is corrupt.
        yield from self._read_events(event_type, aggregate_id, limit)

    def replay(self, since: float | None = None, until: float | None = None, **filters: Any) -> list[Event]:
        events = list(self.stream(**filters))
        return [event for event in events if (since is None or event.occurred_at >= since) and (until is None or event.occurred_at <= until)]

    def tail(self, n: int = 100, event_type: str | None = None) -> list[Event]:
        return list(reversed(self._read_events(event_type, None, n, descending=True)))


__all__ = ["SupabaseEventRepository", "SupabaseEventRepositoryError"]
