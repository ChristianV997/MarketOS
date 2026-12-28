"""Undated or fixture evidence never reads as current, and confidence follows it."""
from __future__ import annotations

import pytest

from backend.adapters.research.market_sources import RedditResearchAdapter
from backend.adapters.research.trend_source_v1 import AdapterFetchError
from evaluation.commerce.opportunity_synthesis import build_product_opportunity_synthesis
from services.market_research import MarketResearchRequest, build_market_research_report
from services.market_research_evidence.freshness import classify_freshness

AS_OF = "2026-09-22"
_PILLARS = ("marketplace", "supplier", "consumer_attention")


def _pillar(mode: str, *, item_mode: str | None = None, observed_at: str | None = "2026-09-20") -> dict:
    row = {
        "candidate_id": "c1",
        "query": "widget",
        "evidence": [{"evidence_mode": item_mode or mode}],
        "offers": [{"evidence_mode": item_mode or mode}],
        "score": {
            "overall_marketplace_opportunity": 0.8,
            "saturation_score": 0.1,
            "overall_supplier_feasibility": 0.8,
            "recommendation": "hold_for_manual_review",
            "economics": {"gross_margin_percent": 0.5},
            "overall_consumer_attention": 0.8,
            "voice_of_customer": {},
        },
    }
    if observed_at is not None:
        row["observed_at"] = observed_at
    return {"evidence_mode": mode, "candidates": [row]}


def _report(mode: str, *, item_mode: str | None = None, observed_at: str | None = "2026-09-20", as_of: str = AS_OF):
    return build_market_research_report(MarketResearchRequest(
        candidate_id="c1", workspace_id="workspace-1", offering_kind="goods", geography="MX", language="es", as_of=as_of,
        marketplace_report=_pillar(mode, item_mode=item_mode, observed_at=observed_at),
        supplier_report=_pillar(mode, item_mode=item_mode, observed_at=observed_at),
        consumer_report=_pillar(mode, item_mode=item_mode, observed_at=observed_at),
    ))


def _statuses(result) -> set[str]:
    return {row.status for row in result.evidence_matrix if row.pillar in _PILLARS}


def test_dated_live_evidence_is_supplied_and_keeps_the_top_grade():
    result = _report("live_readonly")
    assert _statuses(result) == {"supplied"}
    assert result.confidence_grade == "A_live_validated"


@pytest.mark.parametrize("observed_at,as_of", [(None, AS_OF), ("last week", AS_OF), ("2026-09-20", "")])
def test_evidence_whose_age_cannot_be_checked_is_not_current(observed_at, as_of):
    result = _report("live_readonly", observed_at=observed_at, as_of=as_of)
    assert _statuses(result) == {"unknown"}
    assert "evidence_freshness_unresolved" in result.blockers
    assert "refresh_or_reject_temporally_invalid_evidence" in result.next_research_actions
    assert result.confidence_grade == "C_fixture_or_partial"
    assert result.executive_summary["confidence_grade"] == "C_fixture_or_partial"


def test_stale_live_evidence_does_not_keep_the_top_grade():
    result = _report("live_readonly", observed_at="2024-01-01")
    assert _statuses(result) == {"stale"}
    assert result.confidence_grade == "C_fixture_or_partial"


@pytest.mark.parametrize("mode", ["fixture", "fixture_demo"])
def test_fixture_evidence_never_reads_as_supplied(mode):
    result = _report(mode)
    assert _statuses(result) == {"fixture"}
    assert result.confidence_grade == "C_fixture_or_partial"


def test_manual_rows_inside_fixture_reports_are_not_graded_as_multi_source_manual():
    result = _report("fixture_demo", item_mode="manual_import")
    assert result.confidence_grade == "C_fixture_or_partial"
    synthesis = build_product_opportunity_synthesis(
        *(_pillar("fixture_demo", item_mode="manual_import") for _ in _PILLARS)
    ).to_dict()
    assert synthesis["confidence_grade"] == "C_fixture_or_partial"


def test_current_manual_evidence_keeps_its_manual_grade():
    assert _report("manual_import").confidence_grade == "B_multi_source_manual"


@pytest.mark.parametrize("dates,expected", [
    (["2026-09-20", "2026-09-19"], "supplied"),
    (["2026-09-20", "2024-01-01"], "stale"),
    (["2026-09-20", None], "unknown"),
])
def test_a_row_dated_by_its_items_is_only_as_current_as_the_worst_one(dates, expected):
    market = _pillar("live_readonly", observed_at=None)
    market["candidates"][0]["evidence"] = [{"evidence_mode": "live_readonly", "observed_at": value} for value in dates]
    market["candidates"][0]["offers"] = []
    result = build_market_research_report(MarketResearchRequest(candidate_id="c1", as_of=AS_OF, marketplace_report=market))
    row = next(row for row in result.evidence_matrix if row.pillar == "marketplace")
    assert row.status == expected


def test_a_date_with_nothing_to_compare_it_to_is_unknown():
    assert classify_freshness("2026-09-20", "") == "unknown"


def test_a_record_without_velocity_is_not_stored_as_zero_velocity():
    adapter = RedditResearchAdapter()
    for record in ({"product": "desk lamp"}, {"product": "desk lamp", "velocity": None}, {"product": "desk lamp", "velocity": ""}):
        with pytest.raises(AdapterFetchError, match="velocity_missing"):
            adapter.to_canonical(record)
    assert adapter.to_canonical({"product": "desk lamp", "velocity": 0})["velocity"] == 0.0
