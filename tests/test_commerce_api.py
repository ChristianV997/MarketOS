"""Safety checks for the commerce-cycle API boundary."""
from unittest.mock import MagicMock, patch
import asyncio
import json
from pathlib import Path
import pytest


def test_live_commerce_cycle_is_refused_before_dispatch():
    from backend.api import commerce_cycle

    with patch("backend.commerce.run_commerce_cycle") as run:
        response = commerce_cycle({"dry_run": False})

    assert response == {"launchable": False, "approval_state": "not_granted", "reasons": ["live_approval_unavailable"]}
    run.assert_not_called()


def test_confirm_live_flag_alone_never_reaches_the_loop():
    from backend.api import commerce_cycle

    report = MagicMock()
    report.to_dict.return_value = {"cycle": "must-not-run"}
    with patch("backend.commerce.run_commerce_cycle", return_value=report) as run:
        response = commerce_cycle({"dry_run": False, "confirm_live": True, "approval_state": "approved"})

    assert response["launchable"] is False
    assert response["reasons"] == ["live_approval_unavailable"]
    run.assert_not_called()


def test_string_false_is_malformed_and_never_dispatches():
    from backend.api import commerce_cycle

    with patch("backend.commerce.run_commerce_cycle") as run:
        response = commerce_cycle({"dry_run": "false"})

    assert response == {"launchable": False, "reasons": ["invalid_dry_run_flag"]}
    run.assert_not_called()


def test_lifespan_starts_and_stops_runtime_services(monkeypatch):
    import backend.api as api

    events: list[str] = []

    class Thread:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def start(self):
            events.append("thread")

    monkeypatch.setattr(api.threading, "Thread", Thread)
    monkeypatch.setattr("backend.core.serializer.load", lambda path: None)
    monkeypatch.setattr("backend.core.serializer.save", lambda state, path: events.append("save"))
    monkeypatch.setattr(api, "_start_runtime_services", lambda: events.append("start_services"))
    monkeypatch.setattr(api, "_stop_runtime_services", lambda: events.append("stop_services"))

    async def exercise():
        async with api._lifespan(api.app):
            assert api._bg_running is True
            assert events.count("thread") == 2
            assert "start_services" in events
        assert api._bg_running is False

    asyncio.run(exercise())
    assert events[-2:] == ["stop_services", "save"]


def test_readiness_distinguishes_health_from_runtime_startup(monkeypatch):
    # /ready and /health live in api.routes.health (extracted from
    # backend/api.py during the Tier-0-style route-split refactor, which
    # predates the codex-commerce-evaluation-layer merge that brought this
    # test in) rather than as bare module-level functions on backend.api.
    import backend.api as api
    from api.routes import health as health_routes
    from fastapi.testclient import TestClient

    monkeypatch.setattr("backend.core.serializer.load", lambda _path: None)
    monkeypatch.setattr("backend.core.serializer.save", lambda *_args: None)
    monkeypatch.setattr(api, "_start_runtime_services", lambda: None)
    monkeypatch.setattr(api, "_stop_runtime_services", lambda: None)

    # Unlike its sibling tests in this file, this test previously left
    # api.threading.Thread unstubbed — `with TestClient(...)` below runs
    # the real FastAPI lifespan, which starts real daemon background
    # threads (_background_runner/_research_runner) that call run_cycle()
    # for real. Those threads outlive this test (the lifespan's shutdown
    # only flips _bg_running; the thread body doesn't necessarily notice
    # before its next sleep interval), corrupting global learning-state
    # singletons (bandit_memory, event_log, calibration stores, etc.) for
    # every test that runs afterward in the same process — a real,
    # non-deterministic cross-test pollution bug, not just theoretical.
    class InertThread:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def start(self):
            return None

    monkeypatch.setattr(api.threading, "Thread", InertThread)

    api._bg_running = False
    api._runtime_services_ready = False
    assert health_routes.ready().status_code == 503
    health_response = health_routes.health()
    assert health_response["ok"] is True
    assert "mvp" in health_response

    with TestClient(api.app) as client:
        response = client.get("/ready")
        assert response.status_code == 200
        readiness = response.json()
        assert readiness["ready"] is True
        assert "mvp" in readiness


