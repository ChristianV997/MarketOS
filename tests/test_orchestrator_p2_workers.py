"""Tests for the Phase-2 orchestrator workers: budget scaling + alerting."""
import time
import uuid

import pytest

import backend.metrics.campaign_metrics as cm
import backend.optimization.budget_scaling as bs
import orchestrator.main as om


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    monkeypatch.setattr(cm, "_METRICS_PATH", tmp_path / "metrics.jsonl")
    monkeypatch.setattr(bs, "_DECISIONS_PATH", tmp_path / "decisions.jsonl")
    return tmp_path


def test_budget_scaling_rate_limited(monkeypatch):
    monkeypatch.setattr(om._budget_scaling_limiter, "last_run", time.time())
    assert om._run_budget_scaling() == {"status": "skipped", "reason": "rate_limited"}


def test_budget_scaling_holds_artifacts_without_reconciled_evidence(isolated, monkeypatch):
    cid = f"c_{uuid.uuid4().hex[:8]}"
    cm.record_metric(cid, "tiktok", "Scaler Widget", spend_usd=50.0, revenue_usd=150.0)
    monkeypatch.setattr(bs, "_current_budgets", lambda: {cid: 40.0})
    monkeypatch.setattr(om._budget_scaling_limiter, "last_run", 0.0)

    artifact = om._CampaignArtifact(
        campaign_id=cid, adgroup_id="ag", ad_ids=["a"], product="Scaler Widget",
        hook="h", angle="a", phase="DROPSHIP", estimated_roas=2.0, budget=40.0,
    )
    om._campaign_artifacts[cid] = artifact
    try:
        result = om._run_budget_scaling()
        assert result["status"] == "ok"
        assert result["decisions"] >= 1
        assert artifact.budget == 40.0
        assert result["scale_up"] == 0
        assert result["budget_change"] == 0.0
    finally:
        om._campaign_artifacts.pop(cid, None)


def test_alerting_rate_limited(monkeypatch):
    monkeypatch.setattr(om._alerting_limiter, "last_run", time.time())
    assert om._run_alerting() == {"status": "skipped", "reason": "rate_limited"}


def test_alerting_runs(monkeypatch, tmp_path):
    import backend.monitoring.alerts as alerts_mod
    monkeypatch.setattr(alerts_mod, "_ALERTS_PATH", tmp_path / "alerts.jsonl")
    monkeypatch.setattr(alerts_mod, "_COOLDOWN_STATE", str(tmp_path / "cd.json"))
    monkeypatch.setattr(om._alerting_limiter, "last_run", 0.0)
    result = om._run_alerting()
    assert result["status"] == "ok"
    assert "alerts_fired" in result


def test_metrics_worker_records_campaign_metrics(isolated, monkeypatch):
    """The metrics-ingestion worker persists per-campaign rows with product
    attribution and prorated spend."""
    cid = f"dry_{uuid.uuid4().hex[:8]}"
    artifact = om._CampaignArtifact(
        campaign_id=cid, adgroup_id="ag", ad_ids=["a"], product="Attr Widget",
        hook="h", angle="a", phase="DROPSHIP", estimated_roas=2.0, budget=86.4,
    )
    om._campaign_artifacts[cid] = artifact
    om._campaign_platforms[cid] = "tiktok"
    om._campaign_last_metric_ts.pop(cid, None)
    # A Meta campaign must not be sent to TikTok's report or get its ROAS.
    meta_cid = f"m_{uuid.uuid4().hex[:8]}"
    om._campaign_artifacts[meta_cid] = om._CampaignArtifact(
        campaign_id=meta_cid, adgroup_id="ag", ad_ids=["a"], product="Meta Widget",
        hook="h", angle="a", phase="DROPSHIP", estimated_roas=2.0, budget=86.4,
    )
    om._campaign_platforms[meta_cid] = "meta"
    asked = []

    def fake_roas(ids):
        asked.extend(ids)
        return {i: 2.5 for i in ids}

    monkeypatch.setattr("backend.integrations.tiktok_ads.fetch_roas", fake_roas)
    # The real emitter publishes to Redis.
    monkeypatch.setattr("backend.events.emitter.emit_metrics_ingested", lambda *_: None)
    try:
        result = om._run_metrics_ingestion()
        assert result["status"] == "ok"
        assert meta_cid not in asked
        assert not [r for r in cm._read_rows() if r["campaign_id"] == meta_cid]
        rows = [r for r in cm._read_rows() if r["campaign_id"] == cid]
        assert len(rows) == 1
        row = rows[0]
        assert row["product"] == "Attr Widget"
        assert row["platform"] == "tiktok"
        # First observation assumes a 1h window: 86.4/day → 3.6 spend
        assert row["spend_usd"] == pytest.approx(3.6, rel=0.05)
        assert row["revenue_usd"] == pytest.approx(9.0, rel=0.05)
    finally:
        for c in (cid, meta_cid):
            om._campaign_artifacts.pop(c, None)
            om._campaign_platforms.pop(c, None)
            om._campaign_last_metric_ts.pop(c, None)


