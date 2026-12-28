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
    """Subclasses name their file and implement ``snapshot`` and ``restore``."""

    _FILE = ""

    def __init__(self) -> None:
        self._lock = RLock()
        self._seen: tuple | None = None  # the file version held in memory
        self._unsaved: list[Callable[[], Any]] = []  # changes whose write failed, made again on newer contents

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
            self._seen = version
            try:
                self._take(load_json(path))
            except Exception as exc:  # keep what is in memory
                _log.warning("registry_not_loaded file=%s error=%s", self._FILE, type(exc).__name__)

    def _take(self, data: Any) -> None:
        """Caller must hold the lock."""
        if not isinstance(data, dict):
            raise ValueError("state file does not hold an object")
        self.restore(data)
        for change in self._unsaved:
            change()

    def _change(self, change: Callable[[], T]) -> T:
        """Run ``change`` on the newest contents and save. It may run again later, so it must be repeatable.

        Never raises for a failed save: the change stays in memory and goes out with the next save.
        """
        results: list[T] = []
        repeated: list[Callable[[], Any]] = []

        def merge(data: dict[str, Any]) -> bool:
            with self._lock:
                if data:
                    self._take(data)
                repeated.extend(self._unsaved)
                results.append(change())
                rows = json.loads(json.dumps(self.snapshot(), default=str))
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
                if not results:
                    results.append(change())
                self._unsaved.append(change)
        else:
            with self._lock:
                self._unsaved = [waiting for waiting in self._unsaved if waiting not in repeated]
        return results[-1]
