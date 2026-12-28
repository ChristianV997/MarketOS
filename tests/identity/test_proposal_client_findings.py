"""The research findings and fee in the client document, through the real application.

All evidence is synthetic and labelled manual. Every number the client reads must come from that evidence, the
operator's stated costs or the economics kernel; anything else is ``unknown``.
"""
from __future__ import annotations

import json

import pytest

from backend.economics.kernel import Money, UnitEconomicsAssumptions, calculate_scenarios
from services.consulting_proposal_draft.findings import proposed_fee, research_findings
from services.market_research.snapshot import parse_manifest
from tests.identity.test_flagship_workflow import CLIENT, NOW, B, client, proposal_body  # noqa: F401
from tests.identity.test_market_evidence import store  # noqa: F401
from tests.identity.test_proposal_review_workflow import (
    BOB_CLIENT, COSTS, EVIDENCE, FEE, PROPOSALS, decide, export, import_evidence, ready_body, refusal, save)
from tests.postgres_server import postgres_dsn, postgres_server  # noqa: F401

TAXED = {**COSTS, "assumptions": {**COSTS["assumptions"], "tax_rate": "0.16", "duty_rate": "0.1"}}
SCORES = {
    "marketplace": {"overall_marketplace_opportunity": 0.7, "saturation_score": 0.4},
    "supplier": {"overall_supplier_feasibility": 0.6},
    "consumer": {"overall_consumer_attention": 0.5, "voice_of_customer": {
        "pain_points": ["Hard to clean"], "objections": ["Battery runs out"]}},
}


def evidence(store, *, scores=SCORES, currencies=("USD", "USD"), pain=None, workspace="ws_a"):  # noqa: F811
    """One subject with priced listings, a supplier offer and notes that are for the operator only."""
    day = NOW.date().isoformat()
    manifest = {"workspace_id": workspace, "candidate_id": "cand-1", "geography": "US", "offering_kind": "goods"}
    for pillar in ("marketplace", "supplier", "consumer"):
        score = dict(scores.get(pillar, {"price": 1}))
        if pain and pillar == "consumer":
            score["voice_of_customer"] = {"pain_points": [pain], "objections": []}
        row = {"candidate_id": "cand-1", "query": "portable blender", "observed_at": day, "score": score,
               "operator_notes": "note-sentinel: floor is 12"}
        if pillar == "marketplace":
            row["evidence"] = [{"price": price, "currency": currency, "observed_at": day, "seller": "seller-sentinel"}
                               for price, currency in zip((19.5, 34), currencies)]
        if pillar == "supplier":
            row["offers"] = [{"supplier": "supplier-sentinel", "unit_cost": 7.77, "observed_at": day}]
        if pillar == "consumer":
            row["reachable_buyer"] = True
        manifest[f"{pillar}_report"] = {"evidence_mode": "manual", "candidates": [row]}
    subject, parsed = parse_manifest(json.dumps(manifest).encode(), workspace_id=workspace)
    return store.record(workspace, subject, parsed, now=NOW)


def body(costs=TAXED, fee=None, **extra):
    request = ready_body(costs, **extra)
    if fee is not None:
        request["economics"] = {**FEE, "package_price": fee}
    return request


def approved_document(client, saved):  # noqa: F811
    assert saved["draft"]["status"] == "draft_ready", saved["draft"]["blockers"]
    assert decide(client, saved).status_code == 200
    response = export(client, saved)
    assert response.status_code == 200, response.text
    return response


