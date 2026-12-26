"""Tests for signal adapters (amazon_bestsellers, tiktok_organic)."""
import sys
from types import ModuleType

from unittest.mock import patch

import pytest


def _install_firecrawl_stub(monkeypatch, client):
    """Exercise the optional client path without requiring its package in CI."""
    firecrawl = ModuleType("firecrawl")
    firecrawl.Firecrawl = client
    firecrawl_v2 = ModuleType("firecrawl.v2")
    firecrawl_types = ModuleType("firecrawl.v2.types")

    class JsonFormat:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

    firecrawl_types.JsonFormat = JsonFormat
    monkeypatch.setitem(sys.modules, "firecrawl", firecrawl)
    monkeypatch.setitem(sys.modules, "firecrawl.v2", firecrawl_v2)
    monkeypatch.setitem(sys.modules, "firecrawl.v2.types", firecrawl_types)


def test_amazon_fetch_unavailable_without_network_or_fixture_fallback(monkeypatch):
    import backend.adapters.amazon_bestsellers as mod

    # No documented live category-bestseller surface is enabled. A production
    # fetch must not manufacture demand evidence or attempt a scrape.
    monkeypatch.setattr(mod, "_CACHE", [])
    monkeypatch.setattr(mod, "_CACHE_TS", 0.0)
    with patch("requests.get", side_effect=AssertionError("network forbidden")) as request:
        results = mod.fetch()
        request.assert_not_called()

    assert results == []
    status = mod.last_fetch_status()
    assert status["status"] == "unavailable"
    assert status["network_calls"] is False
    assert status["live_validated"] is False
    assert status["records_returned"] == 0


def test_amazon_fetch_cached():
    from backend.adapters.amazon_bestsellers import fetch
    import backend.adapters.amazon_bestsellers as mod
    import time
    sentinel = [{"product": "cached_item", "score": 0.9, "source": "test"}]
    mod._CACHE = sentinel
    mod._CACHE_TS = time.time()
    results = fetch()
    assert results is sentinel


def test_amazon_register():
    from backend.adapters.amazon_bestsellers import register
    from core.signals import SignalEngine
    engine = SignalEngine()
    register(engine)
    assert any(s["name"] == "amazon_bestsellers" for s in engine._sources)


def test_tiktok_fetch_is_unavailable_without_credentials_network_or_cache(monkeypatch):
    import importlib
    import os
    import socket
    import unittest.mock
    import requests

    # Inject synthetic values before installing the tripwire. Neither import
    # nor fetch is allowed to resolve these, or try any provider/proxy.
    keys = {"TIKTOK_ACCESS_TOKEN", "TIKTOK_ADVERTISER_ID", "TIKTOK_RESEARCH_ACCESS_TOKEN"}
    for key in keys:
        monkeypatch.setenv(key, "synthetic-test-only")
    reads = []
    original = type(os.environ).__getitem__

    def guarded_read(env, key):
        if key in keys:
            reads.append(key)
            raise AssertionError("credential read forbidden")
        return original(env, key)

    monkeypatch.setattr(type(os.environ), "__getitem__", guarded_read)
    with (
        patch.object(requests.sessions.Session, "request", side_effect=AssertionError("HTTP forbidden")) as http,
        patch.object(socket, "getaddrinfo", side_effect=AssertionError("DNS forbidden")) as dns,
        patch.object(socket.socket, "connect", side_effect=AssertionError("socket forbidden")) as connect,
    ):
        fake_proxy = ModuleType("trendspyg")
        fake_proxy.download_google_trends_rss = unittest.mock.Mock(side_effect=AssertionError("proxy forbidden"))
        monkeypatch.setitem(sys.modules, "trendspyg", fake_proxy)
        mod = importlib.reload(importlib.import_module("backend.adapters.tiktok_organic"))
        from backend.adapters.research.trend_source_v1 import AdapterFetchError

        monkeypatch.setattr(mod, "_CACHE", [{"product": "old cached row"}], raising=False)
        monkeypatch.setattr(mod, "_CACHE_TS", float("inf"), raising=False)
        from pytest import raises
        with raises(AdapterFetchError, match="tiktok_organic_live_access_blocked") as exc:
            mod.fetch()
        assert exc.value.error_type == "unavailable"
        assert exc.value.retryable is False
        assert exc.value.context == {"code": "tiktok_organic_live_access_blocked"}
        http.assert_not_called()
        dns.assert_not_called()
        connect.assert_not_called()
        fake_proxy.download_google_trends_rss.assert_not_called()
    assert reads == []


