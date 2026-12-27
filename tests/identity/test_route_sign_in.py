"""Every route of the production app needs a signed-in operator unless it is listed in ``PUBLIC``."""
from __future__ import annotations

import re

import pytest
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from backend.api import app
from backend.identity.http import get_token_verifier, get_workspace_repository, require_principal
from backend.identity.principal import VerifiedPrincipal
from backend.identity.roles import CLIENT_VIEWER
from backend.identity.workspaces import WorkspaceAccess

ISSUER = "https://issuer.fixture"

# path -> why it may answer without sign-in
PUBLIC = {
    "/health": "liveness probe; configuration booleans only",
    "/ready": "readiness probe; configuration booleans only",
    "/metrics/prometheus": "metrics scrape inside the deployment network",
    "/webhooks/stripe": "the provider's signature is checked",
    "/webhooks/shopify": "the provider's signature is checked",
    "/integrations/webhooks/{source}": "the provider's signature is checked",
    "/s/{brand_id}": "public storefront page",
    "/s/{brand_id}/{product_id}": "public storefront page",
    "/s/{brand_id}/{product_id}/checkout": "public storefront page",
    "/api/setup/credentials/status": "setup before sign-in exists; booleans only",
    "/api/setup/instructions": "setup before sign-in exists; static text",
    "/api/setup/instructions/{service}": "setup before sign-in exists; static text",
    "/api/service-delivery/workbench": "answers 'unavailable' unless the server bound a workspace",
}


def _routes(routes, prefix=""):
    for route in routes:
        if isinstance(route, APIRoute):
            yield prefix + route.path, route
        elif hasattr(route, "original_router"):
            yield from _routes(route.original_router.routes, prefix + route.include_context.prefix)


def _needs_sign_in(dependant) -> bool:
    return any(d.call is require_principal or _needs_sign_in(d) for d in dependant.dependencies)


# Signed-in members of an internal workspace may call this with any role; the result is bound to their workspace.
ANY_MEMBER = ("POST", "/api/discovery/opportunity-discovery")

ROUTES = list(_routes(app.routes))
GATED = sorted({(method, path) for path, route in ROUTES if path not in PUBLIC for method in route.methods})


class Verifier:
    def verify(self, token: str) -> VerifiedPrincipal:
        return VerifiedPrincipal(ISSUER, token)


class Repository:
    def memberships_for(self, principal):
        return [WorkspaceAccess(ISSUER, principal.subject, "ws-a", "internal", "fixture", CLIENT_VIEWER)]


def test_only_the_listed_routes_are_public():
    assert len(ROUTES) > 300  # the walk above still finds the included routers
    assert {path for path, route in ROUTES if not _needs_sign_in(route.dependant)} == set(PUBLIC)


@pytest.mark.parametrize(("wired", "headers", "status"), [
    pytest.param(False, {}, 503, id="unconfigured"),
    pytest.param(True, {}, 401, id="anonymous"),
    pytest.param(True, {"Authorization": "Bearer viewer"}, 403, id="client-viewer"),
])
def test_gated_routes_refuse_everyone_but_an_operator(monkeypatch, wired, headers, status):
    monkeypatch.setenv("MARKETOS_EVENT_READ_RATE_LIMIT", "10000")
    for provider, fake in ((get_token_verifier, Verifier), (get_workspace_repository, Repository)):
        if wired:
            monkeypatch.setitem(app.dependency_overrides, provider, fake)
        else:
            monkeypatch.delitem(app.dependency_overrides, provider, raising=False)
    client = TestClient(app)

    answers = {
        (method, path): client.request(method, re.sub(r"{[^}]+}", "x", path), headers=headers).status_code
        for method, path in GATED
        if status != 403 or (method, path) != ANY_MEMBER
    }

    assert {route: answer for route, answer in answers.items() if answer != status} == {}