def test_the_export_carries_findings_the_stated_fee_and_kernel_figures(client, store):  # noqa: F811
    evidence(store)
    saved = save(client, body(fee={"amount": "2500", "currency": "USD"}))
    response = approved_document(client, saved)
    document = response.json()
    assert document == saved["client_document"], "the reviewer saw exactly what is exported"
    assert document["schema"] == "consulting-proposal-client-export-v2"
    assert document["price"]["status"] == "stated" and document["price"]["amount"] == "2500"
    research = document["research"]
    assert research["evidence"] == [
        {"area": area, "evidence_label": "manual", "status": "supplied", "observed_on": NOW.date().isoformat()}
        for area in ("marketplace", "supplier", "consumer_attention")]
    assert research["assessment"] == {
        "recommendation": "hold_for_manual_review", "combined_score": "0.615", "evidence_grade": "C_fixture_or_partial",
        "marketplace_opportunity": "0.7", "supplier_feasibility": "0.6", "consumer_attention": "0.5",
        "market_saturation": "0.4"}
    assert research["customer_pain_points"] == ["Hard to clean"]
    assert research["customer_objections"] == ["Battery runs out"]
    assert research["marketplace_price_range"] == {"minimum": "19.5", "maximum": "34.0", "currency": "USD"}

    def usd(amount, **extra):
        return Money(amount, "USD", **extra)

    money = {name: usd("0.01") for name in (
        "brokerage_fee", "domestic_shipping", "international_shipping", "payment_fee_fixed", "platform_fee_fixed")}
    rates = {name: value for name, value in TAXED["assumptions"].items() if name.endswith("_rate")}
    expected = calculate_scenarios(
        usd("40", tax_inclusion_state="exclusive"), usd("9"),
        assumptions=UnitEconomicsAssumptions(supplier_shipping=usd("2"), cac=usd("4"), **money, **rates))
    economics = research["unit_economics"]
    assert (economics["status"], economics["currency"], economics["unit_price"], economics["unknown_costs"]) == (
        "calculated", "USD", "40", [])
    for shown, name in (("downside", "downside"), ("base", "base"), ("upside", "upside")):
        assert economics["scenarios"][shown]["contribution_after_acquisition"] == str(
            expected[name].contribution_after_cac.amount)
        assert economics["scenarios"][shown]["break_even_roas"] == str(expected[name].break_even_roas)

    private = ("ws_a", "user_alice", "cand-1", "sentinel", "7.77", "product_cost", "labor", "contractor", "run_id",
               "review-", "evidence://", "operator_summary", "marketplace-v1",
               *(item["sha256"] for item in saved["research"]["evidence_versions"]))
    for text in private:
        assert text not in response.text, text


def test_nothing_is_filled_in_when_nobody_supplied_it(client, store):  # noqa: F811
    import_evidence(store)  # carries no scores, prices or customer wording
    document = approved_document(client, save(client)).json()
    assert document["price"] == {"status": "unknown"}, "a catalog planning band is not a price"
    research = document["research"]
    assert set(research["assessment"].values()) == {"unknown"}
    assert research["marketplace_price_range"] == "unknown"
    assert research["customer_pain_points"] == research["customer_objections"] == []
    economics = research["unit_economics"]
    assert (economics["status"], economics["unknown_costs"]) == ("incomplete", ["duty_rate", "tax_rate"])
    assert {value for scenario in economics["scenarios"].values() for value in scenario.values()} == {"unknown"}


def test_one_missing_score_leaves_no_combined_view(client, store):  # noqa: F811
    evidence(store, scores={"marketplace": SCORES["marketplace"]})
    assessment = save(client, body())["client_document"]["research"]["assessment"]
    assert assessment["marketplace_opportunity"] == "0.7"
    assert {assessment[name] for name in (
        "recommendation", "combined_score", "evidence_grade", "supplier_feasibility", "consumer_attention")} == {"unknown"}


@pytest.mark.parametrize("currencies", [("USD", "MXN"), ("USD", None)])
def test_a_price_range_needs_one_stated_currency(client, store, currencies):  # noqa: F811
    evidence(store, currencies=currencies)
    assert save(client, body())["client_document"]["research"]["marketplace_price_range"] == "unknown"


def test_costs_without_a_currency_give_no_figures(client, store):  # noqa: F811
    evidence(store)
    costs = {key: value for key, value in TAXED.items() if key != "currency"}
    costs["price"] = {"amount": "40", "tax_inclusion_state": "exclusive"}
    economics = save(client, body(costs))["client_document"]["research"]["unit_economics"]
    assert (economics["status"], economics["currency"], economics["unknown_costs"]) == (
        "incomplete", "unknown", ["currency"])


@pytest.mark.parametrize("extra", [
    {"price": {"amount": "1", "currency": "USD"}}, {"research_findings": {}}, {"client_document": {}},
    {"research": {"query": "portable blender", "assessment": {"combined_score": 1}}}])
def test_a_request_cannot_supply_findings_or_a_price(client, store, extra):  # noqa: F811
    evidence(store)
    response = client.post(PROPOSALS, headers=CLIENT, json={**body(), **extra})
    assert response.status_code == 422, response.text


