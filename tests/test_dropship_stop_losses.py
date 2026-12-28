"""A losing or unmeasured campaign is stopped in every phase, and the kill switch pauses what runs."""
from __future__ import annotations

import time

import pytest

import backend.core.persistence as persistence
import orchestrator.main as om
from backend.dropship import launch_policy as policy
from backend.metrics import campaign_metrics as cm
from backend.optimization import budget_scaling as bs

HOUR = 3600.0


@pytest.fixture(autouse=True)
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(persistence, "STATE_DIR", str(tmp_path))
    monkeypatch.setattr(cm, "_METRICS_PATH", tmp_path / "campaign_metrics.jsonl")
    monkeypatch.setattr(cm, "_CURSORS_PATH", tmp_path / "campaign_metric_cursors.json")
    monkeypatch.setattr(bs, "_DECISIONS_PATH", tmp_path / "scaling_decisions.jsonl")
    monkeypatch.setattr(om._budget_scaling_limiter, "last_run", 0.0)
    monkeypatch.setattr(om, "_campaign_artifacts", {})
    monkeypatch.setenv("BUDGET_APPLY_LIVE", "true")
    cm._perf_cache.invalidate()
    yield
    cm._perf_cache.invalidate()


@pytest.fixture
def platform(monkeypatch):
    """Platform writes; ids in ``refuse`` cannot be paused."""
    class Platform:
        paused: list[str] = []
        budgets: list = []
        refuse: set[str] = set()

    p = Platform()
    p.paused, p.budgets, p.refuse = [], [], set()
    for module in ("meta_ads_client", "tiktok_ads"):
        monkeypatch.setattr(f"backend.integrations.{module}.pause_campaign",
                            lambda cid: cid not in p.refuse and (p.paused.append(cid) or True))
    monkeypatch.setattr("backend.integrations.meta_ads_client.update_ad_set_budget",
                        lambda *a, **k: p.budgets.append(a) or True)
    return p


def launch(cid, hours_ago=0.0, *, dry_run=False, platform="meta", product=None):
    policy.record_launch(product or f"P-{cid}", [{"campaign_id": cid, "platform": platform, "adgroup_id": f"s-{cid}",
                                                  "budget": 10.0}], dry_run=dry_run)
    path = persistence.state_path("dropship_launches.json")
    data = persistence.load_json(path)
    data["launches"][-1]["ts"] = time.time() - hours_ago * HOUR
    persistence.save_json_atomic(path, data)


def status(cid):
    return next(c["status"] for entry in policy.launch_history() for c in entry["campaigns"] if c["campaign_id"] == cid)


# ── every phase ──────────────────────────────────────────────────────────────

def test_every_phase_judges_campaigns_right_after_measuring_them():
    for phase, workers in om._PHASE_WORKERS.items():
        assert workers.count(om._run_budget_scaling) == 1, phase
        assert workers.index(om._run_budget_scaling) > workers.index(om._run_metrics_ingestion), phase


def test_the_worker_stops_a_loser_and_never_raises_a_winner(platform):
    launch("loser", 5)
    launch("winner", 5)
    cm.record_metric("loser", "meta", "P-loser", spend_usd=16.0)
    cm.record_metric("winner", "meta", "P-winner", spend_usd=10.0, revenue_usd=90.0, conversions=3)

    assert om._run_budget_scaling()["status"] == "ok"

    assert platform.paused == ["loser"] and platform.budgets == []
    assert (status("loser"), status("winner")) == ("killed", "active")
    assert policy.committed_daily_budget() == 10.0


def test_automatic_pausing_still_needs_the_live_flag(platform, monkeypatch):
    monkeypatch.setenv("BUDGET_APPLY_LIVE", "false")
    launch("loser", 100)
    om._run_budget_scaling()
    assert platform.paused == [] and status("loser") == "active"
    assert policy.launch_history()[0]["status"] == "trial"


# ── no metric rows ───────────────────────────────────────────────────────────

def test_unmeasured_campaign_is_paused_when_its_trial_ends(platform):
    launch("old", 73)
    launch("young", 10)
    launch("dry_meta_1", 100, dry_run=True)

    om._run_budget_scaling()

    assert platform.paused == ["old"]
    assert (status("old"), status("young")) == ("killed", "active")
    assert policy.committed_daily_budget() == 10.0


def test_stale_good_numbers_do_not_keep_an_unread_campaign_running(platform, monkeypatch):
    """Spend was read early on and then never again: its ROAS says nothing now."""
    launch("stale", 80)
    cm.record_metric("stale", "meta", "P-stale", spend_usd=10.0, revenue_usd=90.0, conversions=3)
    monkeypatch.setattr("backend.integrations.meta_ads_client.last_spend_read", lambda _cid: time.time() - 40 * HOUR)
    om._run_budget_scaling()
    assert platform.paused == ["stale"]


def test_a_measured_winner_past_its_trial_keeps_running(platform, monkeypatch):
    launch("good", 80)
    cm.record_metric("good", "meta", "P-good", spend_usd=10.0, revenue_usd=90.0, conversions=3)
    monkeypatch.setattr("backend.integrations.meta_ads_client.last_spend_read", lambda _cid: time.time() - HOUR)
    om._run_budget_scaling()
    assert platform.paused == [] and platform.budgets == []


def test_failed_pause_is_retried_and_keeps_the_cap_committed(platform):
    launch("old", 73)
    platform.refuse = {"old"}
    om._run_budget_scaling()
    assert status("old") == "active" and policy.committed_daily_budget() == 10.0
    assert policy.launch_history()[0]["status"] == "trial"
    platform.refuse = set()
    om._budget_scaling_limiter.last_run = 0.0
    om._run_budget_scaling()
    assert platform.paused == ["old"] and status("old") == "killed"


def test_spend_unread_for_hours_raises_an_alert(platform, monkeypatch):
    alerts = []
    monkeypatch.setattr("backend.events.emitter.emit_anomaly", lambda **kw: alerts.append(kw))
    launch("quiet", 7)
    launch("fresh", 1)
    launch("dry_meta_1", 9, dry_run=True)
    om._run_budget_scaling()
    assert len(alerts) == 1 and "quiet" in alerts[0]["message"] and "fresh" not in alerts[0]["message"]