def test_readiness_can_require_medusa_when_explicitly_configured(monkeypatch):
    # /ready lives in api.routes.health (see
    # test_readiness_distinguishes_health_from_runtime_startup above).
    import backend.api as api
    from api.routes import health as health_routes
    from backend.contracts.adapters import AdapterHealth

    monkeypatch.setenv("MEDUSA_REQUIRED_FOR_READY", "true")
    monkeypatch.setattr(api, "_bg_running", True)
    monkeypatch.setattr(api, "_runtime_services_ready", True)

    class Provider:
        def health(self):
            return AdapterHealth("medusa", configured=True, reachable=False, detail="sidecar starting")

    monkeypatch.setattr("backend.integrations.medusa.commerce_provider", Provider())
    response = health_routes.ready()
    assert response.status_code == 503
    assert response.body and b"required_medusa_unavailable" in response.body


def test_signal_metrics_endpoint_exposes_cache_telemetry():
    # /metrics/signals lives in api.routes.metrics for the same reason.
    from api.routes.metrics import signal_metrics
    result = signal_metrics()
    assert "cache_hit_rate" in result
    assert "last_refresh_duration_s" in result
    assert "source_failures" in result


def test_provider_cycle_endpoint_requires_urls_and_refuses_live_before_dispatch():
    from backend.api import commerce_provider_cycle
    assert commerce_provider_cycle({})["reasons"] == ["provider_cycle_requires_1_to_20_urls"]
    assert commerce_provider_cycle({"urls": ["https://example.com"], "dry_run": False})["reasons"] == ["live_approval_unavailable"]


def _raw(payload: dict) -> bytes:
    import json

    return json.dumps(payload).encode("utf-8")


def _signed_integration(secret: str, payload: dict) -> str:
    import hashlib
    import hmac

    return "sha256=" + hmac.new(secret.encode("utf-8"), _raw(payload), hashlib.sha256).hexdigest()


def test_integration_webhook_deduplicates_and_publishes_to_broker(monkeypatch):
    from backend.api import integration_webhook
    from backend.integrations.medusa import commerce_provider
    monkeypatch.setenv("MEDUSA_WEBHOOK_SECRET", "synthetic-medusa-secret")
    commerce_provider.webhook_events.clear()
    payload = {"id": "evt-api-1", "type": "order.created"}
    signature = _signed_integration("synthetic-medusa-secret", payload)
    first = integration_webhook("medusa", payload, x_webhook_signature=signature, raw_body=_raw(payload))
    second = integration_webhook("medusa", payload, x_webhook_signature=signature, raw_body=_raw(payload))
    assert first["accepted"] is True
    assert first["broker_event_id"]
    assert second == {"accepted": False, "duplicate": True, "event_id": "evt-api-1"}


def test_integration_webhook_rejects_unsupported_or_unidentified_events(monkeypatch):
    from backend.api import integration_webhook
    monkeypatch.setenv("MEDUSA_WEBHOOK_SECRET", "synthetic-medusa-secret")
    payload = {"type": "order.created"}
    assert integration_webhook("unknown", {"id": "evt"}).status_code == 404
    assert integration_webhook("medusa", payload, x_webhook_signature=_signed_integration("synthetic-medusa-secret", payload), raw_body=_raw(payload)).status_code == 400


def test_integration_webhook_without_a_configured_secret_publishes_nothing(monkeypatch):
    from backend.api import integration_webhook
    from backend.integrations.medusa import commerce_provider
    monkeypatch.delenv("MEDUSA_WEBHOOK_SECRET", raising=False)
    commerce_provider.webhook_events.clear()
    payload = {"id": "evt-api-unsigned", "type": "order.created"}
    response = integration_webhook("medusa", payload)
    assert response.status_code == 503
    assert b"webhook_secret_unconfigured" in response.body
    assert "evt-api-unsigned" not in str(commerce_provider.webhook_events)


def test_commerce_publish_refuses_live_before_publishing():
    from backend.api import commerce_publish
    from backend.identity.workspaces import WorkspaceAccess
    access = WorkspaceAccess("https://issuer.test", "operator", "ws_owner", "internal", "owner", "internal_operator")
    bundle = {"artifact_id": "bundle-api", "product_id": "p", "creative_id": "c", "primary_text": "Try it"}
    assert commerce_publish({"bundle": bundle, "dry_run": True}, access)["published"] is True
    assert commerce_publish({"bundle": bundle, "dry_run": False}, access)["reasons"] == ["live_approval_unavailable"]


