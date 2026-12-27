"""Operator gates on the dropship router (``api/dropship_dashboard.py``).

Alerts, reports, spend, profit and campaign data are global operator data, and three routes change
state (alert notifications, ad-platform metric ingest, budget scaling). A refused request must run
no handler code. Side effects are recorders; nothing reads real credentials or the network.
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api import dropship_dashboard as dashboard
from backend.identity.errors import IdentityError
from backend.identity.http import get_token_verifier, get_workspace_repository
from backend.identity.principal import VerifiedPrincipal
from backend.identity.roles import CLIENT_VIEWER, INTERNAL_OPERATOR

from .conftest import ALICE, ISSUER, OWNER_ALICE

VIEWER = VerifiedPrincipal(ISSUER, "user_viewer")
TOKENS = {"tok-operator": ALICE, "tok-viewer": VIEWER}
OPERATOR = {"Authorization": "Bearer tok-operator"}

# (method, path, seam the handler would reach)
GATED = [
    ("GET", "/summary", None),
    ("GET", "/campaigns", None),
    ("GET", "/profitability", "backend.metrics.profitability.calculate_profitability"),
    ("GET", "/profitability/products", "backend.metrics.profitability.calculate_profitability"),
    ("GET", "/profitability/product/widget", "backend.metrics.profitability.product_timeline"),
    ("GET", "/forecast", "backend.metrics.profitability.revenue_forecast"),
    ("GET", "/costs/summary", "backend.cost_tracking.cost_report"),
    ("GET", "/costs/timeline", "backend.cost_tracking.cost_timeline"),
    ("GET", "/costs/by-service", "backend.cost_tracking.cost_report"),
    ("GET", "/errors/summary", "backend.error_telemetry.error_summary"),
    ("GET", "/errors/recent", "backend.error_telemetry.error_details"),
    ("GET", "/metrics/ingest", "backend.metrics.campaign_metrics.ingest_campaign_metrics"),
    ("GET", "/metrics/performance", "backend.metrics.campaign_metrics.campaign_performance"),
    ("GET", "/metrics/campaign/camp-1", "backend.metrics.campaign_metrics.campaign_by_id"),
    ("GET", "/optimization/scaling-decisions", "backend.optimization.budget_scaling.compute_scaling_decisions"),
    ("GET", "/optimization/scaling-summary", "backend.optimization.budget_scaling.scaling_summary"),
    ("GET", "/alerts", "backend.monitoring.alerts.alert_summary"),
    ("POST", "/alerts/evaluate", "backend.monitoring.alerts.evaluate_alerts"),
    ("GET", "/report", "backend.reporting.weekly_report.latest_report"),
    ("GET", "/report?regenerate=true", "backend.reporting.weekly_report.generate_report"),
    ("GET", "/calibration", "backend.metrics.calibration_tuning.confidence_report"),
    ("GET", "/config/credentials-needed", "backend.config.get_credential"),
]

REFUSALS = [
    pytest.param("wired", {}, 401, id="anonymous"),
    pytest.param("wired", {"Authorization": "Bearer tok-forged"}, 401, id="forged-token"),
    pytest.param("wired", {"Authorization": "Bearer tok-viewer"}, 403, id="client-viewer"),
    pytest.param("unwired", OPERATOR, 503, id="unconfigured"),
]


class FakeVerifier:
    def verify(self, token: str) -> VerifiedPrincipal:
        try:
            return TOKENS[token]
        except KeyError:
            raise IdentityError() from None


@pytest.fixture
def store(repo):
    repo.create_workspace(OWNER_ALICE, "internal", "Owner Workspace")
    repo.add_member(OWNER_ALICE, ALICE.issuer, ALICE.subject, INTERNAL_OPERATOR)
    repo.add_member(OWNER_ALICE, VIEWER.issuer, VIEWER.subject, CLIENT_VIEWER)
    return repo


def _client(store, wiring: str) -> TestClient:
    app = FastAPI()
    app.include_router(dashboard.router, prefix="/api/dropship")
    if wiring == "wired":
        app.dependency_overrides[get_token_verifier] = lambda: FakeVerifier()
        app.dependency_overrides[get_workspace_repository] = lambda: store
    return TestClient(app)


def _record(monkeypatch, tmp_path, target: str | None) -> list:
    calls: list = []
    monkeypatch.setattr(dashboard, "_DROPSHIP_SNAPSHOT_PATH", tmp_path / "dropship.json")
    if target is None:
        (tmp_path / "dropship.json").write_text('{"launches": [], "canary": "snapshot"}')
    else:
        monkeypatch.setattr(target, lambda *a, **k: calls.append(target) or {})
    return calls


@pytest.mark.parametrize(("method", "path", "target"), GATED)
@pytest.mark.parametrize(("wiring", "headers", "status"), REFUSALS)
def test_refused_identity_runs_no_handler(store, monkeypatch, tmp_path, method, path, target, wiring, headers, status):
    calls = _record(monkeypatch, tmp_path, target)

    response = _client(store, wiring).request(method, f"/api/dropship{path}", headers=headers)

    assert response.status_code == status
    assert calls == []
    assert "canary" not in response.text


@pytest.mark.parametrize(("method", "path", "target"), GATED)
def test_internal_operator_is_served(store, monkeypatch, tmp_path, method, path, target):
    calls = _record(monkeypatch, tmp_path, target)

    response = _client(store, "wired").request(method, f"/api/dropship{path}", headers=OPERATOR)

    assert response.status_code == 200
    if target is not None:
        assert target in calls


def test_every_ungated_route_is_listed_here():
    """A new route must be gated, or be added here as holding no operator data."""
    open_paths = {"/status", "/signal-cache", "/discovery/sources", "/config/services"}
    ungated = {route.path for route in dashboard.router.routes if not route.dependant.dependencies}
    assert ungated == open_paths


def test_scaling_write_failure_does_not_return_exception_text(store, monkeypatch):
    import backend.optimization.budget_scaling as scaling

    monkeypatch.setattr(scaling, "compute_scaling_decisions", lambda **_: [{"campaign_id": "c"}])
    monkeypatch.setattr(scaling, "apply_scaling_decisions",
                        lambda _: {"status": "error", "error": "[Errno 13] /srv/secret-canary", "applied": 0})

    response = _client(store, "wired").get("/api/dropship/optimization/scaling-decisions", headers=OPERATOR)

    assert response.json()["error"] == "scaling_decisions_write_failed"
    assert "secret-canary" not in response.text
