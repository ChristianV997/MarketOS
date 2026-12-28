"""services.market_research_evidence.freshness — as-of freshness
classification for one observed_at timestamp.

Deterministic date arithmetic only; no clock reads beyond what the caller
passes in as `as_of`.
"""
from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from .schemas import DEFAULT_FRESHNESS_DAYS


def _parse_day(value: Any) -> date | None:
    try:
        return date.fromisoformat(str(value).strip()[:10])
    except (TypeError, ValueError):
        return None


def classify_freshness(observed_at: Any, as_of: Any, *, freshness_days: int = DEFAULT_FRESHNESS_DAYS) -> str:
    """Returns one of 'supplied', 'stale', 'future', 'unknown', 'missing'.

    'missing' means no observed_at was supplied at all. 'unknown' means the
    age could not be checked: observed_at is not a real calendar date, or
    there is no usable as_of to compare it against. Only a date that was
    compared and found inside the window is 'supplied'.
    """
    if observed_at in (None, ""):
        return "missing"
    observed_day = _parse_day(observed_at)
    if observed_day is None:
        return "unknown"
    as_of_day = _parse_day(as_of) if as_of not in (None, "") else None
    if as_of_day is None:
        return "unknown"
    if observed_day > as_of_day:
        return "future"
    if (as_of_day - observed_day) > timedelta(days=freshness_days):
        return "stale"
    return "supplied"


__all__ = ["classify_freshness"]
