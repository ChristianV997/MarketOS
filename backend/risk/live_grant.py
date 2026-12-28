"""An operator's grant for live ad spend, read from one file the app cannot write.

This is the interim approval record of ``docs/ai/LIVE_GRANT_DESIGN.md`` (option C). The owner writes the file
on their own host; the app only reads it. A missing, unreadable, writable, malformed or expired file means no
grant. The path is fixed on purpose: no environment variable or request field can point at another file.
"""
from __future__ import annotations

import json
import logging
import math
import os
import stat
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

_log = logging.getLogger(__name__)

GRANT_PATH = Path("/etc/marketos/live_grant.json")
PLATFORMS = frozenset({"tiktok", "meta"})
MAX_LIFETIME = timedelta(hours=24)
_FIELDS = frozenset({"version", "granted_by", "platforms", "max_daily_budget", "issued_at", "expires_at"})
_MAX_BYTES = 4096


@dataclass(frozen=True)
class LiveGrant:
    granted_by: str
    platforms: frozenset[str]
    max_daily_budget: float
    expires_at: datetime


def _app_could_have_written(path: Path) -> bool:
    if os.access(path, os.W_OK):
        return True
    if os.name != "posix":
        return False
    # Rename into a writable directory would replace the file; a writable mode bit lets others edit it.
    return os.access(path.parent, os.W_OK) or bool(path.stat().st_mode & (stat.S_IWGRP | stat.S_IWOTH))


def _when(value: object) -> datetime:
    parsed = datetime.fromisoformat(value) if isinstance(value, str) else None
    if parsed is None or parsed.tzinfo is None:
        raise ValueError("grant times must be ISO 8601 with a time zone")
    return parsed


def _parse(text: str, now: datetime) -> LiveGrant:
    data = json.loads(text)
    if not isinstance(data, dict) or set(data) != _FIELDS or data["version"] != 1:
        raise ValueError("unexpected grant fields")
    by, platforms, budget = data["granted_by"], data["platforms"], data["max_daily_budget"]
    if not isinstance(by, str) or not by.strip():
        raise ValueError("granted_by is required")
    if not isinstance(platforms, list) or not platforms or not all(isinstance(p, str) and p in PLATFORMS for p in platforms):
        raise ValueError("platforms must name tiktok or meta")
    if isinstance(budget, bool) or not isinstance(budget, (int, float)) or not math.isfinite(budget) or budget <= 0:
        raise ValueError("max_daily_budget must be a positive number")
    issued, expires = _when(data["issued_at"]), _when(data["expires_at"])
    if not issued <= now < expires or expires - issued > MAX_LIFETIME:
        raise ValueError("grant is not current or lasts more than 24 hours")
    return LiveGrant(by.strip(), frozenset(platforms), float(budget), expires)


def current_grant(now: datetime | None = None) -> LiveGrant | None:
    """The grant in force, read again on every call so that deleting the file revokes it at once."""
    try:
        if not GRANT_PATH.is_file():
            return None
        if _app_could_have_written(GRANT_PATH):
            _log.warning("live grant ignored: the app can write it")
            return None
        with GRANT_PATH.open("rb") as handle:
            raw = handle.read(_MAX_BYTES + 1)
        if len(raw) > _MAX_BYTES:
            raise ValueError("grant file too large")
        return _parse(raw.decode("utf-8"), now or datetime.now(timezone.utc))
    except Exception as exc:  # noqa: BLE001 - any doubt means no grant
        _log.warning("live grant ignored: %s", type(exc).__name__)
        return None