def test_budget_scaling_worker_cannot_mirror_shadow_budget(isolated, monkeypatch):
    cid = f"c_{uuid.uuid4().hex[:8]}"
    cm.record_metric(cid, "tiktok", "Shadow Widget", spend_usd=50.0, revenue_usd=150.0)
    monkeypatch.setattr(bs, "_current_budgets", lambda: {cid: 40.0})
    proposals = bs.compute_scaling_decisions(shadow_simulation=True)
    assert proposals[0]["action"] == "scale_up"
    assert proposals[0]["new_budget"] == 48.0
    monkeypatch.setattr(bs, "compute_scaling_decisions", lambda: proposals)
    monkeypatch.setattr(om._budget_scaling_limiter, "last_run", 0.0)
    monkeypatch.setenv("BUDGET_APPLY_LIVE", "true")
    calls = []
    monkeypatch.setattr("backend.integrations.tiktok_ads.scale_budget",
                        lambda *args, **kwargs: calls.append(args) or True)
    om._campaign_artifacts[cid] = om._CampaignArtifact(
        campaign_id=cid, adgroup_id="ag", ad_ids=["a"], product="Shadow Widget",
        hook="h", angle="a", phase="DROPSHIP", estimated_roas=2.0, budget=40.0,
    )
    try:
        result = om._run_budget_scaling()
        assert result["status"] == "ok"
        assert om._campaign_artifacts[cid].budget == 40.0
        assert calls == []
    finally:
        om._campaign_artifacts.pop(cid, None)


@pytest.mark.parametrize("revenue, budget_after, expected", [
    (5.0, 0.0, "pause"),    # ROAS 0.1 -> kill
    (40.0, 20.0, "cut"),    # ROAS 0.8 -> scale_down
])
def test_budget_scaling_worker_still_stops_and_cuts_losing_campaigns(
        isolated, monkeypatch, revenue, budget_after, expected):
    cid = f"c_{uuid.uuid4().hex[:8]}"
    cm.record_metric(cid, "meta", "Losing Widget", spend_usd=50.0, revenue_usd=revenue)
    monkeypatch.setattr(bs, "_current_budgets", lambda: {cid: 40.0})
    monkeypatch.setattr(om._budget_scaling_limiter, "last_run", 0.0)
    monkeypatch.setenv("BUDGET_APPLY_LIVE", "true")
    calls = []
    monkeypatch.setattr("backend.integrations.meta_ads_client.pause_campaign",
                        lambda c: calls.append(("pause", c)) or True)
    monkeypatch.setattr("backend.integrations.meta_ads_client.update_ad_set_budget",
                        lambda asid, new, current_budget=0.0: calls.append(("cut", asid)) or True)
    om._campaign_artifacts[cid] = om._CampaignArtifact(
        campaign_id=cid, adgroup_id="adset-1", ad_ids=["a"], product="Losing Widget",
        hook="h", angle="a", phase="DROPSHIP", estimated_roas=2.0, budget=40.0,
    )
    try:
        assert om._run_budget_scaling()["status"] == "ok"
        assert (expected, cid if expected == "pause" else "adset-1") in calls
        assert om._campaign_artifacts[cid].budget == budget_after
    finally:
        om._campaign_artifacts.pop(cid, None)