def test_tiktok_register_reports_unavailable_and_preserves_other_signals(monkeypatch):
    from backend.adapters.tiktok_organic import register
    from core.signals import SignalEngine
    from backend.discovery.registry import discovery_registry
    # Isolate singleton state for this registration test.
    monkeypatch.setattr(discovery_registry, "_sources", {})
    engine = SignalEngine()
    register(engine)
    assert any(s["name"] == "tiktok_organic" for s in engine._sources)
    sample = {"product": "controlled sample", "source": "manual_import", "score": 0.4}
    engine.register_source("controlled", lambda: [sample])
    with patch("requests.sessions.Session.request", side_effect=AssertionError("network forbidden")) as http:
        assert engine.get() == [sample]
        http.assert_not_called()
    health = next(row for row in discovery_registry.status_report() if row["name"] == "tiktok_organic")
    assert health["status"] == "error"
    assert health["last_fetch_count"] == 0
    assert health["last_error"] == "tiktok_organic_live_access_blocked"
    assert health["credential_env_vars"] == []


def test_signal_engine_with_adapters():
    from core.signals import SignalEngine
    import backend.adapters.amazon_bestsellers as amz_mod

    # Reset caches so fetch functions are called fresh
    amz_mod._CACHE = []
    amz_mod._CACHE_TS = 0.0

    amz_data = [{"product": "test_amz", "score": 0.8, "source": "amazon_bestsellers"}]
    ttk_data = [{"product": "test_ttk", "score": 0.9, "source": "tiktok_organic"}]

    engine = SignalEngine()
    engine.register_source("amazon_bestsellers", lambda: amz_data)
    engine.register_source("tiktok_organic",    lambda: ttk_data)

    signals = engine.get()
    assert len(signals) == 2
    sources = {s["source"] for s in signals}
    assert "amazon_bestsellers" in sources
    assert "tiktok_organic" in sources


def test_google_trends_fetch_maps_topic_to_product():
    """Regression test: the old inline closure in core/signals.py called
    .keyword/.confidence/.velocity as attributes on a dict returned by
    to_canonical() (which has no .keyword — the real key is "topic"),
    raising AttributeError on every call and silently contributing zero
    signals. fetch_google_trends_signals() must map fields via dict access."""
    import backend.adapters.research.trend_source_v1 as mod

    mod._CACHE = []
    mod._CACHE_TS = 0.0

    fixture_raw = [
        {
            "title": {"query": "best buy laptop deals"},
            "formattedTraffic": "200K+",
            "articles": [{"title": "a"}, {"title": "b"}],
        }
    ]

    with patch.object(mod.GoogleTrendsAdapterV1, "fetch", return_value=fixture_raw):
        results = mod.fetch_google_trends_signals()

    assert isinstance(results, list)
    assert len(results) == 1
    assert results[0]["product"] == "best buy laptop deals"
    assert results[0]["source"] == "google_trends"
    assert results[0]["platform"] == "google"
    assert 0.0 <= results[0]["velocity"] <= 1.0
    assert "score" in results[0]


def test_google_trends_fetch_returns_empty_on_network_failure():
    import backend.adapters.research.trend_source_v1 as mod

    mod._CACHE = []
    mod._CACHE_TS = 0.0

    with patch.object(mod.GoogleTrendsAdapterV1, "fetch", side_effect=Exception("no network")):
        results = mod.fetch_google_trends_signals()

    assert results == []


def test_google_trends_register():
    from backend.adapters.research.trend_source_v1 import register
    from core.signals import SignalEngine

    engine = SignalEngine()
    register(engine)
    assert any(s["name"] == "google_trends" for s in engine._sources)


def test_mercadolibre_fetch_shape(monkeypatch):
    import backend.adapters.mercadolibre_trends as mod

    r = mod._item_to_signal({
        "id": "MLA123", "title": "Auriculares Bluetooth Inalambricos",
        "price": 4500.0, "currency_id": "ARS", "sold_quantity": 320,
        "available_quantity": 500,
        "permalink": "https://articulo.mercadolibre.com.ar/MLA-123",
        "category_id": "MLA1000",
    }, "MLA")
    assert r["product"] == "Auriculares Bluetooth Inalambricos"
    assert r["source"] == "mercadolibre"
    assert r["platform"] == "mercadolibre"
    assert r["market"] == "MLA"
    assert r["price"] == 4500.0 and r["currency"] == "ARS"
    assert r["score"] is None and r["velocity"] is None
    assert r["evidence_mode"] == "fixture"