def test_postiz_analytics_reconcile_translates_and_records_feedback(monkeypatch):
    import backend.api as api
    from evaluation.contracts import CampaignObservation, DataQuality

    class Publisher:
        def fetch_campaign_observation(self, post_id, campaign_id, **kwargs):
            assert post_id == "post-1"
            assert campaign_id == "campaign-1"
            assert kwargs["days"] == 7
            return CampaignObservation(
                observation_id="postiz-analytics:post-1:7", campaign_id=campaign_id,
                product_id=kwargs["product_id"], creative_id=kwargs["creative_id"], impressions=100, clicks=5,
                quality=DataQuality(provenance="live", attribution="attributed", source_ref="postiz:post-1"),
            )

    class Recorder:
        def record_observation(self, observation):
            assert observation.impressions == 100
            return {"recorded": True, "deduplicated": False}

    monkeypatch.setattr("backend.integrations.postiz.publisher", Publisher())
    monkeypatch.setattr("backend.commerce.feedback.webhook_feedback_recorder", Recorder())
    result = api.reconcile_postiz_analytics({"post_id": "post-1", "campaign_id": "campaign-1", "product_id": "p1", "creative_id": "cr1", "days": 7})
    assert result["reconciled"] is True
    assert result["observation"]["campaign_id"] == "campaign-1"


def test_integration_webhook_verifies_the_bytes_received(monkeypatch):
    import hashlib
    import hmac
    from fastapi.testclient import TestClient
    from backend.api import app
    from backend.integrations.medusa import commerce_provider

    monkeypatch.setenv("MEDUSA_WEBHOOK_SECRET", "secret")
    commerce_provider.webhook_events.clear()
    # Spacing and key order are the sender's own: neither compact nor sorted.
    body = b'{ "type": "order.created",  "id": "evt-signature" }'
    signature = hmac.new(b"secret", body, hashlib.sha256).hexdigest()
    client = TestClient(app)

    def send(content: bytes, value: str):
        headers = {"Content-Type": "application/json", "X-Webhook-Signature": value}
        return client.post("/integrations/webhooks/medusa", content=content, headers=headers)

    # The same JSON re-serialized is different bytes, so the signature no longer matches.
    assert send(b'{"id":"evt-signature","type":"order.created"}', signature).status_code == 401
    assert send(body, "bad").status_code == 401
    accepted = send(body, signature)
    assert accepted.status_code == 200 and accepted.json()["accepted"] is True


def test_webhook_outcome_metrics_are_exported():
    pytest.importorskip("prometheus_client")
    # /metrics/prometheus lives in api.routes.observability for the same
    # reason as the other prometheus_metrics tests in this file.
    from api.routes.observability import prometheus_metrics
    payload = prometheus_metrics().body.decode()
    assert "marketos_integration_webhook_events_total" in payload


def test_optional_integration_health_is_safe_when_unconfigured():
    from backend.api import integrations_health
    result = integrations_health()
    assert "medusa" in result["integrations"]
    assert "postiz" in result["integrations"]
    assert result["integrations"]["medusa"]["configured"] is False


def test_integration_health_is_exported_to_prometheus():
    pytest.importorskip("prometheus_client")
    import backend.api as api
    from api.routes.observability import prometheus_metrics
    api._integration_health_cache.clear()
    result = api.integrations_health()
    assert "crawl4ai" in result["integrations"]
    payload = prometheus_metrics().body.decode("utf-8")
    assert "marketos_integration_configured" in payload
    assert "marketos_integration_reachable" in payload
    assert "marketos_integration_health_probe_duration_seconds" in payload


def test_prometheus_exposes_signal_cache_metric_families():
    pytest.importorskip("prometheus_client")
    # /metrics/prometheus lives in api.routes.observability for the same reason.
    from api.routes.observability import prometheus_metrics
    from core.signals import SignalEngine

    engine = SignalEngine()
    engine.register_source("prometheus-test", lambda: (_ for _ in ()).throw(RuntimeError("offline")))
    engine.get(force_refresh=True)
    engine.get()
    payload = prometheus_metrics().body.decode("utf-8")
    assert "marketos_signal_cache_hits_total" in payload
    assert "marketos_signal_cache_lookups_total" in payload
    assert "marketos_signal_cache_refreshes_total" in payload
    assert "marketos_signal_cache_refresh_duration_seconds" in payload
    assert "marketos_signal_cache_last_refresh_duration_seconds" in payload
    assert "marketos_signal_source_failures_total" in payload


