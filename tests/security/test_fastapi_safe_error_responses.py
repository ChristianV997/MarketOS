"""Regression checks for the legacy FastAPI disclosure response boundaries."""

import ast
import json
from pathlib import Path

import pytest

from backend.identity.workspaces import WorkspaceAccess

ROOT = Path(__file__).resolve().parents[2]
CANARY = "private-path-and-token-canary"
OWNED = (
    "api/onboarding.py", "api/routes/commercial_intelligence.py",
    "api/routes/execution_cockpit.py", "api/routes/observability.py",
    "api/routes/operations.py", "api/routes/simulation.py", "api/routes/stack.py",
    "api/routes/tiktok.py", "backend/api.py", "backend/sidecars/browser_use_api.py",
)
OPERATOR = WorkspaceAccess("issuer", "subject", "workspace", "internal", "Workspace")


def test_owned_handlers_do_not_reflect_caught_exceptions():
    for name in OWNED:
        tree = ast.parse((ROOT / name).read_text(encoding="utf-8"))
        for handler in (node for node in ast.walk(tree) if isinstance(node, ast.ExceptHandler) and node.name):
            for node in ast.walk(handler):
                if isinstance(node, (ast.Return, ast.Raise, ast.Assign)):
                    expr = ast.unparse(node)
                    assert f"str({handler.name})" not in expr, (name, node.lineno)
                    assert f"repr({handler.name})" not in expr, (name, node.lineno)
                    assert "{" + handler.name + "}" not in expr, (name, node.lineno)


def _fail(*args, **kwargs):
    raise RuntimeError(CANARY)


@pytest.mark.parametrize("handler", ["snapshot", "observability_snapshot", "observability_entropy", "observability_traces"])
def test_observability_failure_does_not_expose_exception(monkeypatch, handler):
    from api.routes import observability
    from backend.observability import exporters

    for name in ("cognition_json", "entropy_json", "recent_traces_json"):
        monkeypatch.setattr(exporters, name, _fail)
    if handler == "snapshot":
        from backend.runtime import state
        monkeypatch.setattr(state, "build_snapshot", _fail)
    call = getattr(observability, handler)
    result = call(access=OPERATOR) if handler in ("observability_snapshot", "observability_entropy") else call()
    assert result["error"] == "internal_error"
    assert CANARY not in json.dumps(result)


def test_commercial_analysis_failure_stays_partial(monkeypatch):
    from api.routes import commercial_intelligence
    from backend.identity.workspaces import WorkspaceAccess

    access = WorkspaceAccess("issuer", "subject", "workspace", "internal", "Workspace")
    monkeypatch.setattr(commercial_intelligence, "extract_evidence_features", _fail)
    result = commercial_intelligence.features_extract({}, access)
    assert result == {"status": "partial", "warnings": ["feature_extraction_failed:RuntimeError"]}
    assert CANARY not in json.dumps(result)


def test_cockpit_mutation_remains_blocked():
    from fastapi import HTTPException
    from api.routes import execution_cockpit
    from backend.identity.workspaces import WorkspaceAccess

    access = WorkspaceAccess("issuer", "subject", "workspace", "internal", "Workspace")
    with pytest.raises(HTTPException) as exc:
        execution_cockpit.resolve_task("task-1", access)
    assert exc.value.status_code == 403
    assert exc.value.detail == {"code": "cockpit_http_mutation_unavailable"}


def test_simulation_failure_preserves_scores_fallback(monkeypatch):
    from api.routes import simulation
    from simulation import engine

    monkeypatch.setattr(engine.simulation_engine, "report", _fail)
    result = simulation.simulation_report()
    assert result == {"error": "internal_error"}
    monkeypatch.setattr(engine.simulation_engine, "score_signals", _fail)
    result = simulation.simulation_scores()
    assert result == {"error": "internal_error", "scores": []}
    assert CANARY not in json.dumps(result)


def test_operations_failure_stays_failed(monkeypatch):
    from api.routes import operations

    monkeypatch.setattr(operations, "create_operating_plan_cycle", _fail)
    result = operations.create_plan({}, OPERATOR)
    assert result == {"status": "failed", "errors": ["internal_error"]}
    assert CANARY not in json.dumps(result)