def test_mercadolibre_fetch_is_blocked_before_network_or_legacy_cache(monkeypatch):
    import backend.adapters.mercadolibre_trends as mod
    from backend.adapters.research.trend_source_v1 import AdapterFetchError

    monkeypatch.setattr(mod, "_CACHE", [{"product": "old", "velocity": 1}], raising=False)

    with patch("requests.get", side_effect=AssertionError("network forbidden")) as request:
        with pytest.raises(AdapterFetchError, match="mercadolibre_live_access_blocked") as exc:
            mod.fetch()
        assert exc.value.error_type == "unavailable" and exc.value.retryable is False
        assert exc.value.context == {"code": "mercadolibre_live_access_blocked"}
        request.assert_not_called()


def test_mercadolibre_register():
    from backend.adapters.mercadolibre_trends import register
    from core.signals import SignalEngine

    engine = SignalEngine()
    register(engine)
    assert any(s["name"] == "mercadolibre" for s in engine._sources)


def test_alibaba_fetch_returns_mock_tagged_data(monkeypatch):
    import backend.adapters.alibaba_trends as mod
    mod._CACHE = []
    mod._CACHE_TS = 0.0
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)

    results = mod.fetch()
    assert isinstance(results, list)
    assert len(results) > 0
    assert all(r["source"] == "alibaba_mock" for r in results)
    assert all(r["confidence_tier"] == "mock_only" for r in results)
    assert all("product" in r and "score" in r for r in results)


def test_alibaba_register():
    from backend.adapters.alibaba_trends import register
    from core.signals import SignalEngine

    engine = SignalEngine()
    register(engine)
    assert any(s["name"] == "alibaba" for s in engine._sources)


def test_alibaba_fetch_uses_firecrawl_when_configured(monkeypatch):
    import backend.adapters.alibaba_trends as mod
    mod._CACHE = []
    mod._CACHE_TS = 0.0
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-test-key")
    # _QUERIES is resolved from the env var once at import time, not
    # re-read per call — monkeypatch the module attribute directly so this
    # test only exercises one query (deterministic result count).
    monkeypatch.setattr(mod, "_QUERIES", ["wireless earbuds"])

    class FakeDoc:
        json = {"products": [
            {"name": "Bulk Earbuds Wholesale", "price_usd": 3.5, "min_order_quantity": 500},
            {"name": "", "price_usd": 1.0, "min_order_quantity": 100},  # blank name skipped
        ]}

    class FakeFirecrawl:
        def __init__(self, api_key=None):
            self.api_key = api_key

        def scrape(self, url, formats=None):
            return FakeDoc()

    _install_firecrawl_stub(monkeypatch, FakeFirecrawl)

    results = mod.fetch()
    assert len(results) == 1
    assert results[0]["product"] == "Bulk Earbuds Wholesale"
    assert results[0]["source"] == "alibaba_firecrawl"
    assert results[0]["confidence_tier"] == "live"


def test_alibaba_fetch_falls_back_to_mock_on_firecrawl_failure(monkeypatch):
    import backend.adapters.alibaba_trends as mod
    mod._CACHE = []
    mod._CACHE_TS = 0.0
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-test-key")

    class FakeFirecrawl:
        def __init__(self, api_key=None):
            pass

        def scrape(self, url, formats=None):
            raise RuntimeError("scrape failed")

    _install_firecrawl_stub(monkeypatch, FakeFirecrawl)

    results = mod.fetch()
    assert all(r["source"] == "alibaba_mock" for r in results)


def test_top_opportunities_ranked():
    from core.signals import SignalEngine
    engine = SignalEngine()
    signals = [
        {"product": "a", "score": 0.3},
        {"product": "b", "score": 0.9},
        {"product": "c", "score": 0.6},
    ]
    top = engine.top_opportunities(signals, n=2)
    assert top[0]["product"] == "b"
    assert top[1]["product"] == "c"
