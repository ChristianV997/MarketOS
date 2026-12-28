"""backend.runtime.replay_store — durable append-only event log.

Persists every published EventEnvelope to a DuckDB table so that:
  - WebSocket clients reconnecting after an orchestrator restart can still
    be hydrated with recent history (in-process ReplayBuffer is lost on restart).
  - Simulation backtesting queries can replay any window of past events.
  - Operational debugging can reconstruct exact runtime state at any timestamp.

The store is wired into broker.publish() as a side-effect; publishers never
call it directly.

Env vars
--------
RUNTIME_REPLAY_DB        — path for on-disk persistence (default: :memory:)
RUNTIME_REPLAY_MAX_ROWS  — cap on stored rows before pruning (default: 5000)
"""
from __future__ import annotations

import json
import logging
import os
import threading
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from backend.pubsub.broker import EventEnvelope

_log = logging.getLogger(__name__)

_CREATE_SQL = """
CREATE TABLE IF NOT EXISTS runtime_events (
    event_id       VARCHAR,
    type           VARCHAR NOT NULL,
    ts             DOUBLE  NOT NULL,
    source         VARCHAR,
    event_version  INTEGER DEFAULT 1,
    correlation_id VARCHAR,
    sequence_id    BIGINT,
    payload        TEXT,
    run_id         BIGINT
);
CREATE INDEX IF NOT EXISTS ix_runtime_events_ts        ON runtime_events (ts);
CREATE INDEX IF NOT EXISTS ix_runtime_events_type      ON runtime_events (type);
CREATE INDEX IF NOT EXISTS ix_runtime_events_sequence  ON runtime_events (sequence_id);
"""

# The broker numbers events from 1 again in every process, so sequence_id orders events only within one run.
# run_id (one per opened store) orders the runs; it is internal and never changes sequence_id or replay_hash.
# Rows written before run_id existed can hold several runs that only ts tells apart; they sort as the oldest run.
# rowid is insertion order: it settles equal timestamps, so a later version of an artifact stays the later one.
# Events written straight to the log have no sequence_id. They sit after the highest-numbered event
# inserted before them in the same run (position), so the newest read includes them.
_ORDERED_ROWS = (
    "(SELECT *, rowid AS row_no, COALESCE(sequence_id, MAX(sequence_id) OVER "
    "(PARTITION BY run_id ORDER BY rowid ROWS UNBOUNDED PRECEDING), 0) AS position "
    "FROM runtime_events) AS ordered_events"
)
_OLDEST_FIRST = (
    "COALESCE(run_id, 0) ASC, CASE WHEN run_id IS NULL THEN ts END ASC, "
    "position ASC, (sequence_id IS NULL) ASC, ts ASC, row_no ASC"
)
_NEWEST_FIRST = (
    "COALESCE(run_id, 0) DESC, CASE WHEN run_id IS NULL THEN ts END DESC, "
    "position DESC, (sequence_id IS NULL) DESC, ts DESC, row_no DESC"
)

_MAX_ROWS    = int(os.getenv("RUNTIME_REPLAY_MAX_ROWS", "5000"))
_PRUNE_EVERY = 500

# Pruning goes by age: by run, then by insertion order. Not by sequence_id, which concurrent
# publishers can deliver out of order and which unnumbered rows lack. Not by ts within a run either:
# a clock set back, or a ts taken from an outside payload, would delete the newest events. Rows from before run_id have only ts.
_PRUNE_OLDEST_FIRST = "COALESCE(run_id, 0) ASC, CASE WHEN run_id IS NULL THEN ts END ASC, rowid ASC"


