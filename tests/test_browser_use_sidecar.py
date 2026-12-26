from fastapi.testclient import TestClient
import pytest

from backend.sidecars import browser_use_api


def test_browser_use_sidecar_rejects_unauthenticated_execution(monkeypatch):
    monkeypatch.setenv("BROWSER_USE_WORKER_TOKEN", "worker-secret")
    client = TestClient(browser_use_api.app)
    response = client.post("/execute", json={"workflow": "supplier_research"})
    assert response.status_code == 401


def test_browser_use_sidecar_handles_dry_run_without_launching_browser(monkeypatch):
    monkeypatch.setenv("BROWSER_USE_WORKER_TOKEN", "worker-secret")
    client = TestClient(browser_use_api.app)
    response = client.post(
        "/execute",
        headers={"Authorization": "Bearer worker-secret"},
        json={"workflow": "supplier_research", "payload": {"query": "travel mug"}, "context": {"dry_run": True}},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "planned"


def test_browser_use_sidecar_requires_approved_context_for_live_work(monkeypatch):
    monkeypatch.setenv("BROWSER_USE_WORKER_TOKEN", "worker-secret")
    monkeypatch.setenv("BROWSER_USE_ALLOWED_DOMAINS", "supplier.example")
    client = TestClient(browser_use_api.app)
    response = client.post(
        "/execute",
        headers={"Authorization": "Bearer worker-secret"},
        json={
            "workflow": "supplier_research",
            "payload": {"url": "https://supplier.example/product"},
            "context": {"dry_run": False, "idempotency_key": "research-1"},
        },
    )
    assert response.status_code == 403
    assert "approval" in response.json()["detail"]



def test_browser_use_sidecar_blocks_caller_asserted_approval_before_runner(monkeypatch):
    monkeypatch.setenv("BROWSER_USE_WORKER_TOKEN", "fixture-worker-token")
    monkeypatch.setenv("BROWSER_USE_ALLOWED_DOMAINS", "supplier.example")

    def forbidden_worker():
        raise AssertionError("HTTP live request reached browser worker construction")

    monkeypatch.setattr(browser_use_api, "_new_worker", forbidden_worker)
    response = TestClient(browser_use_api.app).post(
        "/execute",
        headers={"Authorization": "Bearer fixture-worker-token"},
        json={
            "workflow": "supplier_research",
            "payload": {"url": "https://supplier.example/product"},
            "context": {
                "workspace_id": "unverified-workspace",
                "dry_run": False,
                "approval_state": "approved",
                "idempotency_key": "caller-key",
            },
        },
    )
    assert response.status_code == 403
    assert "approval" in response.json()["detail"]


@pytest.mark.parametrize(
    ("error_type", "status", "detail"),
    [
        (PermissionError, 403, "browser_permission_denied"),
        (ValueError, 400, "browser_invalid_request"),
        (RuntimeError, 503, "browser_unavailable"),
    ],
)
def test_browser_use_sidecar_returns_only_safe_error_codes(monkeypatch, error_type, status, detail):
    monkeypatch.setenv("BROWSER_USE_WORKER_TOKEN", "fixture-worker-token")

    class FailingWorker:
        async def execute(self, *args, **kwargs):
            raise error_type("sensitive fixture diagnostic")

    monkeypatch.setattr(browser_use_api, "_new_worker", FailingWorker)
    response = TestClient(browser_use_api.app).post(
        "/execute",
        headers={"Authorization": "Bearer fixture-worker-token"},
        json={"workflow": "supplier_research", "context": {"dry_run": True}},
    )
    assert response.status_code == status
    assert response.json() == {"detail": detail}
