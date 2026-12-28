"""Stored evidence -> economics -> saved proposal -> human review -> client export, through the real application.

All evidence is synthetic and labelled manual. The store runs on SQLite and PostgreSQL; the sign-in verifier is a
test double. Nothing here reaches a provider or a client.
"""
from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

import backend.organization.report_registry as reports
import backend.workspaces.registry as workspaces
from backend.api import app
from backend.identity.http import get_workspace_repository
from backend.identity.repository import CLIENT_TYPE
from backend.identity.roles import CLIENT_VIEWER, INTERNAL_OPERATOR
from services.market_research.evidence_store import get_market_evidence_store
from services.market_research.read_grants import ResearchGrantStore
from services.market_research.snapshot import parse_manifest
from tests.identity.conftest import BOB, ISSUER
from tests.identity.test_flagship_workflow import (  # noqa: F401
    CLIENT, NOW, PORTFOLIO, REVIEW, VIEWER, A, B, client, proposal_body, review_body)
from tests.identity.test_market_evidence import store  # noqa: F401
from tests.postgres_server import postgres_dsn, postgres_server  # noqa: F401

REPORT = "/api/consulting-research/report"
PROPOSALS = "/api/consulting-research/proposals"
BOB_CLIENT = {**B, "X-MarketOS-Workspace": "ws_client"}
RATES = ("affiliate_fee_rate", "brokerage_fee", "chargeback_rate", "defect_rate", "discount_rate", "domestic_shipping",
         "fx_reserve_rate", "international_shipping", "marketplace_fee_rate", "payment_fee_fixed", "payment_fee_rate",
         "platform_fee_fixed", "platform_fee_rate", "return_rate", "support_reserve_rate", "warranty_rate")
COSTS = {
    "currency": "USD", "price": {"amount": "40", "currency": "USD", "tax_inclusion_state": "exclusive"}, "product_cost": "9",
    "assumptions": {"supplier_shipping": "2", "cac": "4", **dict.fromkeys(RATES, "0.01")},
}
EVIDENCE = [{"evidence_id": "brief-1", "evidence_class": "manual", "state": "available", "source": "operator"}]
FEE = {"delivery_hours": "4", **{name: {"amount": amount, "currency": "USD"} for name, amount in (
    ("internal_labor_cost", "100"), ("contractor_cost", "0"), ("tooling_cost", "5"), ("pass_through_cost", "0"),
    ("payment_fees", "3"), ("acquisition_cost", "20"), ("revision_support_reserve", "10"))}}


def import_evidence(store, *, observed=NOW, now=NOW, pillars=("marketplace", "supplier", "consumer"),  # noqa: F811
                    reachable=True, price=1, expires_at=None):
    """The checks and the write that ``scripts/market_evidence_admin.py import --apply`` runs."""
    row = {"candidate_id": "cand-1", "query": "portable blender", "observed_at": observed.date().isoformat(),
           "score": {"price": price}}
    manifest = {"workspace_id": "ws_a", "candidate_id": "cand-1", "geography": "US", "offering_kind": "goods"}
    for name in pillars:
        extra = {"reachable_buyer": reachable} if name == "consumer" and reachable is not None else {}
        manifest[f"{name}_report"] = {"evidence_mode": "manual", "candidates": [{**row, **extra}]}
    subject, parsed = parse_manifest(json.dumps(manifest).encode(), workspace_id="ws_a")
    return store.record("ws_a", subject, parsed, now=now, expires_at=expires_at)


def ready_body(costs=COSTS, **extra):
    return proposal_body(evidence=EVIDENCE, economics=FEE,
                         research={"query": "portable blender", "economics": costs}, **extra)


def save(client, body=None, headers=CLIENT):  # noqa: F811
    response = client.post(PROPOSALS, headers=headers, json=body or ready_body())
    assert response.status_code == 200, response.text
    return response.json()


def decide(client, saved, decision="approve_for_export", headers=CLIENT, **extra):  # noqa: F811
    return client.post(f"{PROPOSALS}/{saved['proposal_id']}/review", headers=headers, json={
        "request_version": "consulting-proposal-review-request-v1", "review_digest": saved["review_digest"],
        "decision": decision, **extra})


def export(client, saved, headers=CLIENT):  # noqa: F811
    return client.get(f"{PROPOSALS}/{saved['proposal_id']}/export", headers=headers)


def refusal(response):
    return response.status_code, response.json()["detail"]["code"]