def test_operations_note_sync_failure_names_only_the_error_type(monkeypatch):
    from backend.obsidian import sync
    from backend.operations.operations_runner import _sync

    monkeypatch.setattr(sync, "sync_progress_snapshot_note", _fail)
    result = _sync("sync_progress_snapshot_note", object())
    assert result["status"] == "warning"
    assert CANARY not in json.dumps(result)


def test_backend_invalid_evaluation_does_not_echo_input():
    from backend import api

    result = api.evaluation_product({"product": {CANARY: "invalid"}})
    assert result == {"launchable": False, "reasons": ["invalid_evaluation_request"]}
    assert CANARY not in json.dumps(result)


@pytest.mark.parametrize(
    ("error_type", "status", "detail"),
    [
        (PermissionError, 403, "browser_permission_denied"),
        (ValueError, 400, "browser_invalid_request"),
        (RuntimeError, 503, "browser_unavailable"),
    ],
)
def test_browser_sidecar_failure_returns_and_logs_only_a_fixed_code(
    monkeypatch, caplog, error_type, status, detail
):
    from fastapi.testclient import TestClient

    from backend.sidecars import browser_use_api

    class FailingWorker:
        async def execute(self, *args, **kwargs):
            raise error_type(CANARY)

    monkeypatch.setenv("BROWSER_USE_WORKER_TOKEN", "fixture-worker-token")
    monkeypatch.setattr(browser_use_api, "_new_worker", FailingWorker)

    response = TestClient(browser_use_api.app).post(
        "/execute",
        headers={"Authorization": "Bearer fixture-worker-token"},
        json={"workflow": "supplier_research", "context": {"dry_run": True}},
    )

    assert response.status_code == status
    assert response.json() == {"detail": detail}
    assert CANARY not in caplog.text
    assert detail in caplog.text


def test_browser_sidecar_says_when_the_refusal_is_a_missing_approval(monkeypatch):
    from fastapi.testclient import TestClient

    from backend.sidecars import browser_use_api

    monkeypatch.setenv("BROWSER_USE_WORKER_TOKEN", "fixture-worker-token")
    monkeypatch.setenv("BROWSER_USE_ALLOWED_DOMAINS", "supplier.example")

    response = TestClient(browser_use_api.app).post(
        "/execute",
        headers={"Authorization": "Bearer fixture-worker-token"},
        json={
            "workflow": "supplier_research",
            "payload": {"url": "https://supplier.example/product"},
            "context": {"dry_run": False, "idempotency_key": "research-1"},
        },
    )

    assert response.status_code == 403
    assert response.json() == {"detail": "browser_approval_required"}


def _commercial_features():
    from api.routes import commercial_intelligence
    from backend.identity.workspaces import WorkspaceAccess

    access = WorkspaceAccess("issuer", "subject", "workspace", "internal", "Workspace")
    return commercial_intelligence, "extract_evidence_features", lambda: commercial_intelligence.features_extract({}, access)


def _observability_traces():
    from api.routes import observability
    from backend.observability import exporters

    return exporters, "recent_traces_json", observability.observability_traces


def _operations_plan():
    from api.routes import operations

    return operations, "create_operating_plan_cycle", lambda: operations.create_plan({}, OPERATOR)


def _simulation_report():
    from api.routes import simulation
    from simulation import engine

    return engine.simulation_engine, "report", simulation.simulation_report


def _stack_recommend():
    from api.routes import stack
    from backend.stack_planner import planner

    return planner, "recommend_stack", lambda: stack.recommend(access=OPERATOR)


@pytest.mark.parametrize(
    "site",
    [_commercial_features, _observability_traces, _operations_plan, _simulation_report, _stack_recommend],
)
def test_sanitized_failures_are_logged_server_side(monkeypatch, caplog, site):
    target, attribute, call = site()
    monkeypatch.setattr(target, attribute, _fail)

    result = call()

    assert CANARY not in json.dumps(result)
    assert CANARY not in caplog.text
    assert any(record.name.startswith("api.routes.") for record in caplog.records)
    assert all(record.exc_info is None for record in caplog.records)


def test_rejected_evaluation_request_is_logged_server_side(caplog):
    from backend import api

    result = api.evaluation_product({"product": {CANARY: "invalid"}})

    assert CANARY not in json.dumps(result)
    assert CANARY not in caplog.text
    assert "evaluation_product_failed" in caplog.text
    assert all(record.exc_info is None for record in caplog.records)