class RuntimeReplayStore:
    """Append-only event log backed by DuckDB."""

    def __init__(self, db_path: str = ":memory:"):
        self._lock    = threading.Lock()
        self._db_path = db_path
        self._conn    = None
        self._count   = 0
        self._run_id  = 0

    def _ensure_init(self) -> None:
        if self._conn is not None:
            return
        self._init()

    def _init(self) -> None:
        try:
            import duckdb
            with self._lock:
                if self._conn is None:
                    conn = duckdb.connect(self._db_path)
                    try:
                        self._add_missing_columns(conn)
                        conn.execute(_CREATE_SQL)
                        self._run_id = conn.execute(
                            "SELECT COALESCE(MAX(run_id), 0) + 1 FROM runtime_events"
                        ).fetchone()[0]
                    except Exception:
                        conn.close()
                        raise
                    self._conn = conn
        except Exception as exc:
            _log.warning("runtime_replay_store_init_failed error=%s", exc)
            self._conn = None
            return
        # The every-N-appends prune counts this process only; runs shorter than N never reach it.
        self._prune()
        self._count = 0  # the every-N cadence still counts this process's appends

    @staticmethod
    def _add_missing_columns(conn) -> None:
        """Upgrade a table created by an earlier version. Its rows are kept as they are."""
        columns = {row[0] for row in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_name = 'runtime_events'"
        ).fetchall()}
        missing = {"sequence_id", "run_id"} - columns
        if not columns or not missing:
            return
        # Some DuckDB versions refuse to alter an indexed table; _CREATE_SQL puts the indexes back.
        for index in ("ts", "type", "sequence"):
            conn.execute(f"DROP INDEX IF EXISTS ix_runtime_events_{index}")
        for column in sorted(missing):
            conn.execute(f"ALTER TABLE runtime_events ADD COLUMN {column} BIGINT")

    def append(self, env: "EventEnvelope") -> None:
        """Persist one EventEnvelope. Called by broker.publish()."""
        self._ensure_init()
        if self._conn is None:
            # Another process holds the file, or it cannot be opened: this event is not kept.
            self._count_lost_event()
            return

        try:
            payload_json = json.dumps(env.payload, default=str)
            corr_id = getattr(env, "correlation_id", None)
            version = getattr(env, "event_version", 1)
            sequence_id = getattr(env, "sequence_id", None)

            with self._lock:
                self._conn.execute(
                    """
                    INSERT INTO runtime_events (
                        event_id,
                        type,
                        ts,
                        source,
                        event_version,
                        correlation_id,
                        sequence_id,
                        payload,
                        run_id
                    ) VALUES (?,?,?,?,?,?,?,?,?)
                    """,
                    [
                        env.event_id,
                        env.type,
                        env.ts,
                        env.source,
                        version,
                        corr_id,
                        sequence_id,
                        payload_json,
                        self._run_id,
                    ],
                )
                self._count += 1

            if self._count % _PRUNE_EVERY == 0:
                self._prune()

        except Exception as exc:
            _log.warning("runtime_replay_append_failed error=%s", exc)
            self._count_lost_event()

    @staticmethod
    def _count_lost_event() -> None:
        try:
            from backend.observability.metrics import event_log_write_failures_total
            event_log_write_failures_total.labels(backend="replay_store").inc()
        except Exception:
            pass

    def _prune(self) -> None:
        try:
            with self._lock:
                total = self._conn.execute(
                    "SELECT COUNT(*) FROM runtime_events"
                ).fetchone()[0]

                if total > _MAX_ROWS:
                    excess = total - _MAX_ROWS
                    # The artifact registry is rebuilt from its records after a restart,
                    # so the newest of them are kept. The cap leaves room for other events.
                    keep_artifacts = max(0, _MAX_ROWS - min(_PRUNE_EVERY, max(1, _MAX_ROWS // 10)))
                    self._conn.execute(
                        "DELETE FROM runtime_events WHERE rowid IN "
                        "(SELECT rowid FROM runtime_events WHERE rowid NOT IN "
                        f"(SELECT row_no FROM {_ORDERED_ROWS} WHERE type LIKE 'artifact.%.registered' "
                        f"ORDER BY {_NEWEST_FIRST} LIMIT ?) "
                        f"ORDER BY {_PRUNE_OLDEST_FIRST} LIMIT ?)",
                        [keep_artifacts, excess],
                    )
                    self._count = _MAX_ROWS

        except Exception as exc:
            _log.warning("runtime_replay_prune_failed error=%s", exc)

    def tail(self, n: int = 100, event_type: str | None = None) -> list[dict]:
        """Alias for recent() — backend.events.log.tail()'s expected method
        name. Both return the n most-recent events, oldest-first."""
        return self.recent(n, event_type=event_type)

    def recent(self, n: int = 50, event_type: str | None = None) -> list[dict]:
        """Return the n most-recent events in deterministic order."""
        self._ensure_init()
        if self._conn is None:
            return []

        try:
            if event_type:
                sql = (
                    "SELECT event_id,type,ts,source,event_version,correlation_id,sequence_id,payload "
                    f"FROM {_ORDERED_ROWS} WHERE type=? "
                    f"ORDER BY {_NEWEST_FIRST} LIMIT ?"
                )
                params = [event_type, n]
            else:
                sql = (
                    "SELECT event_id,type,ts,source,event_version,correlation_id,sequence_id,payload "
                    f"FROM {_ORDERED_ROWS} "
                    f"ORDER BY {_NEWEST_FIRST} LIMIT ?"
                )
                params = [n]

            with self._lock:
                rows = self._conn.execute(sql, params).fetchall()

            return [self._row_to_dict(r) for r in reversed(rows)]

        except Exception as exc:
            _log.warning("runtime_replay_recent_failed error=%s", exc)
            return []

    def since(
        self,
        ts: float,
        event_type: str | None = None,
        limit: int = 200,
    ) -> list[dict]:
        """Return events at or after ``ts`` in deterministic order."""
        self._ensure_init()
        if self._conn is None:
            return []

        try:
            if event_type:
                sql = (
                    "SELECT event_id,type,ts,source,event_version,correlation_id,sequence_id,payload "
                    f"FROM {_ORDERED_ROWS} WHERE ts>=? AND type=? "
                    f"ORDER BY {_OLDEST_FIRST} LIMIT ?"
                )
                params = [ts, event_type, limit]
            else:
                sql = (
                    "SELECT event_id,type,ts,source,event_version,correlation_id,sequence_id,payload "
                    f"FROM {_ORDERED_ROWS} WHERE ts>=? "
                    f"ORDER BY {_OLDEST_FIRST} LIMIT ?"
                )
                params = [ts, limit]

            with self._lock:
                rows = self._conn.execute(sql, params).fetchall()

            return [self._row_to_dict(r) for r in rows]

        except Exception as exc:
            _log.warning("runtime_replay_since_failed error=%s", exc)
            return []

    def count(self, event_type: str | None = None) -> int:
        self._ensure_init()
        if self._conn is None:
            return 0

        try:
            if event_type:
                sql, params = (
                    "SELECT COUNT(*) FROM runtime_events WHERE type=?",
                    [event_type],
                )
            else:
                sql, params = "SELECT COUNT(*) FROM runtime_events", []

            with self._lock:
                return self._conn.execute(sql, params).fetchone()[0]

        except Exception:
            return 0

    def prune_before(self, ts: float) -> int:
        self._ensure_init()
        if self._conn is None:
            return 0

        try:
            with self._lock:
                n = self._conn.execute(
                    "SELECT COUNT(*) FROM runtime_events WHERE ts<?",
                    [ts],
                ).fetchone()[0]

                self._conn.execute(
                    "DELETE FROM runtime_events WHERE ts<?",
                    [ts],
                )

                self._count = max(0, self._count - n)

            return n

        except Exception as exc:
            _log.warning("runtime_replay_prune_before_failed error=%s", exc)
            return 0

    @staticmethod
    def _row_to_dict(row: tuple) -> dict:
        event_id, type_, ts, source, version, corr_id, sequence_id, payload_json = row

        try:
            payload = json.loads(payload_json) if payload_json else {}
        except Exception:
            payload = {}

        return {
            "event_id": event_id,
            "type": type_,
            "ts": ts,
            "source": source,
            "event_version": version,
            "correlation_id": corr_id,
            "sequence_id": sequence_id,
            "payload": payload,
        }


_db_path = os.getenv("RUNTIME_REPLAY_DB", ":memory:")
runtime_replay_store = RuntimeReplayStore(db_path=_db_path)


def get_replay_store() -> RuntimeReplayStore:
    """Accessor for the module-level singleton — this was imported by
    backend.events.log and 6 other callers but never defined, meaning
    every one of those call sites silently caught an ImportError and
    degraded to a no-op (backend.events.log.append()/tail()/scan_window()
    all returned empty/no-op results regardless of what was ever
    appended). Restoring this accessor makes those existing call sites
    actually reach the already-instantiated ``runtime_replay_store``."""
    return runtime_replay_store
