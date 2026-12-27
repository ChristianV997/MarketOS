import json
import shutil
import sqlite3
import subprocess
from contextlib import closing
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from api.routes import consulting_research as route
from api.routes.research import router as research_router
from backend.identity.http import get_token_verifier, get_workspace_repository
from backend.identity.principal import ClerkSessionTokenVerifier
from backend.identity.repository import OWNER_TYPE
from backend.identity.roles import CLIENT_VIEWER, INTERNAL_OPERATOR

URL = "/api/consulting-research/report"
BODY = {"request_version": "consulting-live-research-request-v1", "query": "portable blender",
        "candidate_id": None, "category": None, "language": "es", "geography": "MX", "buyer_context": None}
AUTH = {"Authorization": "Bearer operator"}


ISSUER = "https://identity.test"
PARTY = "https://marketos.test"


def fixture_claims(token):
    """Synthetic claim source only; no real signing keys or session tokens."""
    return {"iss": ISSUER, "sub": token, "exp": 10 if token == "expired" else 200,
            "azp": "https://other.test" if token == "wrong-party" else PARTY}


@pytest.fixture
def setup(tmp_path, monkeypatch, repo):
    app = FastAPI()
    app.include_router(research_router)
    verifier = ClerkSessionTokenVerifier(
        fixture_claims, issuer=ISSUER, authorized_parties=[PARTY], clock=lambda: 100,
    )
    repo.create_workspace("workspace-operator-1", OWNER_TYPE, "Owner")
    repo.create_workspace("workspace-operator-2", OWNER_TYPE, "Other")
    repo.add_member("workspace-operator-1", ISSUER, "operator", INTERNAL_OPERATOR)
    repo.add_member("workspace-operator-1", ISSUER, "viewer", CLIENT_VIEWER)
    repo.add_member("workspace-operator-2", ISSUER, "other", INTERNAL_OPERATOR)
    app.dependency_overrides[get_token_verifier] = lambda: verifier
    app.dependency_overrides[get_workspace_repository] = lambda: repo
    monkeypatch.setattr(route, "ARTIFACTS", tmp_path)
    path = tmp_path / "snapshot.json"
    fixture = Path(__file__).parents[1] / "fixtures/market_research/manifest_inline.json"
    data = json.loads(fixture.read_bytes())
    data["as_of"] = "2000-01-02"
    data["marketplace_report"]["candidates"][0]["observed_at"] = "2000-01-01"
    path.write_text(json.dumps(data))
    monkeypatch.setenv("MARKETOS_CONSULTING_RESEARCH_MANIFEST", str(path))
    return TestClient(app), path


def test_owner_rebuilds_canonical_report(setup):
    client, _ = setup
    response = client.post(URL, headers=AUTH, json=BODY)
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    report = response.json()
    assert report["report_version"] == "market-research-service-v1"
    assert report["workspace_id"] == "workspace-operator-1"
    assert report["candidate_id"] == "cand-1"
    assert report["read_only"] and not report["network_calls"] and not report["mutated"]
    assert any(row["status"] == "stale" for row in report["evidence_matrix"])


def test_frontend_request_and_response_round_trip(setup, monkeypatch):
    """Exercise the actual TS transport and application without starting background workers."""
    node = shutil.which("node")
    if not node:
        pytest.skip("Node required for TypeScript contract check")
    version = subprocess.check_output([node, "--version"], text=True, timeout=10)
    if tuple(map(int, version.strip().lstrip("v").split(".")[:2])) < (22, 6):
        pytest.skip("TypeScript stripping requires Node 22.6+")
    root = Path(__file__).parents[2] / "frontend/src/features/consulting-research-surface"

    def run(script, payload=None):
        return subprocess.run(
            [node, "--experimental-strip-types", "--input-type=module", "-e", script],
            input=json.dumps(payload), cwd=root, text=True, capture_output=True,
            timeout=20, check=True,
        ).stdout

    request = json.loads(run("""
        import {buildLiveResearchRequest} from './contracts/liveResearchReport.ts';
        import {fetchLiveResearchReport} from './lib/liveResearchReportApi.ts';
        await fetchLiveResearchReport({
          request: buildLiveResearchRequest({query:' portable blender ', geography:'MX', language:'es'}),
          session: {getAccessToken: async () => 'operator'},
          fetchImpl: async (url, init) => {
            console.log(JSON.stringify({url, method:init.method, headers:init.headers, body:init.body}));
            return new Response('{}');
          }
        });
    """))
    assert request["url"] == URL
    from backend.api import app as production_app

    client, _ = setup
    # Keep the real router and middleware. Only the deployment dependencies are
    # test doubles; TestClient without a context manager skips the app lifespan.
    for dependency, override in client.app.dependency_overrides.items():
        monkeypatch.setitem(production_app.dependency_overrides, dependency, override)
    application = TestClient(production_app)
    assert application.post(URL, json=BODY).status_code == 401
    response = application.request(request["method"], URL, headers=request["headers"], content=request["body"])
    assert response.status_code == 200
    label = run("""
        import {readFileSync} from 'node:fs';
        import {adaptLiveResearchResponse} from './lib/adaptLiveResearchResponse.ts';
        const result = adaptLiveResearchResponse(JSON.parse(readFileSync(0, 'utf8')));
        if (!result.ok) throw new Error(result.reason);
        console.log(result.evidenceLabel);
    """, response.json())
    assert label.strip() == "partial"


