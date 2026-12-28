"""Bounded deduplication for retried sidecar webhook events."""
from __future__ import annotations

import sqlite3
import threading
import time


class WebhookEventLedger:
    """Accepted event ids. With a file *db_path*, shared by every process that opens it."""

    def __init__(self, *, max_entries: int = 10_000, ttl_s: float = 86_400.0, db_path: str = ":memory:"):
        self.max_entries = max(1, max_entries)
        self.ttl_s = max(0.0, ttl_s)
        self._lock = threading.Lock()
        # isolation_level=None: transactions start only where accept() asks for one.
        self._db = sqlite3.connect(db_path, check_same_thread=False, isolation_level=None)
        self._db.execute("CREATE TABLE IF NOT EXISTS webhook_events (event_key TEXT PRIMARY KEY, seen_at REAL NOT NULL)")

    def accept(self, source: str, event_id: str) -> bool:
        """Return True once for an event; repeated events are rejected until they expire."""
        key = f"{source}:{event_id}".strip()
        if not event_id:
            return False
        # Persist wall-clock timestamps. ``monotonic()`` is only meaningful
        # inside one process and would make durable deduplication incorrect
        # after a restart.
        now = time.time()
        with self._lock:
            # Takes the write lock before looking, so two processes can't both find it missing.
            self._db.execute("BEGIN IMMEDIATE")
            try:
                self._db.execute("DELETE FROM webhook_events WHERE seen_at <= ?", (now - self.ttl_s,))
                accepted = self._db.execute(
                    "INSERT OR IGNORE INTO webhook_events(event_key, seen_at) VALUES (?, ?)", (key, now)
                ).rowcount == 1
                if accepted:
                    self._db.execute(
                        "DELETE FROM webhook_events WHERE event_key NOT IN "
                        "(SELECT event_key FROM webhook_events ORDER BY seen_at DESC LIMIT ?)", (self.max_entries,))
                self._db.execute("COMMIT")
            except BaseException:
                self._db.execute("ROLLBACK")
                raise
            return accepted

    def release(self, source: str, event_id: str) -> None:
        """Allow a failed delivery to be retried by the upstream sender."""
        key = f"{source}:{event_id}".strip()
        if not event_id:
            return
        with self._lock:
            self._db.execute("DELETE FROM webhook_events WHERE event_key = ?", (key,))

    def clear(self) -> None:
        with self._lock:
            self._db.execute("DELETE FROM webhook_events")
