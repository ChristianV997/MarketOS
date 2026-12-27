"""Exception text from analysis code must not reach commercial-intelligence or weekly-report responses."""
from __future__ import annotations

import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import commercial_intelligence as routes
from backend.commercial_intelligence import intelligence_runner
from backend.identity.operator_gates import commercial_intelligence_run_gate
from backend.identity.workspaces import WorkspaceAccess

CANARY = "path=/var/secret/SYNTHETIC.json token=sk_live_SYNTHETIC"


def _boom(*_args, **_kwargs):
    raise RuntimeError(CANARY)


def _client() -> TestClient:
    app = FastAPI()
    app.include_router(routes.router)
    access = WorkspaceAccess("https://issuer.test", "user", "ws_owner", "internal", "n")
    app.dependency_overrides[commercial_intelligence_run_gate] = lambda: access
    return TestClient(app)


@pytest.mark.parametrize(
    ("path", "seam", "code"),
    [
        ("features/extract", "extract_evidence_features", "feature_extraction_failed"),
        ("market/analyze", "analyze_market_category", "market_analysis_failed"),
        ("product/analyze", "analyze_product_viability", "product_analysis_failed"),
    ],
)
def test_handler_failure_returns_stable_code_and_type(monkeypatch, path, seam, code):
    monkeypatch.setattr(routes, seam, _boom)

    response = _client().post(f"/api/commercial-intelligence/{path}", json={})

    assert response.json() == {"status": "partial", "warnings": [f"{code}:RuntimeError"]}


def test_cycle_warnings_carry_no_exception_text(monkeypatch):
    monkeypatch.setattr(intelligence_runner, "analyze_market_category", _boom)

    response = _client().post("/api/commercial-intelligence/cycle", json={})

    assert response.json()["warnings"] == ["commercial_intelligence_partial:RuntimeError"]
    assert "SYNTHETIC" not in response.text


def test_weekly_report_section_failure_carries_no_exception_text(monkeypatch):
    import backend.metrics.profitability as profitability
    from backend.reporting.weekly_report import generate_report

    monkeypatch.setattr(profitability, "calculate_profitability", _boom)

    report = generate_report(persist=False)

    assert report["profitability"] == {
        "status": "error", "error": "report_section_failed", "error_type": "RuntimeError",
    }
    assert "SYNTHETIC" not in json.dumps(report)
