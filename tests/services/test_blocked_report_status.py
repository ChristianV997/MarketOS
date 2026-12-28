"""A report that is blocked, or that rests on unverified evidence, must not read as ready or observed."""
from __future__ import annotations

from services.digital_products.plan import build_digital_product_plan
from services.ecommerce_operator.schemas import LaunchReadiness
from services.market_research import MarketResearchRequest, build_market_research_report
from services.market_research.report import _record, _report_status
from services.market_research.schemas import LIVE_EVIDENCE_MODES
from services.unit_economics.analyzer import run_unit_economics


def test_a_report_with_blockers_is_blocked():
    result = build_market_research_report(MarketResearchRequest(candidate_id="c1"))
    assert result.blockers
    assert result.status == "blocked"


def test_fixture_evidence_never_reads_as_ready():
    assert _report_status((), [{"evidence_mode": "fixture_demo"}]) == "needs_live_data"
    assert _report_status((), [{"evidence_mode": "live_readonly"}]) == "ready_for_client_service"
    for mode in ("mock", "demo", "synthetic", "unknown", "Fixture", "", None, ["manual"]):
        assert _report_status((), [{"evidence_mode": "manual"}, {"evidence_mode": mode}]) == "needs_live_data", mode
    assert _report_status((), [{"candidates": []}]) == "needs_live_data"
    for mode in ("manual", "manual_import", "sanitized_report", "derived"):
        assert _report_status((), [{"evidence_mode": mode}, None]) == "ready_for_client_service"


def test_only_live_evidence_becomes_an_observed_fact():
    assert "sanitized_report" not in LIVE_EVIDENCE_MODES
    for mode in ("sanitized_report", "fixture", "manual", None):
        observed, assumed = [], []
        _record({"evidence_mode": mode}, ["shop"], observed, assumed)
        assert observed == []
        assert assumed == [f"unverified ({mode or 'unstated'}): shop"]
    observed, assumed = [], []
    _record({"evidence_mode": "live_readonly"}, ["shop"], observed, assumed)
    assert (observed, assumed) == (["shop"], [])


def test_launch_readiness_defaults_to_blocked():
    assert LaunchReadiness(ready=False).status == "blocked"


def test_unit_economics_without_a_price_is_blocked():
    result, _ = run_unit_economics("item", supplier_cost=5, retail_price=0)
    assert result.status == "blocked"


def test_digital_product_without_a_price_is_blocked():
    result, _ = build_digital_product_plan("offer", price=0.0)
    assert result.status == "blocked"