@pytest.fixture
def restart(store, tmp_path, monkeypatch):  # noqa: F811
    """A new process: registries reload from disk, and a new store object reads the same database."""
    def run():
        monkeypatch.setattr(workspaces, "_registry", workspaces.WorkspaceRegistry(str(tmp_path / "workspaces.json")))
        monkeypatch.setattr(reports, "_singleton", reports.ReportRegistry(str(tmp_path / "reports.json")))
        fresh = ResearchGrantStore(store._connect, paramstyle=store._paramstyle)
        for dependency in (get_workspace_repository, get_market_evidence_store):
            monkeypatch.setitem(app.dependency_overrides, dependency, lambda: fresh)
        return TestClient(app)
    return run


def test_the_whole_chain_across_restarts(client, store, restart):  # noqa: F811
    import_evidence(store)
    assert restart().get(PORTFOLIO, headers=A).json()["items"][0]["candidate_id"] == "cand-1"
    report = restart().post(REPORT, headers=A, json={
        "request_version": "consulting-live-research-request-v1", "query": "portable blender"})
    assert report.status_code == 200 and report.json()["workspace_id"] == "ws_a"
    review = restart().post(REVIEW, headers=A, json=review_body(economics=COSTS)).json()
    found = review["operator_view"]["opportunities"][0]
    assert (found["readiness"], found["economics"]["missing_inputs"], found["evidence_gaps"]) == ("ready", [], [])
    assert {item["evidence_class"] for item in found["evidence"]} == {"manual"}

    saved = save(restart())
    assert saved["draft"]["status"] == "draft_ready", saved["draft"]["blockers"]
    assert saved["review"] == {"status": "requires_review", "human_approved": False}
    assert refusal(export(client, saved)) == (409, "proposal_not_reviewed")

    approved = decide(restart(), saved)
    assert approved.status_code == 200, approved.text
    assert (approved.json()["review"]["status"], approved.json()["review"]["reviewed_by_submitter"]) == ("approved_for_export", True)
    # Approving the wording authorizes nothing else.
    assert not any(approved.json()["draft"]["authority"].values())
    assert approved.json()["delivery"] == {
        "authority": "evaluation.companyos.approval_ledger", "request_type": "customer_message",
        "status": "blocked_by_policy", "external_action_performed": False}

    response = export(restart(), saved)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    document = response.json()
    assert document["workspace_id"] == "ws_client" and document["research_evidence_modes"] == ["manual"]
    assert document["client_export"]["payload"]["status"] == "draft_ready"
    for private in ("ws_a", "user_alice", "cand-1", "portable blender", "product_cost", "labor",
                    *(item["sha256"] for item in saved["research"]["evidence_versions"])):
        assert private not in response.text
    assert export(restart(), saved).json() == document, "a repeat gives the same document"


def test_submitting_and_approving_again_changes_nothing(client, store, tmp_path):  # noqa: F811
    import_evidence(store)
    first = save(client)
    done = decide(client, first).json()
    files = {path: path.read_bytes() for path in (tmp_path / "state").rglob("consulting-proposal-*.json")}
    assert len(files) == 2
    assert save(client, ready_body(workspace_id="ws_client")) == done, "naming the verified workspace is the same request"
    assert decide(client, first).json() == done
    assert {path: path.read_bytes() for path in (tmp_path / "state").rglob("consulting-proposal-*.json")} == files
    assert save(client, ready_body(assumptions=["Launch in spring."]))["proposal_id"] != first["proposal_id"]


def test_the_draft_route_still_saves_nothing(client, store, tmp_path):  # noqa: F811
    import_evidence(store)
    assert client.post("/api/consulting-research/proposal-draft", headers=CLIENT, json=ready_body()).status_code == 200
    assert not list((tmp_path / "state").rglob("consulting-proposal-*.json"))


def test_a_supplier_cost_nobody_gave_stays_unknown_and_blocks_approval(client, store):  # noqa: F811
    import_evidence(store)
    costs = {key: value for key, value in COSTS.items() if key != "product_cost"}
    saved = save(client, ready_body(costs))
    assert "product_cost" in saved["research"]["open_items"] and saved["draft"]["status"] == "blocked"
    review = client.post(REVIEW, headers=A, json=review_body(economics=costs)).json()
    economics = review["operator_view"]["opportunities"][0]["economics"]
    assert "product_cost" in economics["missing_inputs"]
    for scenario in economics["scenarios"].values():
        assert (scenario.get("product_cost") or {}).get("amount") is None, "never zero"
    response = decide(client, saved)
    assert refusal(response) == (409, "proposal_not_ready") and response.json()["detail"]["blockers"]
    assert refusal(export(client, saved)) == (409, "proposal_not_reviewed")


