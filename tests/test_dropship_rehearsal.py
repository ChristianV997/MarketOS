"""The first supervised test, end to end and offline: a no-spend rehearsal that
exercises the approval step, then test day with ads switched to live.

No network and no credentials: Meta is "live" only through fake module values,
and the one function that would call Meta is replaced where a test needs it.
"""
import threading
import time

import pytest

from backend.dropship import launch_policy as policy
from backend.dropship import run_dropship_cycle, run_selected_products

HOUR = 3600


def _verdict(product, *, green=True, live=False, confidence=0.8, price=29.0):
    supplier = {"supplier": "cj_dropshipping", "landed_cost": 10.0}
    if live:
        supplier["source"] = "live"
    return {"product": product, "confidence": confidence, "ready_for_creation": green,
            "margin": {"net_margin_pct": 25.0, "margin_status": "profitable"},
            "competition": {"simulated": not live}, "supplier": supplier, "retail_price": price}


@pytest.fixture(autouse=True)
def _owner_settings(monkeypatch):
    monkeypatch.delenv("DROPSHIP_BASE_DAILY_CAP", raising=False)
    monkeypatch.delenv("DROPSHIP_REQUIRE_APPROVAL", raising=False)
    monkeypatch.setenv("DROPSHIP_PLATFORMS", "meta")


@pytest.fixture
def research(monkeypatch):
    """Validation result per product; ``live`` and ``green`` can be flipped by the test."""
    settings = {"live": False, "green": True, "calls": []}

    def validate(name):
        settings["calls"].append(name)
        return _verdict(name, green=settings["green"], live=settings["live"])

    monkeypatch.setattr("backend.validation.validate_product", validate)
    monkeypatch.setattr("backend.discovery.ad_intelligence.competition_summary",
                        lambda name, **kw: {"market_saturation": 0.2,
                                            "simulated": not settings["live"]})
    monkeypatch.setattr("backend.discovery.discover_products", lambda **kw: [
        {"product": "Lamp", "source": "google_trends" if settings["live"] else "mock",
         "competition_source": "live" if settings["live"] else "mock", "opportunity_score": 0.7}])
    return settings


@pytest.fixture
def meta_live(monkeypatch, research):
    """Call it to move from the rehearsal to test day. Returns the products sent to Meta."""
    launched = []

    def go_live():
        from backend.integrations import meta_ads_client
        monkeypatch.setenv("META_DRY_RUN", "false")
        monkeypatch.setattr(meta_ads_client, "ACCESS_TOKEN", "fake")
        monkeypatch.setattr(meta_ads_client, "AD_ACCOUNT_ID", "fake")
        monkeypatch.setattr(policy, "live_readiness", lambda page_url=None: [])

        def fake_launch(product, page_url, budget, copy):
            launched.append(product)
            return {"platform": "meta", "status": "live", "campaign_id": f"c{len(launched)}",
                    "adgroup_id": "as1", "ad_ids": ["a1"], "budget": budget}

        monkeypatch.setattr("backend.launch.orchestrator._launch_meta", fake_launch)
        research["live"] = True
        return launched

    return go_live


def _stage(product="Lamp"):
    summary = run_selected_products([product])
    assert summary["status"] == "pending_approval", summary
    return summary["proposal"]["id"]


def _status(proposal_id):
    return next(p["status"] for p in policy.list_proposals(None) if p["id"] == proposal_id)


# ── the rehearsal stages a proposal ──────────────────────────────────────────

class TestRehearsalStagesAProposal:
    @pytest.mark.parametrize("run", [run_dropship_cycle, lambda: run_selected_products(["Lamp"])],
                             ids=["automatic-cycle", "operator-pick"])
    def test_dry_run_waits_for_approval(self, research, run):
        summary = run()
        assert summary["status"] == "pending_approval"
        assert summary["real_money"] is False
        assert summary["launched"] == 0
        assert policy.launch_history() == []
        assert [p["product"] for p in policy.list_proposals()] == ["Lamp"]

    def test_approving_launches_the_dry_run_campaign(self, research):
        result = policy.approve_proposal(_stage())
        assert result["status"] == "ok"
        launch, = policy.launch_history()
        assert launch["dry_run"] is True
        assert launch["campaign_ids"][0].startswith("dry")

    def test_with_approval_off_the_dry_run_launches_at_once(self, monkeypatch, research):
        monkeypatch.setenv("DROPSHIP_REQUIRE_APPROVAL", "false")
        summary = run_dropship_cycle()
        assert summary["status"] == "ok" and summary["launched"] == 1
        assert policy.list_proposals() == []


# ── a rehearsal launch is not a real trial ───────────────────────────────────

class TestRehearsalDoesNotBlockTestDay:
    def test_dry_run_launch_is_ignored_once_ads_are_live(self, meta_live):
        policy.approve_proposal(_stage())
        assert policy.launch_block_reason() == "trial_in_progress"  # still dry-run
        assert policy.launched_products() == {"Lamp"}

        meta_live()
        assert policy.launch_block_reason() == ""
        assert policy.launched_products() == set()
        assert run_dropship_cycle()["status"] == "pending_approval"

    def test_real_launch_still_blocks_when_ads_are_live(self, meta_live):
        meta_live()
        policy.record_launch("Lamp", [{"campaign_id": "c1"}], dry_run=False)
        assert policy.launch_block_reason() == "trial_in_progress"
        assert run_dropship_cycle()["reason"] == "trial_in_progress"
        policy.set_product_status("Lamp", "killed")
        assert policy.launch_block_reason() == "min_launch_gap"
        assert policy.launched_products() == {"Lamp"}

    def test_real_launch_also_blocks_a_later_dry_run(self, research):
        policy.record_launch("Lamp", [{"campaign_id": "c1"}], dry_run=False)
        assert policy.launch_block_reason() == "trial_in_progress"
