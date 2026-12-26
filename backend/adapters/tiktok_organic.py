"""Registered TikTok organic signal adapter: unavailable by default.

No approved market-wide commercial attention transport is implemented here.
Credentials, legacy caches, Google Trends RSS proxies and mock rows are not
authority or TikTok evidence. Explicit offline demos belong to the existing
TikTok research evidence contract, not the registered production signal feed.
"""
from __future__ import annotations

from typing import Any


def fetch() -> list[dict]:
    """Fail closed before reading credentials, cache, or any transport."""
    from backend.adapters.research.trend_source_v1 import AdapterFetchError

    raise AdapterFetchError(
        "unavailable",
        "tiktok_organic_live_access_blocked",
        context={"code": "tiktok_organic_live_access_blocked"},
    )


def register(signal_engine: Any) -> None:
    """Keep discovery registration observable, not an activation grant."""
    signal_engine.register_source("tiktok_organic", fetch)
    from backend.discovery.registry import discovery_registry

    discovery_registry.register(
        "tiktok_organic", credential_env_vars=[], requires_auth=False
    )
