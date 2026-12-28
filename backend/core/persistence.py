"""backend.core.persistence — shared JSON snapshot helpers.

One atomic, fail-silent JSON persistence idiom used by every in-process store
that needs to survive a restart (PatternStore, PlaybookMemory, CalibrationStore,
LineageTracker, EpisodicStore).

Design:
  * Writes go through a unique, fsynced temp file + ``os.replace``, so neither a
    crash mid-write nor a second writer of the same file can corrupt it.
  * All failures are swallowed and logged at debug level — persistence is
    best-effort and must never disturb the caller.
  * Paths default under ``state/`` (git-ignored); the directory is created on
    demand.
"""
from __future__ import annotations

import json
import logging
import os
import threading
import uuid
from collections.abc import Callable
from typing import Any

from filelock import FileLock

_log = logging.getLogger(__name__)

# Base directory for all snapshots (overridable for tests / deployment).
STATE_DIR = os.getenv("MARKETOS_STATE_DIR", "state")


def state_path(name: str) -> str:
    """Return the full path for a snapshot file *name* under STATE_DIR."""
    return os.path.join(STATE_DIR, name)


def write_text_atomic(path: str | os.PathLike[str], text: str) -> None:
    """Replace *path* with *text*. Raises on failure and leaves the old content as it was."""
    path = os.fspath(path)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    # Unique per call: writers sharing one temp name overwrite or steal each other's file.
    tmp = os.path.join(parent, f".{uuid.uuid4().hex}.tmp")
    try:
        with open(tmp, "x", encoding="utf-8") as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


_snapshot_locks: dict[str, threading.Lock] = {}
_snapshot_locks_guard = threading.Lock()


def save_snapshot(path: str | os.PathLike[str], build: Callable[[], Any]) -> bool:
    """Persist ``build()``, the current state of an in-memory registry. Never raises; a failure is logged.

    The state is read inside a per-file lock, so a slower writer can't put older state back over newer.
    ``build`` must not wait for a lock that its registry holds while saving.
    """
    path = os.path.abspath(os.fspath(path))
    with _snapshot_locks_guard:
        lock = _snapshot_locks.setdefault(path, threading.Lock())
    with lock:
        for _ in range(5):
            try:
                write_text_atomic(path, json.dumps(build(), indent=2, default=str))
                return True
            except RuntimeError as exc:  # another thread added an entry while build() was iterating
                failure: Exception = exc
            except Exception as exc:  # noqa: BLE001 — best-effort persistence
                failure = exc
                break
    _log.warning("snapshot_failed file=%s error=%s", os.path.basename(path), type(failure).__name__)
    return False


def update_json(path: str | os.PathLike[str], change: Callable[[dict[str, Any]], bool]) -> None:
    """Read the object in *path*, let ``change`` edit it in place, and write it back if that returns True.

    Holds a lock across the whole step, so two processes (API, orchestrator, an operator command) can't drop
    each other's changes. Raises if the lock is not free within 10 s, the write fails, or the file exists but
    can't be read: starting again from an empty object would delete everything in it.
    """
    path = os.path.abspath(os.fspath(path))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    # 0666 whatever the umask: an operator command run as root must not lock out the app's own user.
    # Who may use it is decided by the directory; the file is always empty.
    with FileLock(f"{path}.lock", timeout=10, mode=0o666):
        data: Any = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as handle:
                data = json.load(handle)
        if not isinstance(data, dict):
            raise ValueError("state file does not hold an object")
        if change(data):
            write_text_atomic(path, json.dumps(data, ensure_ascii=False))


def save_json_atomic(path: str, data: Any) -> bool:
    """Atomically write *data* as JSON to *path*.  Returns True on success.

    Never raises — a failed persist logs at debug level and returns False.
    """
    if not path:
        return False
    try:
        write_text_atomic(path, json.dumps(data, ensure_ascii=False))
        return True
    except Exception as exc:  # noqa: BLE001 — best-effort persistence
        _log.debug("persist_failed path=%s error=%s", path, exc)
        return False


def load_json(path: str, default: Any = None) -> Any:
    """Load JSON from *path*, returning *default* if missing or unreadable.

    Never raises.
    """
    if not path or not os.path.exists(path):
        return default
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:  # noqa: BLE001 — best-effort recovery
        _log.debug("load_failed path=%s error=%s", path, exc)
        return default
