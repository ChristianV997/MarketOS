"""Production ASGI routes; synthetic identity and temporary registries only."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.execution_cockpit.cockpit_models import (
    CockpitAction, CockpitApproval, CockpitCheckpoint, CockpitExecution, CockpitRunSummary,
)
from backend.execution_cockpit.cockpit_registry import CockpitRegistry
from backend.operations.operations_registry import OperationsRegistry
from backend.operations.task_models import OperatingPlan, OperatingTask
from backend.identity.http import get_token_verifier, get_workspace_repository
from backend.identity.roles import INTERNAL_OPERATOR
from .conftest import ALICE, BOB, OWNER_ALICE, OWNER_BOB
from .test_runtime_control_gates import FakeVerifier, VIEWER, OPERATOR_HEADERS, REFUSALS

READS = (
    "/actions", "/actions/own", "/approvals", "/executions", "/executions/e-own",
    "/executions/e-own/checkpoints", "/summaries", "/summaries/s-own",
)
WRITES = (
    "/tasks/t-own/resolve", "/plans/p-own/preview", "/plans/p-own/resolve",
    "/actions/own/approval", "/approvals/ap-own/decide", "/actions/own/execute",
    "/plans/p-own/execute",
)


@pytest.fixture
def mounted(monkeypatch, repo):
    from api.routes import execution_cockpit as routes
    from backend.api import app

    repo.create_workspace(OWNER_ALICE, "internal", "Own Synthetic")
    repo.create_workspace(OWNER_BOB, "internal", "Foreign Synthetic")
    repo.add_member(OWNER_ALICE, ALICE.issuer, ALICE.subject, INTERNAL_OPERATOR)
    repo.add_member(OWNER_ALICE, VIEWER.issuer, VIEWER.subject, "client_viewer")
    repo.add_member(OWNER_BOB, BOB.issuer, BOB.subject, INTERNAL_OPERATOR)
    monkeypatch.delitem(app.dependency_overrides, get_token_verifier, raising=False)
    monkeypatch.delitem(app.dependency_overrides, get_workspace_repository, raising=False)
    return app, routes, repo


def _wire(mounted, monkeypatch, wiring="wired"):
    app, _, repo = mounted
    if wiring in ("wired", "no_repository"):
        monkeypatch.setitem(app.dependency_overrides, get_token_verifier, lambda: FakeVerifier())
    if wiring in ("wired", "no_verifier"):
        monkeypatch.setitem(app.dependency_overrides, get_workspace_repository, lambda: repo)


def _stop(*args, **kwargs):
    pytest.fail("Forbidden registry or side effect was reached")


@pytest.mark.parametrize("method,path", [("GET", p) for p in READS] + [("POST", p) for p in WRITES])
@pytest.mark.parametrize("wiring,headers,status,code", REFUSALS)
def test_every_route_rejects_unverified_before_registry(mounted, monkeypatch, method, path, wiring, headers, status, code):
    app, routes, _ = mounted
    _wire(mounted, monkeypatch, wiring)
    monkeypatch.setattr(routes, "get_cockpit_registry", _stop)
    monkeypatch.setattr(routes, "get_operations_registry", _stop)
    response = TestClient(app).request(method, "/api/cockpit" + path, headers=headers)
    assert response.status_code == status
    assert response.json() == {"detail": {"code": code}}


@pytest.mark.parametrize("path", WRITES)
@pytest.mark.parametrize("dry_run", [True, False])
def test_even_verified_operator_cannot_mutate_or_forge_approval(mounted, monkeypatch, path, dry_run):
    app, routes, _ = mounted
    _wire(mounted, monkeypatch)
    monkeypatch.setattr(routes, "get_cockpit_registry", _stop)
    monkeypatch.setattr(routes, "get_operations_registry", _stop)
    result = TestClient(app).post("/api/cockpit" + path, headers=OPERATOR_HEADERS, json={
        "workspace_id": OWNER_BOB, "approver": "forged_actor", "approval_id": "ap-foreign",
        "decision": "approved", "require_approval": False, "dry_run": dry_run,
    })
    assert result.status_code == 403
    assert result.json() == {"detail": {"code": "cockpit_http_mutation_unavailable"}}


@pytest.mark.parametrize("path", ["/actions", "/approvals", "/executions", "/summaries"])
def test_foreign_query_rejected_before_registry(mounted, monkeypatch, path):
    app, routes, _ = mounted
    _wire(mounted, monkeypatch)
    monkeypatch.setattr(routes, "get_cockpit_registry", _stop)
    result = TestClient(app).get("/api/cockpit" + path, headers=OPERATOR_HEADERS, params={"workspace_id": OWNER_BOB})
    assert result.status_code == 403


@pytest.fixture
def seeded_cockpit(mounted, monkeypatch, tmp_path):
    app, routes, _ = mounted
    _wire(mounted, monkeypatch)
    registry = CockpitRegistry(tmp_path / "cockpit.json")
    operations = OperationsRegistry(tmp_path / "operations.json")
    for ws, tag in [(OWNER_ALICE, "own"), (OWNER_BOB, "foreign")]:
        plan = "p-" + tag
        task = "t-" + tag
        operations.register_plan(OperatingPlan(plan, ws, "fixture", "fixture"))
        operations.register_task(OperatingTask(task, ws, "fixture", "fixture", metadata={"plan_id": plan}))
        registry.register_action(CockpitAction(
            tag, ws, "run_workflow", "fixture", "opaque-canary", source_plan_id=plan,
            source_task_id=task, safe_payload={"workspace_id": ws, "workflow_id": "opaque-canary"},
        ))
        registry.register_approval(CockpitApproval("ap-" + tag, ws, tag, approver="opaque-canary"))
        registry.register_execution(CockpitExecution("e-" + tag, ws, tag, task, output_summary={"canary": "opaque-canary"}))
        registry.register_checkpoint(CockpitCheckpoint("c-" + tag, ws, "e-" + tag, tag, "final"))
        registry.register_summary(CockpitRunSummary("s-" + tag, ws, plan, ["e-" + tag]))
    # Local records with foreign or missing nested references must not be visible.
    registry.register_action(CockpitAction("bad-task", OWNER_ALICE, "run_workflow", "x", "x", source_task_id="t-foreign"))
    registry.register_action(CockpitAction("bad-plan", OWNER_ALICE, "run_workflow", "x", "x", source_plan_id="p-foreign"))
    registry.register_action(CockpitAction("bad-payload", OWNER_ALICE, "run_workflow", "x", "x", safe_payload={"workspace_id": OWNER_BOB}))
    registry.register_action(CockpitAction("bad-packet", OWNER_ALICE, "run_workflow", "x", "x", source_packet_id="missing"))
    registry.register_approval(CockpitApproval("ap-bad", OWNER_ALICE, "foreign"))
    registry.register_execution(CockpitExecution("e-bad", OWNER_ALICE, "foreign"))
    registry.register_checkpoint(CockpitCheckpoint("c-bad", OWNER_ALICE, "e-own", "foreign", "final"))
    registry.register_summary(CockpitRunSummary("s-bad", OWNER_ALICE, "p-own", ["e-foreign"]))
    monkeypatch.setattr(routes, "get_cockpit_registry", lambda: registry)
    monkeypatch.setattr(routes, "get_operations_registry", lambda: operations)
    for obj in (registry, operations):
        monkeypatch.setattr(obj, "save", _stop)
    return TestClient(app)


@pytest.mark.parametrize(("path", "key", "id_field", "expected"), [
    ("/actions", "actions", "action_id", "own"),
    ("/approvals", "approvals", "approval_id", "ap-own"),
    ("/executions", "executions", "execution_id", "e-own"),
    ("/summaries", "summaries", "summary_id", "s-own"),
    ("/executions/e-own/checkpoints", "checkpoints", "checkpoint_id", "c-own"),
])
def test_verified_lists_filter_and_minimize_nested_content(seeded_cockpit, path, key, id_field, expected):
    result = seeded_cockpit.get("/api/cockpit" + path, headers=OPERATOR_HEADERS)
    assert result.status_code == 200
    assert [item[id_field] for item in result.json()[key]] == [expected]
    assert "opaque-canary" not in result.text and OWNER_BOB not in result.text


@pytest.mark.parametrize(("path", "field", "value"), [
    ("/actions/foreign", "action_id", "foreign"), ("/actions/missing", "action_id", "missing"),
    ("/actions/bad-plan", "action_id", "bad-plan"), ("/actions/bad-task", "action_id", "bad-task"),
    ("/actions/bad-payload", "action_id", "bad-payload"), ("/actions/bad-packet", "action_id", "bad-packet"),
    ("/executions/e-foreign", "execution_id", "e-foreign"), ("/executions/e-bad", "execution_id", "e-bad"),
    ("/executions/e-foreign/checkpoints", "execution_id", "e-foreign"),
    ("/summaries/s-bad", "summary_id", "s-bad"), ("/summaries/s-foreign", "summary_id", "s-foreign"),
])
def test_foreign_missing_and_broken_objects_same_response(seeded_cockpit, path, field, value):
    result = seeded_cockpit.get("/api/cockpit" + path, headers=OPERATOR_HEADERS)
    assert result.status_code == 200
    assert result.json() == {"status": "not_found", field: value}


@pytest.mark.parametrize("path", ["/actions/own", "/executions/e-own", "/summaries/s-own"])
def test_authorized_single_record_read(seeded_cockpit, path):
    result = seeded_cockpit.get("/api/cockpit" + path, headers=OPERATOR_HEADERS)
    assert result.status_code == 200
    assert result.json()["workspace_id"] == OWNER_ALICE
    assert "opaque-canary" not in result.text


def test_malformed_or_miskeyed_record_not_found(mounted, monkeypatch):
    from types import SimpleNamespace
    app, routes, _ = mounted
    _wire(mounted, monkeypatch)

    class MalformedRegistry:
        def get_action(self, action_id):
            if action_id == "malformed":
                return SimpleNamespace(action_id=action_id)
            return CockpitAction("wrong-key", OWNER_ALICE, "run_workflow", "fixture", "fixture")

    monkeypatch.setattr(routes, "get_cockpit_registry", MalformedRegistry)
    for action_id in ("malformed", "miskeyed"):
        result = TestClient(app).get("/api/cockpit/actions/" + action_id, headers=OPERATOR_HEADERS)
        assert result.status_code == 200
        assert result.json() == {"status": "not_found", "action_id": action_id}