@pytest.mark.parametrize("evidence,gap", [
    ({"pillars": ("marketplace", "supplier")}, "reachable_buyer_evidence_unavailable"),
    ({"reachable": None}, "reachable_buyer_evidence_unavailable"),
    ({"reachable": "yes"}, "reachable_buyer_evidence_unavailable"),
    ({"reachable": False}, "no_reachable_buyer"),
    ({"observed": NOW - timedelta(days=400)}, "supply_evidence_stale")])
def test_partial_or_stale_evidence_cannot_be_approved(client, store, evidence, gap):  # noqa: F811
    import_evidence(store, **evidence)
    saved = save(client)
    assert gap in saved["research"]["open_items"]
    assert refusal(decide(client, saved)) == (409, "proposal_not_ready")


def test_a_request_cannot_say_that_a_buyer_is_reachable(client, store):  # noqa: F811
    import_evidence(store, reachable=None)
    for costs in ({**COSTS, "reachable_buyer": True}, {**COSTS, "metadata": {"reachable_buyer": True}}):
        response = client.post(REVIEW, headers=A, json=review_body(economics=costs))
        assert response.status_code == 422 or response.json()["operator_view"]["opportunities"][0]["readiness"] != "ready"
    assert client.post(REVIEW, headers=A, json=review_body(reachable_buyer=True)).status_code == 422


def test_new_evidence_voids_the_approval(client, store):  # noqa: F811
    import_evidence(store)
    saved = save(client)
    assert decide(client, saved).status_code == 200
    import_evidence(store, price=2)
    assert refusal(export(client, saved)) == (409, "proposal_changed")
    assert refusal(decide(client, saved)) == (409, "proposal_changed"), "the old digest can't approve the new draft"
    now = client.get(f"{PROPOSALS}/{saved['proposal_id']}", headers=CLIENT).json()
    assert now["review"] == {"status": "outdated", "human_approved": False}
    assert decide(client, now).status_code == 200 and export(client, saved).status_code == 200


def test_expired_evidence_closes_the_export(client, store):  # noqa: F811
    import_evidence(store)
    saved = save(client)
    assert decide(client, saved).status_code == 200
    store._run(lambda cursor: cursor.execute("UPDATE market_evidence SET expires_at = '2020-01-01T00:00:00.000000Z'"), write=True)
    response = export(client, saved)
    assert (response.status_code, response.json()) == (404, {"detail": "review_unavailable"})


def test_a_rejection_stands_and_withdraws_an_approval(client, store):  # noqa: F811
    import_evidence(store)
    saved = save(client)
    assert decide(client, saved).status_code == 200
    assert decide(client, saved, "reject").json()["review"]["status"] == "rejected"
    assert refusal(export(client, saved)) == (409, "proposal_review_rejected")
    assert refusal(decide(client, saved)) == (409, "proposal_already_rejected")


def test_a_racing_approval_and_rejection_leave_the_proposal_closed(client, store):  # noqa: F811
    import_evidence(store)
    saved = save(client)
    with ThreadPoolExecutor(8) as pool:
        codes = [r.status_code for r in pool.map(lambda d: decide(client, saved, d), ["approve_for_export", "reject"] * 4)]
    assert set(codes) <= {200, 409}
    assert refusal(export(client, saved)) == (409, "proposal_review_rejected")


def test_other_workspaces_and_viewers_get_nothing(client, store):  # noqa: F811
    import_evidence(store)
    saved = save(client)
    assert decide(client, saved).status_code == 200
    urls = [("GET", f"{PROPOSALS}/{saved['proposal_id']}"), ("GET", f"{PROPOSALS}/{saved['proposal_id']}/export")]
    for method, url in urls:
        assert client.request(method, url).status_code == 401
        assert client.request(method, url, headers={**VIEWER, "X-MarketOS-Workspace": "ws_client"}).status_code == 403
        assert client.request(method, url, headers=BOB_CLIENT).status_code == 403
        assert client.request(method, url, headers=CLIENT, params={"workspace_id": "ws_client"}).status_code == 422
    # An operator of the same client whose own research workspace is another one.
    store.add_member("ws_client", ISSUER, BOB.subject, INTERNAL_OPERATOR)
    unknown = client.get(f"{PROPOSALS}/consulting-proposal-{'0' * 24}", headers=BOB_CLIENT)
    assert (unknown.status_code, unknown.json()) == (404, {"detail": "proposal_not_found"})
    for response in (*(client.request(*item, headers=BOB_CLIENT) for item in urls), decide(client, saved, headers=BOB_CLIENT)):
        assert (response.status_code, response.json()) == (404, unknown.json())
    # Another client workspace of the same operator.
    store.create_workspace("ws_other", CLIENT_TYPE, "other")
    store.add_member("ws_other", ISSUER, "user_alice", INTERNAL_OPERATOR)
    elsewhere = client.get(urls[1][1], headers={**A, "X-MarketOS-Workspace": "ws_other"})
    assert (elsewhere.status_code, elsewhere.json()) == (404, unknown.json())
    # Losing the role closes the export at once.
    store.remove_member("ws_client", ISSUER, "user_alice")
    store.add_member("ws_client", ISSUER, "user_alice", CLIENT_VIEWER)
    assert export(client, saved).status_code == 403


