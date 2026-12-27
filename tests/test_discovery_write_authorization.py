"""Discovery write gates: synthetic identities and in-memory downstream effects only."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from backend.discovery.opportunity_pipeline import Opportunity
from backend.identity.errors import IdentityError
from backend.identity.http import get_token_verifier, get_workspace_repository
from backend.identity.principal import VerifiedPrincipal
from backend.identity.repository import OWNER_TYPE
from backend.identity.roles import CLIENT_VIEWER, INTERNAL_OPERATOR, INTELLIGENCE_RUN
from backend.identity.workspaces import WorkspaceAccess

OWNER = "ws-owner"
OTHER = "ws-other"
ISSUER = "https://identity.test"
OPERATOR = VerifiedPrincipal(ISSUER, "operator")
VIEWER = VerifiedPrincipal(ISSUER, "viewer")
HEADERS = {"Authorization": "Bearer operator-token"}

ROUTES = [
    pytest.param("/api/discovery/opportunities/owned/transition", {"to_stage": "evidence_requested"}, id="transition"),
    pytest.param("/api/discovery/validation-sprints", {"opportunity_ids": ["owned"]}, id="sprint"),
    pytest.param("/api/discovery/opportunities/owned/validation-sprint", {}, id="opportunity-sprint"),
]


class FakeVerifier:
    def verify(self, token):
        principals = {"operator-token": OPERATOR, "viewer-token": VIEWER}
        if token not in principals:
            raise IdentityError()
        return principals[token]


class FakeRepository:
    def memberships_for(self, principal):
        roles = {OPERATOR: INTERNAL_OPERATOR, VIEWER: CLIENT_VIEWER}
        if principal not in roles:
            return []
        return [WorkspaceAccess(principal.issuer, principal.subject, OWNER, OWNER_TYPE, "Owner", roles[principal])]


@pytest.fixture
def app(monkeypatch):
    from backend.api import app

    monkeypatch.delitem(app.dependency_overrides, get_token_verifier, raising=False)
    monkeypatch.delitem(app.dependency_overrides, get_workspace_repository, raising=False)
    return app


def wire(app, monkeypatch, *, verifier=True, repository=True):
    if verifier:
        monkeypatch.setitem(app.dependency_overrides, get_token_verifier, lambda: FakeVerifier())
    if repository:
        monkeypatch.setitem(app.dependency_overrides, get_workspace_repository, lambda: FakeRepository())


@pytest.fixture
def effects(monkeypatch):
    import api.routes.discovery as routes

    calls = []
    items = {
        key: Opportunity(key, workspace, "product", key, "category")
        for key, workspace in (("owned", OWNER), ("foreign", OTHER))
    }

    class Registry:
        def get_opportunity(self, key):
            return items.get(key)

        def update_opportunity(self, item):
            calls.append(("update", item))

        def register_transition(self, transition):
            calls.append(("transition", transition))

    def gates(opportunity_id, access):
        calls.append(("gates", opportunity_id))
        return {"gates": {}}

    def sprint(*args, **kwargs):
        calls.append(("sprint", args, kwargs))
        return {"status": "completed"}

    monkeypatch.setattr(routes, "get_opportunity_registry", lambda: Registry())
    monkeypatch.setattr(routes, "opportunity_gates", gates)
    monkeypatch.setattr(routes, "run_validation_sprint", sprint)
    return calls, items


@pytest.mark.parametrize("path,body", ROUTES)
@pytest.mark.parametrize("mode,status", [("anonymous", 401), ("invalid", 401), ("no-verifier", 503),
                                         ("no-repository", 503), ("viewer", 403)])
def test_identity_and_permission_fail_closed(app, monkeypatch, effects, path, body, mode, status):
    wire(app, monkeypatch, verifier=mode != "no-verifier", repository=mode != "no-repository")
    headers = {"anonymous": {}, "invalid": {"Authorization": "Bearer invalid"},
               "viewer": {"Authorization": "Bearer viewer-token"}}.get(mode, HEADERS)
    response = TestClient(app).post(path, json=body, headers=headers)
    assert response.status_code == status
    assert effects[0] == []


@pytest.mark.parametrize("path,body", ROUTES)
@pytest.mark.parametrize("selector", ["body", "query", "nested", "matching"])
def test_selectors_are_rejected(app, monkeypatch, effects, path, body, selector):
    wire(app, monkeypatch)
    params = {}
    if selector == "query":
        params = {"workspace_id": OTHER}
    elif selector == "nested":
        body = {**body, "metadata": [{"Workspace-ID": OTHER}]}
    else:
        body = {**body, "workspace_id": OWNER if selector == "matching" else OTHER}
    response = TestClient(app).post(path, json=body, params=params, headers=HEADERS)
    assert response.status_code == 422
    assert effects[0] == []


@pytest.mark.parametrize("path,body", [
    ("/api/discovery/opportunities/foreign/transition", {"to_stage": "evidence_requested"}),
    ("/api/discovery/validation-sprints", {"opportunity_ids": ["owned", "foreign"]}),
    ("/api/discovery/opportunities/foreign/validation-sprint", {}),
    ("/api/discovery/opportunities/missing/transition", {"to_stage": "evidence_requested"}),
    ("/api/discovery/validation-sprints", {"opportunity_ids": ["missing"]}),
    ("/api/discovery/opportunities/missing/validation-sprint", {}),
])
def test_foreign_and_missing_targets_are_not_found_before_effects(app, monkeypatch, effects, path, body):
    wire(app, monkeypatch)
    response = TestClient(app).post(path, json=body, headers=HEADERS)
    assert response.status_code == 404
    assert response.json() == {"detail": {"code": "opportunity_not_found"}}
    assert effects[0] == []
    assert all(item.stage == "discovered" for item in effects[1].values())


@pytest.mark.parametrize("path,body", ROUTES)
def test_operator_uses_verified_workspace_and_intelligence_permission(app, monkeypatch, effects, path, body):
    import backend.identity.http as identity_http

    wire(app, monkeypatch)
    permissions = []
    original = identity_http.role_grants

    def grants(role, permission):
        permissions.append(permission)
        return original(role, permission)

    monkeypatch.setattr(identity_http, "role_grants", grants)
    response = TestClient(app).post(path, json=body, headers=HEADERS)
    assert response.status_code == 200
    assert permissions == [INTELLIGENCE_RUN]
    calls, items = effects
    if path.endswith("/transition"):
        assert [call[0] for call in calls] == ["gates", "update", "transition"]
        assert calls[0][1] == "owned"
        assert calls[1][1] is items["owned"]
        assert calls[2][1].workspace_id == OWNER
        assert calls[2][1].opportunity_id == "owned"
        assert items["owned"].stage == "evidence_requested"
    else:
        assert len(calls) == 1 and calls[0][0] == "sprint"
        assert calls[0][1][:2] == (OWNER, ["owned"])
        if path.endswith("/validation-sprint"):
            assert calls[0][2] == {"apply_transitions": True}


def test_default_sprint_pool_is_scoped_to_verified_workspace(app, monkeypatch, effects):
    wire(app, monkeypatch)
    response = TestClient(app).post("/api/discovery/validation-sprints", json={"apply_transitions": False}, headers=HEADERS)
    assert response.status_code == 200
    calls, _ = effects
    assert len(calls) == 1 and calls[0][0] == "sprint"
    assert calls[0][1][0:2] == (OWNER, None)
    assert calls[0][1][5] is False