def test_prometheus_exposes_commerce_economics_metric_families(monkeypatch):
    pytest.importorskip("prometheus_client")
    from api.routes.observability import prometheus_metrics
    from backend.commerce.loop import CommerceLoop
    from backend.commerce.launch import LaunchExecutor
    from backend.commerce.feedback import FeedbackRecorder
    from backend.commerce.scoring import OpportunityScorer
    from evaluation.contracts import DataQuality, ProductCandidate

    live = DataQuality(provenance="live", attribution="attributed")
    monkeypatch.setattr("backend.commerce.scoring.find_similar_products", lambda query, top_k=3: [])
    monkeypatch.setattr("backend.commerce.scoring.find_similar_campaigns", lambda query, top_k=3: [])
    monkeypatch.setattr("backend.commerce.creative.generate_creative", lambda product, angle: f"{product}:{angle}:script")

    loop = CommerceLoop(
        scorer=OpportunityScorer(),
        launcher=LaunchExecutor(
            create_campaign=lambda **kwargs: {"campaign_id": "camp-metrics"},
            create_ad_group=lambda **kwargs: {"adgroup_id": "ag-metrics"},
            create_ad=lambda **kwargs: {"ad_id": "ad-metrics"},
            metrics_provider=lambda campaign_ids: ({"spend": 10.0, "revenue": 25.0}, live),
        ),
        feedback=FeedbackRecorder(
            campaign_memory=type("FakeCampaignMemory", (), {"index_campaign": lambda self, **kwargs: 1})(),
            reinforcement_memory=type("FakeReinforcementMemory", (), {"record_outcome": lambda self, **kwargs: None})(),
            signal_memory=type("FakeSignalMemory", (), {"index_keyword": lambda self, *args, **kwargs: 1})(),
        ),
    )
    loop.run_cycle(
        signals=[{"id": "s1", "product": "Gadget", "score": 0.9, "engagement": 0.9, "velocity": 0.7, "quality": live}],
        products={"Gadget": ProductCandidate("gadget", "Gadget", selling_price=100.0, quality=live)},
        offers={},
        top_k=1,
        budget=25.0,
        dry_run=True,
    )

    payload = prometheus_metrics().body.decode("utf-8")
    assert "marketos_commerce_cycle_ranked_total" in payload
    assert "marketos_commerce_cycle_launchable_total" in payload
    assert "marketos_commerce_cycle_spend_total" in payload
    assert "marketos_commerce_cycle_revenue_total" in payload
    assert "marketos_commerce_cycle_last_roas" in payload


def test_api_deployment_smoke_runs_dry_commerce_cycle(monkeypatch):
    """Exercise the public HTTP surface through startup, execution, and shutdown.

    Runtime workers are replaced with inert threads so this remains a true
    application-lifespan test without creating background commerce activity.
    """
    from fastapi.testclient import TestClient
    import backend.api as api

    class InertThread:
        def __init__(self, **kwargs):
            self.kwargs = kwargs

        def start(self):
            return None

    fixture_dir = Path(__file__).parent / "fixtures"
    payload = {
        "signals": json.loads((fixture_dir / "commerce_signals.json").read_text()),
        "products": json.loads((fixture_dir / "commerce_products.json").read_text()),
        "offers": json.loads((fixture_dir / "commerce_offers.json").read_text()),
        "top_k": 1,
        "budget": 25,
    }

    monkeypatch.setattr(api.threading, "Thread", InertThread)
    monkeypatch.setattr("backend.core.serializer.load", lambda _path: None)
    monkeypatch.setattr("backend.core.serializer.save", lambda *_args: None)
    monkeypatch.setattr(api, "_start_runtime_services", lambda: None)
    monkeypatch.setattr(api, "_stop_runtime_services", lambda: None)
    # Commerce execution is operator-only. This test covers the dry-run contract for an authorized caller;
    # refusal of anonymous and non-operator callers is covered in tests/identity/test_runtime_control_gates.py.
    from backend.identity.operator_gates import commerce_execution_gate
    from backend.identity.workspaces import WorkspaceAccess

    operator = WorkspaceAccess("https://issuer.test", "synthetic-operator", "ws_synthetic", "internal", "synthetic", "internal_operator")
    monkeypatch.setitem(api.app.dependency_overrides, commerce_execution_gate, lambda: operator)

    with TestClient(api.app) as client:
        health = client.get("/health")
        response = client.post("/commerce/cycle", json=payload)

    assert health.status_code == 200
    health_payload = health.json()
    assert health_payload["ok"] is True
    assert "mvp" in health_payload
    assert response.status_code == 200
    result = response.json()
    assert result["dry_run"] is True
    assert result["summary"] == {
        "signals_collected": 1,
        "ranked": 1,
        "creatives": 1,
        "launches": 1,
        "outcomes": 1,
        "feedback_records": 1,
        "launchable": 1,
    }