def test_changed_evidence_wording_voids_the_approval(client, store):  # noqa: F811
    evidence(store)
    saved = save(client, body())
    approved_document(client, saved)
    evidence(store, pain="Leaks in a bag")
    assert refusal(export(client, saved)) == (409, "proposal_changed")
    now = client.get(f"{PROPOSALS}/{saved['proposal_id']}", headers=CLIENT).json()
    assert now["review"]["status"] == "outdated"
    assert now["client_document"]["research"]["customer_pain_points"] == ["Leaks in a bag"]


def test_a_change_in_the_document_alone_voids_the_approval(client, store, monkeypatch):  # noqa: F811
    """Nothing the draft or the research summary holds changes here, only what the client would read."""
    evidence(store)
    saved = save(client, body())
    approved_document(client, saved)
    monkeypatch.setattr("services.consulting_proposal_draft.review.proposed_fee",
                        lambda request: {"status": "stated", "amount": "9", "currency": "USD"})
    assert refusal(export(client, saved)) == (409, "proposal_changed")


@pytest.mark.parametrize("pain", ["Customers of ws_a asked", "The token reward was confusing"])
def test_evidence_wording_that_is_not_client_safe_blocks_the_document(client, store, pain):  # noqa: F811
    evidence(store, pain=pain)
    saved = save(client, body())
    assert saved["client_document"] is None
    response = decide(client, saved)
    assert refusal(response) == (409, "proposal_not_client_safe")
    assert response.json()["detail"]["blockers"] == ["research_findings_not_client_safe"]
    assert export(client, saved).status_code == 409


def test_another_workspaces_evidence_never_reaches_the_document(client, store):  # noqa: F811
    evidence(store)
    evidence(store, workspace="ws_b", pain="other-operator-sentinel")
    saved = save(client, body())
    assert "other-operator-sentinel" not in approved_document(client, saved).text
    # An operator of another research workspace can neither preview nor export it.
    for url in (f"{PROPOSALS}/{saved['proposal_id']}", f"{PROPOSALS}/{saved['proposal_id']}/export"):
        for headers in (B, BOB_CLIENT):
            response = client.get(url, headers=headers)
            assert response.status_code in {403, 404} and "Hard to clean" not in response.text


def test_a_proposal_without_research_says_so(client, store):  # noqa: F811
    saved = save(client, proposal_body(evidence=EVIDENCE, economics=FEE))
    document = approved_document(client, saved).json()
    assert document["research"] is None and document["price"] == {"status": "unknown"}


@pytest.mark.parametrize("request_,expected", [
    ({"economics": {"package_price": {"amount": "10.50", "currency": "usd"}}}, ("10.50", "USD")),
    ({"economics": {"service_fee": "0"}, "pricing_currency": "MXN"}, ("0", "MXN")),
    ({"economics": {"package_price": "10"}}, None),  # no currency was stated
    ({"economics": {"package_price": {"amount": "-1", "currency": "USD"}}}, None),
    ({"economics": {"package_price": {"amount": "NaN", "currency": "USD"}}}, None),
    ({"economics": {}, "pricing_currency": "USD"}, None),
])
def test_only_a_stated_fee_is_a_price(request_, expected):
    fee = proposed_fee(request_)
    assert (fee.get("amount"), fee.get("currency")) == (expected or (None, None))
    assert fee["status"] == ("stated" if expected else "unknown")


@pytest.mark.parametrize("mode,label", [
    ("fixture_demo", "fixture"), ("manual", "manual"), ("manual_import", "manual"), ("live_readonly", "live"),
    ("derived", "derived"), ("something-else", "unknown")])
def test_evidence_labels_stay_distinct(mode, label):
    report = {
        "evidence_matrix": [{"pillar": pillar, "status": "supplied", "evidence_mode": mode, "observed_at": None}
                            for pillar in ("marketplace", "supplier", "consumer_attention")],
        "competitor_and_substitute_evidence": {}, "supplier_feasibility": {}, "demand_and_customer_evidence": {},
        "executive_summary": {}, "pricing_and_willingness_to_pay": {},
    }
    found = research_findings(report, marketplace=None, economics_view={}, stated_economics={})
    assert {item["evidence_label"] for item in found["evidence"]} == {label}
    assert found["unit_economics"]["status"] == "incomplete"
