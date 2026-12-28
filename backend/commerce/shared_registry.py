"""backend.commerce.shared_registry — an in-memory registry whose file several processes write.

The API creates product pages while a separate orchestrator process places their orders. Reads pick up a
file that changed on disk; changes are made on the newest file contents, under ``update_json``'s lock.
"""
from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable
from threading import RLock
from typing import Any, TypeVar

from backend.core.persistence import load_json, state_path, update_json

_log = logging.getLogger(__name__)

T = TypeVar("T")


class SharedRegistry:
    """Subclasses name their file and row ids, and implement ``snapshot`` and ``restore``."""

    _FILE = ""
    _ROW_IDS: dict[str, str] = {}  # snapshot section holding a list of rows -> the field naming each row

    def __init__(self) -> None:
        self._lock = RLock()
        self._seen: tuple | None = None  # the file version held in memory
        # Rows whose write failed: (section, id) -> (the row as it was, the row to write).
        self._unsaved: dict[tuple, tuple] = {}

    def snapshot(self) -> dict:
        raise NotImplementedError

    def restore(self, data: dict) -> None:
        raise NotImplementedError

    def _refresh(self) -> None:
        """Load the file if it changed since it was last read. Never raises."""
        path = state_path(self._FILE)
        try:
            stat = os.stat(path)
        except OSError:
            return
        version = (path, stat.st_ino, stat.st_mtime_ns, stat.st_size)
        with self._lock:
            if version == self._seen:
                return
            try:
                self._take(load_json(path))
            except Exception as exc:  # keep what is in memory, and read again next time
                _log.warning("registry_not_loaded file=%s error=%s", self._FILE, type(exc).__name__)
                return
            self._seen = version

    def _take(self, data: Any) -> None:
        """Caller must hold the lock."""
        if not isinstance(data, dict):
            raise ValueError("state file does not hold an object")
        if self._unsaved:
            data = self._with_unsaved(data)
        self.restore(data)

    def _rows(self, data: dict) -> dict[tuple, Any]:
        rows: dict[tuple, Any] = {}
        for section, value in data.items():
            if section in self._ROW_IDS:
                rows.update({(section, row.get(self._ROW_IDS[section])): row for row in value})
            else:
                rows.update({(section, key): item for key, item in value.items()})
        return rows

    def _with_unsaved(self, data: dict) -> dict:
        """``data`` with our unsaved rows put back, except rows someone else has changed since:
        theirs are newer, and writing ours over them could undo a stockout pause."""
        rows = self._rows(data)
        for key, (before, after) in list(self._unsaved.items()):
            if rows.get(key) in (before, after):
                rows[key] = after
            else:
                _log.warning("registry_change_dropped file=%s row=%s changed_elsewhere", self._FILE, key[1])
                del self._unsaved[key]
        merged = {section: [] if section in self._ROW_IDS else {} for section in (*data, *(k[0] for k in rows))}
        for (section, key), row in rows.items():
            if section in self._ROW_IDS:
                merged[section].append(row)
            else:
                merged[section][key] = row
        return merged

    def _plain(self) -> dict:
        return json.loads(json.dumps(self.snapshot(), default=str))

    def _change(self, change: Callable[[], T]) -> T:
        """Run ``change`` on the newest contents and save.

        Never raises for a failed save: the change stays in memory and goes out with the next save.
        """
        results: list[T] = []

        def merge(data: dict[str, Any]) -> bool:
            with self._lock:
                if data:
                    self._take(data)
                results.append(change())
                rows = self._plain()
            if rows == data:
                return False
            data.clear()
            data.update(rows)
            return True

        try:
            update_json(state_path(self._FILE), merge)
        except Exception as exc:
            _log.warning("registry_not_saved file=%s error=%s", self._FILE, type(exc).__name__)
            with self._lock:
                if results:  # made already; only the write failed
                    self._keep_unsaved(self._rows(load_json(state_path(self._FILE), default={}) or {}))
                else:
                    before = self._rows(self._plain())
                    results.append(change())
                    self._keep_unsaved(before)
        else:
            with self._lock:
                self._unsaved.clear()
        return results[-1]

    def _keep_unsaved(self, before: dict[tuple, Any]) -> None:
        """Caller must hold the lock. Remember the rows that differ from ``before``."""
        for key, row in self._rows(self._plain()).items():
            if before.get(key) != row:
                earlier = self._unsaved.get(key)
                self._unsaved[key] = (earlier[0] if earlier else before.get(key), row)
