"""backend.discovery.signal_cache — caching layer for expensive signal queries.

Signals (Google Trends, Meta Ad Library, Amazon bestsellers, Reddit) are the
most expensive part of discovery.  Caching them for a few hours cuts ~90% of
discovery API calls: trends simply don't move minute-to-minute.

TTL is set via SIGNAL_CACHE_TTL_H (hours, default 6).  A TTL of 0 disables
caching entirely — every call fetches fresh — which is what the test suite
uses so monkeypatched signal sources are always exercised.

Expired, unversioned, or invalid snapshots are diagnostic only and never
served to product discovery on failure.

Usage:
    from backend.discovery.signal_cache import get_signals_cached
    signals = get_signals_cached()          # cached ≤6h, else fresh
    signals = get_signals_cached(force_refresh=True)
"""
from __future__ import annotations

import logging
import math
import os
import time
from typing import Any

from backend.core.persistence import load_json, save_json_atomic, state_path

_log = logging.getLogger(__name__)

_CACHE_PATH = state_path("signal_cache.json")
_CACHE_VERSION = 2


def _ttl_hours() -> float:
    """Cache TTL in hours; 0 (or negative) disables caching."""
    try:
        return float(os.getenv("SIGNAL_CACHE_TTL_H", "6"))
    except ValueError:
        return 6.0


def _cache_age_hours(cached: dict) -> float | None:
    try:
        age = (time.time() - float(cached.get("ts"))) / 3600
    except (TypeError, ValueError, OverflowError):
        return None
    return age if math.isfinite(age) and age >= 0 else None


def _operational_rows(rows: list) -> list[dict]:
    from core.signals import eligible_operational_signal
    return [dict(row) for row in rows if eligible_operational_signal(row)]


def get_signals_cached(
    max_age_hours: float | None = None,
    force_refresh: bool = False,
) -> list[dict[str, Any]]:
    """Return recent eligible signals only, or an empty unavailable feed.

    The timestamp describes cache ingestion, not provider observation time.
    Legacy snapshots lack the filtering contract and cannot be promoted
    without refreshing. Failure never returns stale or synthetic evidence.
    """
    ttl = _ttl_hours() if max_age_hours is None else max_age_hours
    caching_on = math.isfinite(ttl) and ttl > 0
    cached = load_json(_CACHE_PATH, default=None) if caching_on else None
    if not force_refresh and caching_on and isinstance(cached, dict):
        age_h = _cache_age_hours(cached)
        if (cached.get("version") == _CACHE_VERSION and not cached.get("refresh_failed") and age_h is not None
                and age_h < ttl and isinstance(cached.get("signals"), list)):
            return _operational_rows(cached["signals"])

    try:
        from core.signals import signal_engine
        # A disk refresh must not relabel old process-cache rows as new.
        signals = _operational_rows(signal_engine.get(force_refresh=True))
        if caching_on:
            save_json_atomic(_CACHE_PATH, {
                "version": _CACHE_VERSION, "signals": signals, "ts": time.time()
            })
        return signals
    except Exception as exc:
        if caching_on and isinstance(cached, dict):
            try:
                save_json_atomic(_CACHE_PATH, {**cached, "refresh_failed": True})
            except Exception:
                _log.warning("signal_cache_failure_status_unavailable")
        _log.warning("signal_fetch_unavailable error=%s", type(exc).__name__)
        return []


def cache_status() -> dict[str, Any]:
    """Report stale/legacy snapshots without promoting them to discovery."""
    cached = load_json(_CACHE_PATH, default=None)
    ttl = _ttl_hours()
    if not isinstance(cached, dict):
        return {"status": "empty", "signals_cached": 0, "age_hours": None,
                "ttl_hours": ttl}
    age_h = _cache_age_hours(cached)
    rows = cached.get("signals")
    eligible = (cached.get("version") == _CACHE_VERSION and age_h is not None
                and isinstance(rows, list))
    valid = eligible and math.isfinite(ttl) and ttl > 0 and age_h < ttl
    return {
        "status": ("legacy_unverified" if cached.get("version") != _CACHE_VERSION
                   else "invalid" if not eligible else "refresh_failed" if cached.get("refresh_failed")
                   else "unavailable" if valid and not _operational_rows(rows)
                   else "valid" if valid else "stale"),
        "signals_cached": len(rows) if isinstance(rows, list) else 0,
        "age_hours": round(age_h, 2) if age_h is not None else None,
        "ttl_hours": ttl,
    }


def clear_cache() -> None:
    """Drop the cached snapshot (manual refresh / tests)."""
    try:
        os.unlink(_CACHE_PATH)
        _log.info("signal_cache_cleared")
    except FileNotFoundError:
        pass
    except Exception as exc:
        _log.debug("signal_cache_clear_failed error=%s", exc)


__all__ = ["get_signals_cached", "cache_status", "clear_cache"]
