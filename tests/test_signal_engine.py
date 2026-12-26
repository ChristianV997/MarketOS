from core.signals import SignalEngine
import threading
import time


def test_get_returns_empty_when_no_sources():
    engine = SignalEngine()
    signals = engine.get()
    assert isinstance(signals, list)
    assert signals == []
    demo = engine._mock_signals()
    assert demo == engine._mock_signals()
    assert all(row["evidence_mode"] == "fixture" for row in demo)


def test_get_uses_registered_source():
    engine = SignalEngine()

    def my_source():
        return [{"product": "super_widget", "score": 0.9}]

    engine.register_source("test", my_source)
    signals = engine.get()
    assert any(s["product"] == "super_widget" for s in signals)


def test_get_reuses_recent_result_unless_refresh_is_requested():
    engine = SignalEngine()
    calls = []

    def source():
        calls.append(True)
        return [{"product": f"widget-{len(calls)}", "score": 0.9}]

    engine.register_source("test", source)
    first = engine.get()
    second = engine.get()
    refreshed = engine.get(force_refresh=True)

    assert [item["product"] for item in first] == ["widget-1"]
    assert [item["product"] for item in second] == ["widget-1"]
    assert [item["product"] for item in refreshed] == ["widget-2"]
    assert len(calls) == 2


def test_cached_results_are_not_mutated_by_callers():
    engine = SignalEngine()
    engine.register_source("test", lambda: [{"product": "widget", "score": 0.9}])
    first = engine.get()
    first[0]["product"] = "changed"
    second = engine.get()
    assert second[0]["product"] == "widget"


def test_cache_stats_report_hits_refreshes_and_source_failures():
    engine = SignalEngine()

    def broken_source():
        raise RuntimeError("offline")

    engine.register_source("broken", broken_source)
    engine.get(force_refresh=True)
    engine.get()
    stats = engine.cache_stats()
    assert stats["refresh_count"] == 1
    assert stats["cache_hits"] == 1
    assert stats["cache_hit_rate"] == 0.5
    assert stats["source_failures"] == {"broken": 1}
    assert stats["last_refresh_duration_s"] >= 0


def test_get_returns_empty_on_source_error():
    engine = SignalEngine()

    def bad_source():
        raise RuntimeError("network error")

    engine.register_source("bad", bad_source)
    signals = engine.get()
    assert isinstance(signals, list)
    assert signals == []


def test_get_attaches_source_name():
    engine = SignalEngine()

    def my_source():
        return [{"product": "thing", "score": 0.7}]

    engine.register_source("mydata", my_source)
    signals = engine.get()
    thing = next(s for s in signals if s["product"] == "thing")
    assert thing["source"] == "mydata"


def test_filter_opportunities():
    engine = SignalEngine()
    signals = [
        {"product": "a", "score": 0.8},
        {"product": "b", "score": 0.3},
        {"product": "c", "score": 0.5},
    ]
    filtered = engine.filter_opportunities(signals, min_score=0.5)
    assert len(filtered) == 2
    assert all(s["score"] >= 0.5 for s in filtered)


def test_filter_opportunities_empty():
    engine = SignalEngine()
    assert engine.filter_opportunities([], min_score=0.5) == []


def test_top_opportunities():
    engine = SignalEngine()
    signals = [
        {"product": "a", "score": 0.2},
        {"product": "b", "score": 0.9},
        {"product": "c", "score": 0.6},
        {"product": "d", "score": 0.4},
    ]
    top = engine.top_opportunities(signals, n=2)
    assert len(top) == 2
    assert top[0]["product"] == "b"
    assert top[1]["product"] == "c"


def test_mock_signals_contain_platform_and_market():
    engine = SignalEngine()
    signals = engine._mock_signals()
    for s in signals:
        assert "market" in s
        assert "platform" in s


def test_refresh_fetches_sources_concurrently():
    engine = SignalEngine()
    engine._max_source_workers = 2
    barrier = threading.Barrier(2)

    def source(name):
        def fetch():
            barrier.wait(timeout=1)
            return [{"product": name, "score": 0.8}]
        return fetch

    engine.register_source("one", source("one"))
    engine.register_source("two", source("two"))
    signals = engine.get(force_refresh=True)
    assert {item["product"] for item in signals} == {"one", "two"}
    assert engine.cache_stats()["source_successes"] == {"one": 1, "two": 1}


def test_concurrent_refreshes_share_one_provider_call():
    engine = SignalEngine()
    calls = []
    started = threading.Event()
    release = threading.Event()

    def source():
        calls.append(True)
        started.set()
        release.wait(timeout=1)
        return [{"product": "shared", "score": 0.9}]

    engine.register_source("shared", source)
    results = []
    first = threading.Thread(target=lambda: results.append(engine.get(force_refresh=True)))
    second = threading.Thread(target=lambda: results.append(engine.get(force_refresh=True)))
    first.start()
    assert started.wait(timeout=1)
    second.start()
    time.sleep(0.02)
    release.set()
    first.join(timeout=1)
    second.join(timeout=1)
    assert len(calls) == 1
    assert len(results) == 2
    assert all(result[0]["product"] == "shared" for result in results)


def test_explicitly_nonoperational_signals_do_not_enter_default_stream(monkeypatch):
    from backend.discovery.registry import discovery_registry
    monkeypatch.setattr(discovery_registry, "_sources", {})
    engine = SignalEngine()
    engine.register_source("alibaba", lambda: [{
        "product": "synthetic product", "source": "alibaba_mock", "score": 0.99,
        "confidence_tier": "mock_only",
    }])
    engine.register_source("legacy", lambda: [
        {"product": "proxy product", "source": "trendspyg_proxy", "score": 0.9},
        {"product": "fixture product", "evidence_mode": "fixture", "score": 0.9},
        {"product": "stale product", "stale": True, "score": 0.9},
        {"product": "manual observation", "source": "manual_import",
         "evidence_mode": "manual_import", "score": 0.7},
    ])
    actual = engine.get(force_refresh=True)
    assert [row["product"] for row in actual] == ["manual observation"]
    assert engine.get() == actual
    health = next(row for row in discovery_registry.status_report() if row["name"] == "alibaba")
    assert health["status"] == "error"
    assert health["last_fetch_count"] == 0
    assert health["last_error"] == "nonoperational_source_rows_excluded"


def test_only_fixture_sources_do_not_trigger_random_replacement():
    engine = SignalEngine()
    engine.register_source("offline", engine._mock_signals)
    assert engine.get(force_refresh=True) == []
    assert engine.get() == []
    assert engine.cache_stats()["cache_hits"] == 1
    assert engine.cache_stats()["feed_status"] == "unavailable"
