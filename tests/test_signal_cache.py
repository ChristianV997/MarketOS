"""Tests for backend.discovery.signal_cache — TTL, bypass, stale fallback."""
import time

import backend.discovery.signal_cache as sc


def _fake_signals(*, force_refresh=False):
    return [{"product": "Cached Widget", "score": 0.9, "source": "t", "platform": "meta"}]


def test_ttl_zero_always_fetches_fresh(monkeypatch, tmp_path):
    """TTL 0 (the test-suite default) bypasses the cache entirely."""
    monkeypatch.setattr(sc, "_CACHE_PATH", str(tmp_path / "cache.json"))
    calls = {"n": 0}

    def _get(*, force_refresh=False):
        calls["n"] += 1
        return _fake_signals()

    from core.signals import signal_engine
    monkeypatch.setattr(signal_engine, "get", _get)

    sc.get_signals_cached(max_age_hours=0)
    sc.get_signals_cached(max_age_hours=0)
    assert calls["n"] == 2  # no caching happened


def test_cache_hit_within_ttl(monkeypatch, tmp_path):
    monkeypatch.setattr(sc, "_CACHE_PATH", str(tmp_path / "cache.json"))
    calls = {"n": 0}

    def _get(*, force_refresh=False):
        calls["n"] += 1
        return _fake_signals()

    from core.signals import signal_engine
    monkeypatch.setattr(signal_engine, "get", _get)

    first = sc.get_signals_cached(max_age_hours=6)
    second = sc.get_signals_cached(max_age_hours=6)
    assert calls["n"] == 1          # second call served from cache
    assert first == second == _fake_signals()


def test_force_refresh_bypasses_cache(monkeypatch, tmp_path):
    monkeypatch.setattr(sc, "_CACHE_PATH", str(tmp_path / "cache.json"))
    calls = []

    def _get(*, force_refresh=False):
        calls.append(force_refresh)
        return _fake_signals()

    from core.signals import signal_engine
    monkeypatch.setattr(signal_engine, "get", _get)

    sc.get_signals_cached(max_age_hours=6)
    sc.get_signals_cached(max_age_hours=6, force_refresh=True)
    assert calls == [True, True]


def test_stale_snapshot_is_not_served_on_fetch_failure(monkeypatch, tmp_path):
    """Expired snapshots stay diagnostic-only after a failed refresh."""
    monkeypatch.setattr(sc, "_CACHE_PATH", str(tmp_path / "cache.json"))

    from core.signals import signal_engine
    monkeypatch.setattr(signal_engine, "get", _fake_signals)
    sc.get_signals_cached(max_age_hours=6)              # warm the cache

    def _boom(*, force_refresh=False):
        raise RuntimeError("sources down")
    monkeypatch.setattr(signal_engine, "get", _boom)

    # Force the cached snapshot's timestamp into the past instead of
    # sleeping, so it's expired relative to the tiny TTL below.
    from backend.core.persistence import load_json, save_json_atomic
    cached = load_json(sc._CACHE_PATH)
    cached["ts"] = time.time() - 3600
    save_json_atomic(sc._CACHE_PATH, cached)

    # Expired data cannot masquerade as a fresh discovery observation
    got = sc.get_signals_cached(max_age_hours=1e-9)
    assert got == []
    assert sc.cache_status()["status"] == "refresh_failed"


def test_ttl_zero_failure_returns_empty(monkeypatch, tmp_path):
    """With caching disabled, failure mirrors a raw fetch: empty list."""
    monkeypatch.setattr(sc, "_CACHE_PATH", str(tmp_path / "cache.json"))

    from core.signals import signal_engine
    monkeypatch.setattr(signal_engine, "get", _fake_signals)
    sc.get_signals_cached(max_age_hours=6)              # cache exists on disk

    def _boom(*, force_refresh=False):
        raise RuntimeError("sources down")
    monkeypatch.setattr(signal_engine, "get", _boom)

    assert sc.get_signals_cached(max_age_hours=0) == []


def test_cache_status_lifecycle(monkeypatch, tmp_path):
    monkeypatch.setattr(sc, "_CACHE_PATH", str(tmp_path / "cache.json"))
    assert sc.cache_status()["status"] == "empty"

    from core.signals import signal_engine
    monkeypatch.setattr(signal_engine, "get", _fake_signals)
    sc.get_signals_cached(max_age_hours=6)

    status = sc.cache_status()
    assert status["signals_cached"] == 1
    assert status["age_hours"] < 1

    sc.clear_cache()
    assert sc.cache_status()["status"] == "empty"


def test_discovery_uses_cache_module(monkeypatch):
    """discover_products flows through get_signals_cached."""
    import backend.discovery as disc
    monkeypatch.setattr(
        "backend.discovery.signal_cache.get_signals_cached",
        lambda **kw: [{"product": "Via Cache", "score": 0.9,
                       "source": "t", "platform": "meta"}],
    )
    monkeypatch.setattr(disc, "competition_summary", lambda _: {
        "market_saturation": 0.5, "competitor_count": 2, "difficulty": "medium",
        "simulated": True,
    })
    opps = disc.discover_products(limit=5)
    assert [o["product"] for o in opps] == ["Via Cache"]


def test_legacy_cache_and_fixture_rows_cannot_reach_discovery(monkeypatch, tmp_path):
    from core.signals import signal_engine
    from backend.core.persistence import save_json_atomic
    import backend.discovery as disc

    monkeypatch.setattr(sc, "_CACHE_PATH", str(tmp_path / "cache.json"))
    save_json_atomic(sc._CACHE_PATH, {"ts": time.time(), "signals": [
        {"product": "old", "score": 0.99, "source": "tiktok_creative_center"},
    ]})
    assert sc.cache_status()["status"] == "legacy_unverified"
    calls = []
    def refresh(*, force_refresh=False):
        calls.append(force_refresh)
        return [{"product": "synthetic", "source": "alibaba_mock", "score": 0.99}]
    monkeypatch.setattr(signal_engine, "get", refresh)
    monkeypatch.setattr(disc, "competition_summary", lambda _: (_ for _ in ()).throw(
        AssertionError("no competition fetch for synthetic signals")
    ))
    monkeypatch.setenv("SIGNAL_CACHE_TTL_H", "6")
    assert disc.discover_products() == []
    assert calls == [True]
    assert sc.cache_status()["status"] == "unavailable"
    assert disc.discover_products() == []
    assert calls == [True]


def test_future_cache_timestamp_cannot_be_treated_as_fresh(monkeypatch, tmp_path):
    from core.signals import signal_engine
    from backend.core.persistence import save_json_atomic

    monkeypatch.setattr(sc, "_CACHE_PATH", str(tmp_path / "cache.json"))
    save_json_atomic(sc._CACHE_PATH, {
        "version": sc._CACHE_VERSION, "ts": time.time() + 3600, "signals": _fake_signals()
    })
    assert sc.cache_status()["status"] == "invalid"
    monkeypatch.setattr(signal_engine, "get", lambda **kw: [])
    assert sc.get_signals_cached(max_age_hours=6) == []