def test_a_second_operator_can_review_a_proposal_without_research(client, store):  # noqa: F811
    store.add_member("ws_client", ISSUER, BOB.subject, INTERNAL_OPERATOR)
    saved = save(client, proposal_body(evidence=EVIDENCE, economics=FEE))
    reviewed = decide(client, saved, headers=BOB_CLIENT)
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["review"]["reviewed_by_submitter"] is False
    assert export(client, saved).json()["research_evidence_modes"] == []


@pytest.mark.parametrize("scope", ["Research for ws_a and its buyers.", "Share the internal pricing note."])
def test_wording_that_is_not_client_safe_cannot_be_approved(client, store, scope):  # noqa: F811
    import_evidence(store)
    saved = save(client, ready_body(scope=scope))
    assert refusal(decide(client, saved)) in {(409, "proposal_not_client_safe"), (409, "proposal_not_ready")}
    assert export(client, saved).status_code == 409


def test_a_secret_is_never_saved(client, store, tmp_path):  # noqa: F811
    import_evidence(store)
    body = ready_body(client_objective="Use key ghp_" + "a1B2" * 9)
    response = client.post(PROPOSALS, headers=CLIENT, json=body)
    assert response.status_code == 422 and "ghp_" not in response.text
    assert not list((tmp_path / "state").rglob("consulting-proposal-*.json"))


@pytest.mark.parametrize("change", [
    {"decision": "approved"}, {"decision": ["reject"]}, {"decision": None}, {"review_digest": None},
    {"request_version": "other"}, {"workspace_id": "ws_client"}, {"human_approved": True}, {"draft": {"status": "draft_ready"}}])
def test_a_review_request_cannot_carry_anything_else(client, store, change):  # noqa: F811
    import_evidence(store)
    saved = save(client)
    assert decide(client, saved, **change).status_code == 422
    assert refusal(export(client, saved)) == (409, "proposal_not_reviewed")


@pytest.mark.parametrize("name,content", [
    ("request", None), ("request", "{"), ("reviews", "{"), ("reviews", "{}"), ("reviews", '{"reviews": []}')])
def test_a_changed_file_is_never_exported(client, store, tmp_path, name, content):  # noqa: F811
    import_evidence(store)
    saved = save(client)
    assert decide(client, saved).status_code == 200
    path = next((tmp_path / "state").rglob(f"consulting-proposal-{name}.json"))
    path.write_text(content or path.read_text().replace("evidence-gap review", "guaranteed profit"))
    assert export(client, saved).status_code == 503
    assert decide(client, saved).status_code == 503


@pytest.mark.parametrize("value", ["NaN", '"\\ud800"'])
def test_a_request_that_cannot_be_saved_is_refused(client, store, value):  # noqa: F811
    import_evidence(store)
    body = json.dumps(ready_body()).replace('"Product research and evidence-gap review."', value)
    response = client.post(PROPOSALS, headers={**CLIENT, "Content-Type": "application/json"}, content=body)
    assert response.status_code == 422


def test_a_failed_write_is_reported(client, store, monkeypatch):  # noqa: F811
    import_evidence(store)
    saved = save(client)

    def fail(*_args):
        raise OSError("disk full")

    monkeypatch.setattr("services.consulting_proposal_draft.review.update_json", fail)
    assert decide(client, saved).status_code == 503
    assert client.post(PROPOSALS, headers=CLIENT, json=ready_body(assumptions=["New."])).status_code == 503
    monkeypatch.undo()


def test_no_route_collects_and_an_import_cannot_claim_to_be_live():
    paths = {route.path for route in app.routes if "consulting-research" in getattr(route, "path", "")}
    assert not any("collect" in path or "import" in path for path in paths)
    manifest = {"workspace_id": "ws_a", "candidate_id": "cand-1", "marketplace_report": {
        "evidence_mode": "live_readonly", "candidates": [{"candidate_id": "cand-1", "query": "portable blender"}]}}
    with pytest.raises(ValueError):
        parse_manifest(json.dumps(manifest).encode(), workspace_id="ws_a")