@pytest.mark.parametrize("patch,status", [
    ({"workspace_id": "workspace-operator-1"}, 422), ({"query": ""}, 422),
    ({"marketplace_report": {}}, 422), ({"query": "different"}, 404),
    ({"candidate_id": "other"}, 404), ({"geography": "US"}, 404),
])
def test_exact_lookup_only(setup, patch, status):
    client, _ = setup
    assert client.post(URL, headers=AUTH, json={**BODY, **patch}).status_code == status


def test_denied_before_lookup(setup, monkeypatch):
    client, _ = setup
    monkeypatch.setattr(route, "resolve_snapshot", lambda *args, **kw: pytest.fail("unexpected read"))
    assert client.post(URL, json=BODY).status_code == 401
    assert client.post(URL, headers={"Authorization": "Bearer viewer"}, json=BODY).status_code == 403
    assert client.post(URL + "?workspace_id=x", headers=AUTH, json=BODY).status_code == 422
    client.app.dependency_overrides.clear()
    assert client.post(URL, headers=AUTH, json=BODY).status_code == 503


def test_membership_rechecked_between_requests(setup, db_path):
    client, _ = setup
    assert client.post(URL, headers=AUTH, json=BODY).status_code == 200
    with closing(sqlite3.connect(db_path)) as conn:
        conn.execute("UPDATE workspace_members SET role = ? WHERE subject = ?", (CLIENT_VIEWER, "operator"))
        conn.commit()
        assert client.post(URL, headers=AUTH, json=BODY).status_code == 403
        conn.execute("DELETE FROM workspace_members WHERE subject = ?", ("operator",))
        conn.commit()
        assert client.post(URL, headers=AUTH, json=BODY).status_code == 403


@pytest.mark.parametrize("subject,status", [
    ("other", 404), ("unregistered", 403), ("expired", 401), ("wrong-party", 401),
])
def test_workspace_and_claim_boundaries(setup, subject, status):
    client, _ = setup
    response = client.post(URL, headers={"Authorization": f"Bearer {subject}"}, json=BODY)
    assert response.status_code == status
    assert "workspace-operator-1" not in response.text


@pytest.mark.parametrize("mode,status", [
    ("foreign", 404), ("fixture", 503), ("missing", 503), ("duplicate", 503),
    ("oversize", 503), ("nested_live", 503), ("outside", 503), ("ambiguous", 503),
])
def test_bad_manifest_never_substitutes_demo(setup, mode, status, monkeypatch):
    client, path = setup
    data = json.loads(path.read_text())
    if mode == "foreign":
        data["workspace_id"] = "other"
    if mode == "fixture":
        data["supplier_report"]["evidence_mode"] = "fixture"
    if mode == "nested_live":
        data["supplier_report"]["candidates"][0]["is_live"] = True
    if mode == "ambiguous":
        data["supplier_report"]["candidates"] *= 2
    path.write_text(json.dumps(data))
    if mode == "oversize":
        path.write_bytes(b" " * route.MAX_BYTES + path.read_bytes())
    if mode == "outside":
        monkeypatch.setattr(route, "ARTIFACTS", path.parent / "other")
    if mode == "missing":
        path.unlink()
    if mode == "duplicate":
        path.write_text('{"query":"hidden","query":"second"}')
    response = client.post(URL, headers=AUTH, json=BODY)
    assert response.status_code == status
    assert response.json() == {"detail": "report_unavailable"}
