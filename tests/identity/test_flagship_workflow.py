"""Verified operator -> workspace -> stored evidence -> review -> proposal draft, through the real application.

All evidence is synthetic. The store runs on SQLite and PostgreSQL; the sign-in verifier is a test double.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import api.routes.owner_reports as owner_reports
import backend.core.persistence as persistence
import backend.organization.report_registry as reports
import backend.workspaces.registry as workspaces
from backend.api import app
from backend.contracts.events import Event
from backend.identity.errors import IdentityError
from backend.identity.http import get_token_verifier, get_workspace_repository
from backend.identity.principal import VerifiedPrincipal
from backend.identity.roles import CLIENT_VIEWER, INTERNAL_OPERATOR
from backend.organization.commercial_report import CommercialReport
from services.market_research.evidence_store import ResearchSubject, get_market_evidence_store
from tests.identity.conftest import ALICE, BOB, ISSUER
from tests.identity.test_market_evidence import SUBJECT, manual, store  # noqa: F401
from tests.postgres_server import postgres_dsn, postgres_server  # noqa: F401

REVIEW = "/api/consulting-research/opportunity"
PROPOSAL = "/api/consulting-research/proposal-draft"
PORTFOLIO = "/api/owner-research/portfolio"
PERFORMANCE = "/api/owner/performance"
A = {"Authorization": f"Bearer {ALICE.subject}"}
B = {"Authorization": f"Bearer {BOB.subject}"}
VIEWER = {"Authorization": "Bearer viewer"}
CLIENT = {**A, "X-MarketOS-Workspace": "ws_client"}
NOW = datetime.now(timezone.utc)


class Verifier:
    def verify(self, token):
        if token == "expired":
            raise IdentityError()
        return VerifiedPrincipal(ISSUER, token)


@pytest.fixture
def client(store, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setattr(persistence, "STATE_DIR", str(tmp_path / "state"))
    monkeypatch.setattr(workspaces, "_registry", workspaces.WorkspaceRegistry(str(tmp_path / "workspaces.json")))
    monkeypatch.setattr(reports, "_singleton", reports.ReportRegistry(str(tmp_path / "reports.json")))
    monkeypatch.setattr(owner_reports, "ARTIFACTS", tmp_path.resolve())
    monkeypatch.delenv("MARKETOS_EVENT_READ_JSONL_PATH", raising=False)
    store.add_member("ws_a", ISSUER, "viewer", CLIENT_VIEWER)
    store.add_member("ws_client", ISSUER, "viewer", CLIENT_VIEWER)
    store.add_member("ws_client", ISSUER, ALICE.subject, INTERNAL_OPERATOR)
    for dependency, value in ((get_token_verifier, Verifier()), (get_workspace_repository, store),
                              (get_market_evidence_store, store)):
        monkeypatch.setitem(app.dependency_overrides, dependency, lambda value=value: value)
    store.record("ws_a", SUBJECT, {"marketplace_report": manual(observed=NOW.date().isoformat())}, now=NOW)
    return TestClient(app)


def review_body(**extra):
    return {"request_version": "stored-opportunity-review-request-v1", "query": "portable blender", **extra}


def proposal_body(**extra):
    return {
        "request_version": "consulting-proposal-draft-request-v1", "client_id": "client-alpha",
        "client_objective": "Assess a product opportunity before choosing a validation path.", "geography": "Mexico",
        "language": "es-MX", "scope": "Product research and evidence-gap review.", "offering_kind": "product",
        "selected_offer_ids": ["diagnostic-audit"], "selected_deliverables": ["product_research"], **extra}


@pytest.mark.parametrize("method,url,body", [
    ("POST", REVIEW, review_body()), ("POST", PROPOSAL, proposal_body()),
    ("GET", PORTFOLIO, None), ("GET", PERFORMANCE, None)])
def test_only_a_verified_operator_gets_in(client, monkeypatch, method, url, body):
    assert client.request(method, url, json=body).status_code == 401
    assert client.request(method, url, json=body, headers={"Authorization": "Bearer expired"}).status_code == 401
    assert client.request(method, url, json=body, headers=VIEWER).status_code == 403
    monkeypatch.delitem(app.dependency_overrides, get_token_verifier)
    assert client.request(method, url, json=body, headers=A).status_code == 503


def test_stored_evidence_becomes_a_review_that_nobody_has_approved(client):
    first = client.post(REVIEW, headers=A, json=review_body())
    assert first.status_code == 200, first.text
    assert first.headers["cache-control"] == "no-store"
    review = first.json()
    assert review["workspace_id"] == "ws_a" and review["evidence_source"] == "market_evidence_store"
    assert [(v["pillar"], v["version"]) for v in review["evidence_versions"]] == [("marketplace_report", 1)]
    found = review["operator_view"]["opportunities"][0]
    assert found["candidate_id"] == "cand-1" and found["readiness"] != "ready"
    assert found["economics"]["missing_inputs"], "unknown costs stay named, never zero"
    assert review["review"] == {"status": "requires_review", "human_approved": False}
    assert review["client_view"]["status"] == "requires_review"
    assert client.post(REVIEW, headers=A, json=review_body()).json() == review, "a repeat gives the same review"


def test_the_operators_costs_reach_the_economics(client):
    plain = client.post(REVIEW, headers=A, json=review_body()).json()
    priced = client.post(REVIEW, headers=A, json=review_body(
        economics={"currency": "USD", "price": "40", "product_cost": "9"}))
    assert priced.status_code == 200, priced.text
    before, after = (set(item["operator_view"]["opportunities"][0]["economics"]["missing_inputs"])
                     for item in (plain, priced.json()))
    assert after < before


def test_the_operators_own_costs_never_look_like_stored_evidence(client):
    claim = {"currency": "USD", "source": "marketplace", "evidence_state": "observed", "provenance": "verified",
             "evidence_ref": {"evidence_id": "marketplace-v1"}}
    economics = {"currency": "USD", "price": {"amount": 777, **claim}, "product_cost": "9",
                 "assumptions": {"supplier_shipping": {"amount": 2, **claim}, "cac": "4"}}
    response = client.post(REVIEW, headers=A, json=review_body(economics=economics))
    assert response.status_code == 200, response.text
    review = response.json()
    owner, theirs = review["operator_view"]["opportunities"][0], review["client_view"]["report"]["candidates"][0]
    for view in (owner["economics"], theirs["economics"]):
        for scenario in view["scenarios"].values():
            for name in ("net_sales", "product_cost", "supplier_shipping", "cac"):
                assert (scenario[name]["evidence_state"], scenario[name]["evidence_ref"]) == ("assumed", None), name
        shipping = view["assumptions"]["supplier_shipping"]
        assert shipping == {"amount": 2, "currency": "USD", "source": "operator", "provenance": "assumed",
                            "evidence_state": "assumed"}
        assert "verified" not in json.dumps(view) and "marketplace-v1" not in json.dumps(view)
    assert owner["economics"]["scenarios"]["base"]["net_sales"]["amount"] == "777"
    # The stored evidence itself keeps its own label.
    assert [(e["evidence_id"], e["evidence_class"]) for e in owner["evidence"]] == [("marketplace-v1", "manual")]


@pytest.mark.parametrize("overrides", [
    "x", ["base"], {"base": "x"}, {"base": [1]}, {"downside": {"price_factor": "lots"}}, {"downside": {"cac_factor": None}},
    {"upside": {"price_factor": "1e999999"}}, {"upside": {"return_delta": {"a": 1}}}])
def test_malformed_scenario_overrides_are_the_callers_mistake(client, overrides):
    economics = {"price": "40", "product_cost": "9", "assumptions": {"supplier_shipping": "2"}, "scenario_overrides": overrides}
    response = client.post(REVIEW, headers=A, json=review_body(economics=economics))
    assert (response.status_code, response.json()) == (
        422, {"detail": {"code": "review_rejected", "reason": "invalid_scenario_overrides"}})


def test_valid_scenario_overrides_still_apply(client):
    economics = {"price": "40", "product_cost": "9", "assumptions": {"supplier_shipping": "2"},
                 "scenario_overrides": {"downside": {"price_factor": "0.5"}}}
    review = client.post(REVIEW, headers=A, json=review_body(economics=economics)).json()
    scenarios = review["operator_view"]["opportunities"][0]["economics"]["scenarios"]
    assert scenarios["worst"]["net_sales"]["amount"] == "20.0" and scenarios["base"]["net_sales"]["amount"] == "40"


@pytest.mark.parametrize("extra", [
    {"workspace_id": "ws_a"}, {"marketplace_report": manual()}, {"economics": [1]}, {"query": ""},
    {"economics": {"price": "\ud800"}},
    {"request_version": "other"}])
def test_a_review_request_cannot_carry_evidence_or_a_workspace(client, extra):
    # json.dumps, because the test client can't send a lone surrogate unescaped
    body = json.dumps(review_body(**extra))
    assert client.post(REVIEW, headers={**A, "Content-Type": "application/json"}, content=body).status_code == 422


def test_another_workspaces_evidence_looks_like_no_evidence(client):
    theirs = client.post(REVIEW, headers=B, json=review_body())
    unknown = client.post(REVIEW, headers=B, json=review_body(query="nothing here"))
    assert (theirs.status_code, theirs.json()) == (unknown.status_code, unknown.json()) == (404, {"detail": "review_unavailable"})


def test_a_tampered_evidence_row_is_not_reviewed(client, store):  # noqa: F811
    store._run(lambda cursor: cursor.execute("UPDATE market_evidence SET body = '{}'"), write=True)
    assert client.post(REVIEW, headers=A, json=review_body()).status_code == 503


def test_proposal_draft_carries_the_research_gaps_and_no_approval(client):
    response = client.post(PROPOSAL, headers=CLIENT, json=proposal_body(research={"query": "portable blender"}))
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["draft"]["status"] == "blocked" and "research_not_ready" in body["research"]["open_items"]
    assert body["draft"]["authority"]["human_approved"] is False
    assert not any(body["draft"]["authority"].values())
    assert body["review"] == {"status": "requires_review", "human_approved": False}
    assert "ws_a" not in json.dumps(body["draft"]), "the operator's own workspace never reaches the client's draft"


def form_body():
    """The exact request the operator page sends; its own test asserts the page produces this file."""
    path = Path(__file__).parents[2] / "frontend/tests/fixtures/proposal-draft-request.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_operator_pages_proposal_request_is_accepted(client):
    response = client.post(PROPOSAL, headers=CLIENT, json=form_body())
    assert response.status_code == 200, response.text
    assert response.json()["draft"]["workspace_id"] == "ws_client"
    assert response.json()["research"]["candidate_id"] == "cand-1"


@pytest.mark.parametrize("change,reason", [
    ({"client_id": ""}, "invalid_client_id"), ({"client_objective": ""}, "invalid_client_objective"),
    ({"geography": None}, "invalid_geography"), ({"language": None}, "invalid_language"),
    ({"scope": None}, "invalid_scope"), ({"selected_offer_ids": []}, "invalid_selected_offer"),
    ({"selected_offer_ids": ["other"]}, "invalid_selected_offer"), ({"pricing_currency": None}, "invalid_pricing_currency")])
def test_the_fields_the_operator_page_requires_are_the_ones_the_route_refuses_without(client, change, reason):
    response = client.post(PROPOSAL, headers=CLIENT, json={**form_body(), **change})
    assert (response.status_code, response.json()["detail"]["reason"]) == (422, reason)


def test_proposal_needs_the_operators_own_client_workspace(client, store):  # noqa: F811
    assert client.post(PROPOSAL, headers={**A, "X-MarketOS-Workspace": "ws_a"}, json=proposal_body()).status_code == 403
    assert client.post(PROPOSAL, headers={**B, "X-MarketOS-Workspace": "ws_client"}, json=proposal_body()).status_code == 403
    assert client.post(PROPOSAL, headers=CLIENT, json=proposal_body(workspace_id="ws_b")).status_code == 403


@pytest.mark.parametrize("extra", [
    {"human_approved": True}, {"evidence": [{"evidence_id": "e", "evidence_class": "live"}]},
    {"evidence": [{"evidence_id": "e", "evidence_class": ["manual"]}]},
    {"evidence": [{"evidence_id": "e", "evidence_class": "manual", "authoritative": True}]}, {"economics": "x"}])
def test_a_proposal_request_cannot_claim_approval_or_live_evidence(client, extra):
    assert client.post(PROPOSAL, headers=CLIENT, json=proposal_body(**extra)).status_code == 422


def test_a_foreign_component_report_is_refused_like_an_unknown_one(client):
    reports.get_report_registry().register(CommercialReport(
        report_id="report-b", workspace_id="ws_b", proposal_id="p", experiment_id="e", service_name="product_research",
        title="t", summary="s", status="completed", created_at=0.0))
    foreign, unknown = (client.post(PROPOSAL, headers=CLIENT, json=proposal_body(linked_component_report_ids=[item]))
                        for item in ("report-b", "report-none"))
    assert foreign.status_code == unknown.status_code == 422 and foreign.json() == unknown.json()


def test_portfolio_lists_only_this_workspaces_candidates(client, store):  # noqa: F811
    old = NOW - timedelta(days=9)
    store.record("ws_a", ResearchSubject("cand-old", "expired idea"), {"supplier_report": {"evidence_mode": "manual"}},
                 now=old, expires_at=old + timedelta(days=1))
    store.record("ws_b", ResearchSubject("cand-b", "their idea"), {"supplier_report": {"evidence_mode": "manual"}}, now=NOW)
    body = client.get(PORTFOLIO, headers=A, params={"workspace_id": "ws_a"}).json()
    assert {item["candidate_id"]: item["status"] for item in body["items"]} == {"cand-1": "active", "cand-old": "inactive"}
    assert body["schema_version"] == "owner-research-portfolio-v1" and body["evidence_mode"] == "manual"
    assert body["read_only"] is True and body["mutated"] is False and "draft_research" not in body and body["generated_at"] is None
    assert client.get(PORTFOLIO, headers=A, params={"workspace_id": "ws_b"}).status_code == 403


def order(event_id, workspace_id, amount):
    return Event(event_id, workspace_id, "workflow", event_id, "AdSpendObserved", 1, NOW.timestamp(), source="x",
                 payload={"workspace_id": workspace_id, "amount": amount, "currency": "USD", "evidence_class": "manual"})


def test_performance_reads_only_this_workspaces_events(client, tmp_path, monkeypatch):
    path = tmp_path / "events.jsonl"
    path.write_text("".join(json.dumps(item.to_dict()) + "\n" for item in (order("e1", "ws_a", 5), order("e2", "ws_b", 70))) + "bad\nbad\n")
    monkeypatch.setenv("MARKETOS_EVENT_READ_JSONL_PATH", str(path))
    response = client.get(PERFORMANCE, headers=A)
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["schema"] == "owner-performance-report-v1" and report["ad_spend"]["amount"] == "5"
    assert report["revenue"]["amount"] is None and "ad_spend" not in report["missing_inputs"]
    assert report["source_has_unreadable_rows"] is True
    assert report["event_coverage"]["events_received"] == 1 and "ws_b" not in response.text
    assert client.get(PERFORMANCE, headers=A, params={"currency": "nope"}).status_code == 422
    assert client.get(PERFORMANCE, headers=A, params={"period_start": "2026-02-01", "period_end": "2026-01-01"}).status_code == 422


def test_performance_without_a_readable_source_is_unavailable_not_empty(client, tmp_path, monkeypatch):
    assert client.get(PERFORMANCE, headers=A).status_code == 503
    monkeypatch.setenv("MARKETOS_EVENT_READ_JSONL_PATH", str(tmp_path / "missing.jsonl"))
    assert client.get(PERFORMANCE, headers=A).status_code == 503
    monkeypatch.setenv("MARKETOS_EVENT_READ_JSONL_PATH", "/etc/hostname")
    assert client.get(PERFORMANCE, headers=A).status_code == 503


@pytest.mark.parametrize("url,headers,body,field", [
    (REVIEW, A, review_body(), "economics"), (PROPOSAL, CLIENT, proposal_body(), "economics"),
    (PROPOSAL, CLIENT, proposal_body(), "scope"), (PROPOSAL, CLIENT, proposal_body(), "assumptions"),
])
def test_deeply_nested_requests_are_refused(client, url, headers, body, field):
    nested = json.loads('{"a":' * 700 + "1" + "}" * 700)
    assert client.post(url, headers=headers, json={**body, field: nested}).status_code == 422


def test_performance_with_nothing_readable_is_unavailable_not_empty(client, tmp_path, monkeypatch):
    path = tmp_path / "events.jsonl"
    path.write_text("bad\nbad\n")
    monkeypatch.setattr("api.routes.owner_reports.ARTIFACTS", tmp_path)
    monkeypatch.setenv("MARKETOS_EVENT_READ_JSONL_PATH", str(path))
    assert client.get("/api/owner/performance", headers=A).status_code == 503
