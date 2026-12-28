"""Measurement and control fixes for the dropship path.

Covers: spend logged once (lifetime totals → increments), placeholder spend
never logged, real sales attributed to dropship campaigns, margin-aware
kill/boost thresholds, boost cool-down and saved budgets, kills that always
actuate, boosts held to the profit cap, the gate counting running budgets,
and the operator's own picks driving onboarding launches."""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _private_metric_log(monkeypatch, tmp_path):
    """Each test gets its own metric log (cursors are reset by conftest)."""
    from backend.metrics import campaign_metrics as cm
    monkeypatch.setattr(cm, "_METRICS_PATH", tmp_path / "campaign_metrics.jsonl")
    monkeypatch.setattr(cm, "_CURSORS_PATH", tmp_path / "campaign_metric_cursors.json")
    cm._perf_cache.invalidate()
    yield
    cm._perf_cache.invalidate()


def _verdict(product, confidence=0.9, retail=29.0, landed=10.0, green=True):
    return {"product": product, "confidence": confidence, "ready_for_creation": green,
            "margin": {"net_margin_pct": 25.0, "margin_status": "profitable"},
            "supplier": {"supplier": "cj_dropshipping", "landed_cost": landed},
            "retail_price": retail}


# ── spend logged once ────────────────────────────────────────────────────────

class TestLifetimeTotals:
    def test_repeated_reads_log_only_the_increase(self):
        from backend.metrics import campaign_metrics as cm
        assert cm.record_lifetime_totals("c1", "meta", "Lamp", spend=5.0, clicks=10)
        # Same totals again: nothing new.
        assert cm.record_lifetime_totals("c1", "meta", "Lamp", spend=5.0, clicks=10) is None
        cm.record_lifetime_totals("c1", "meta", "Lamp", spend=12.5, clicks=25)
        perf = {p["campaign_id"]: p for p in cm.campaign_performance(lookback_days=1)}
        assert perf["c1"]["spend"] == pytest.approx(12.5)

    def test_unread_figure_keeps_its_cursor(self):
        from backend.metrics import campaign_metrics as cm
        cm.record_lifetime_totals("c2", "meta", spend=8.0, revenue=0.0, conversions=0)
        # Spend not read this time (platform down): only the sale is logged.
        cm.record_lifetime_totals("c2", "meta", spend=None, revenue=29.0, conversions=1)
        cm.record_lifetime_totals("c2", "meta", spend=10.0, revenue=29.0, conversions=1)
        perf = {p["campaign_id"]: p for p in cm.campaign_performance(lookback_days=1)}
        assert perf["c2"]["spend"] == pytest.approx(10.0)
        assert perf["c2"]["revenue"] == pytest.approx(29.0)
        assert perf["c2"]["conversions"] == 1

    def test_placeholder_meta_spend_is_never_logged(self, monkeypatch):
        from backend.metrics import campaign_metrics as cm
        from backend.integrations import meta_ads_client
        monkeypatch.setattr(meta_ads_client, "get_ad_spend", lambda last_n_minutes=0: {
            "source": "fallback", "campaigns": [{"campaign_id": "camp_1", "spend": 40.0}]})
        assert cm.ingest_campaign_metrics()["status"] == "skipped"
        assert cm.campaign_performance(lookback_days=1) == []

    def test_live_meta_ingest_twice_counts_once(self, monkeypatch):
        from backend.metrics import campaign_metrics as cm
        from backend.integrations import meta_ads_client
        monkeypatch.setattr(meta_ads_client, "get_ad_spend", lambda last_n_minutes=0: {
            "source": "live", "campaigns": [{"campaign_id": "m1", "spend": 7.0}]})
        monkeypatch.setattr(meta_ads_client, "get_campaign_lifetime_insights",
                            lambda ids: {"m1": {"spend": 7.0, "clicks": 3, "impressions": 900}})
        assert cm.ingest_campaign_metrics()["status"] == "ok"
        assert cm.ingest_campaign_metrics()["status"] == "ok"
        perf = {p["campaign_id"]: p for p in cm.campaign_performance(lookback_days=1)}
        assert perf["m1"]["spend"] == pytest.approx(7.0)


# ── real sales attributed to dropship campaigns ──────────────────────────────

class TestDropshipPerformance:
    def test_spend_and_sales_are_recorded_per_campaign(self, monkeypatch):
        from backend.dropship import launch_policy as policy, performance
        from backend.metrics import campaign_metrics as cm
        policy.record_launch("Lamp", [
            {"campaign_id": "m1", "platform": "meta", "budget": 5.0},
            {"campaign_id": "m2", "platform": "meta", "budget": 5.0}],
            dry_run=False, catalog_product_id="lamp-1")
        policy.record_launch("Dry", [{"campaign_id": "dry_tt_1", "platform": "tiktok"}],
                             dry_run=True, catalog_product_id="dry-1")
        from backend.integrations import meta_ads_client
        monkeypatch.setattr(meta_ads_client, "get_campaign_lifetime_insights", lambda ids: {
            "m1": {"spend": 9.0, "clicks": 30, "impressions": 2000},
            "m2": {"spend": 3.0, "clicks": 10, "impressions": 900}})
        monkeypatch.setattr(performance, "product_sales",
                            lambda pid, since: (4, 116.0) if pid == "lamp-1" else (0, 0.0))

        result = performance.collect_dropship_metrics()
        assert result["status"] == "ok" and result["campaigns"] == 2
        perf = {p["campaign_id"]: p for p in cm.campaign_performance(lookback_days=1)}
        assert set(perf) == {"m1", "m2"}
        # Sales split by spend share (3:1).
        assert perf["m1"]["conversions"] == 3 and perf["m2"]["conversions"] == 1
        assert perf["m1"]["revenue"] == pytest.approx(87.0)
        assert perf["m1"]["spend"] == pytest.approx(9.0)

        # A second pull with nothing new adds nothing.
        performance.collect_dropship_metrics()
        perf = {p["campaign_id"]: p for p in cm.campaign_performance(lookback_days=1)}
        assert perf["m1"]["spend"] == pytest.approx(9.0)
        assert perf["m1"]["conversions"] == 3

    def test_nothing_live_means_nothing_recorded(self):
        from backend.dropship import performance
        assert performance.collect_dropship_metrics()["status"] == "skipped"


# ── margin-aware decisions ───────────────────────────────────────────────────

class TestThresholds:
    def test_economics_from_verdict(self):
        from backend.dropship.launch_policy import unit_economics
        e = unit_economics(_verdict("Lamp", retail=40.0, landed=14.0))
        # 40 - 14 - (1.16 + 0.30) = 24.54 gross per sale
        assert e["gross_per_sale"] == pytest.approx(24.54)
        assert e["breakeven_roas"] == pytest.approx(40.0 / 24.54, rel=1e-3)
        assert unit_economics(_verdict("X", landed=0.0))["breakeven_roas"] is None

    def test_thresholds_follow_the_margin(self):
        from backend.optimization.campaign_ranking import thresholds
        default = thresholds(None)
        assert default["kill_spend_no_sale"] == 15.0
        assert default["trial_min_roas"] == 1.0 and default["winner_roas"] == 1.5
        thin = thresholds({"gross_per_sale": 24.54, "breakeven_roas": 1.63})
        assert thin["kill_spend_no_sale"] == pytest.approx(24.54)
        assert thin["trial_min_roas"] == pytest.approx(1.63)
        assert thin["winner_roas"] == pytest.approx(1.956)

    def test_roas_that_loses_money_is_not_a_winner(self):
        from backend.optimization.campaign_ranking import trial_decision
        now = 1_000_000.0
        econ = {"gross_per_sale": 12.0, "breakeven_roas": 2.4}
        perf = {"spend": 20.0, "revenue": 36.0, "conversions": 2}  # ROAS 1.8 < breakeven
        assert trial_decision(perf, now - 3600, 10.0, now, econ)[0] == "maintain"
        old = now - 80 * 3600
        assert trial_decision(perf, old, 10.0, now, econ)[0] == "kill"


class TestBoostRules:
    def test_boost_waits_for_the_interval(self):
        from backend.optimization.campaign_ranking import trial_decision
        now = 1_000_000.0
        perf = {"spend": 20.0, "revenue": 60.0, "conversions": 3}
        assert trial_decision(perf, now - 3600, 10.0, now,
                              last_boost_ts=now - 2 * 3600)[0] == "maintain"
        action, budget, _ = trial_decision(perf, now - 3600, 13.0, now,
                                           last_boost_ts=now - 25 * 3600)
        assert action == "scale_up" and budget == pytest.approx(16.9)

    def test_boost_held_to_the_profit_cap(self, monkeypatch):
        from backend.optimization import budget_scaling as bs
        monkeypatch.setattr("backend.risk.profit_budget.daily_cap", lambda: 12.0)
        monkeypatch.setattr("backend.dropship.launch_policy.committed_daily_budget",
                            lambda: 10.0)
        decisions = [
            {"campaign_id": "a", "action": "scale_up", "rank": 1, "current_budget": 5.0,
             "new_budget": 6.5, "reason": "winner"},
            {"campaign_id": "b", "action": "scale_up", "rank": 2, "current_budget": 5.0,
             "new_budget": 6.5, "reason": "winner"}]
        bs._fit_boosts_to_cap(decisions)
        assert decisions[0]["action"] == "scale_up"
        assert decisions[0]["new_budget"] == pytest.approx(6.5)
        assert decisions[1]["action"] == "scale_up"
        assert decisions[1]["new_budget"] == pytest.approx(5.5)
        monkeypatch.setattr("backend.dropship.launch_policy.committed_daily_budget",
                            lambda: 12.0)
        held = [dict(decisions[0], new_budget=6.5, action="scale_up")]
        bs._fit_boosts_to_cap(held)
        assert held[0]["action"] == "maintain" and held[0]["new_budget"] == 5.0


class TestActuation:
    def test_kill_is_actuated_and_saved_and_boost_is_never_sent(self, monkeypatch):
        monkeypatch.setenv("BUDGET_APPLY_LIVE", "true")
        from backend.dropship import launch_policy as policy
        from backend.optimization import budget_scaling as bs
        policy.record_launch("Mug", [{"campaign_id": "t1", "platform": "tiktok",
                                      "budget": 10.0}], dry_run=False)
        paused, scaled = [], []
        monkeypatch.setattr("backend.integrations.tiktok_ads._DRY_RUN", False)  # a real pause
        monkeypatch.setattr("backend.integrations.tiktok_ads.pause_campaign",
                            lambda cid: paused.append(cid) or True)
        monkeypatch.setattr("backend.integrations.tiktok_ads.scale_budget",
                            lambda *a, **kw: scaled.append(a) or True)
        result = bs.apply_scaling_decisions([
            {"campaign_id": "t1", "platform": "tiktok", "action": "kill",
             "source": "dropship_trial", "decision_mode": "automatic_reduction",
             "current_budget": 10.0, "new_budget": 0.0,
             "reason": "no sales after $15.00 spent"},
            {"campaign_id": "t2", "platform": "tiktok", "action": "scale_up",
             "source": "dropship_trial", "current_budget": 10.0, "new_budget": 13.0,
             "reason": "winner"}])
        assert paused == ["t1"] and scaled == []
        assert result["actuated"] == 1
        camp = policy.launch_history()[0]["campaigns"][0]
        assert camp["status"] == "killed" and camp["budget"] == 0.0
        assert policy.committed_daily_budget() == 0.0

    def test_winner_boost_is_held_for_review(self, monkeypatch):
        from backend.optimization import budget_scaling as bs
        d = {"campaign_id": "w1", "action": "scale_up", "current_budget": 10.0,
             "new_budget": 13.0, "reason": "winner", "source": "dropship_trial"}
        bs._hold_dropship_increase(d, shadow_simulation=False)
        assert d["action"] == "maintain" and d["new_budget"] == 10.0
        assert d["recommended_budget"] == 13.0
        assert d["decision_mode"] == "review_required"
        assert d["execution_authorized"] is False
        k = {"campaign_id": "l1", "action": "kill", "current_budget": 10.0,
             "new_budget": 0.0, "reason": "loser", "source": "dropship_trial"}
        bs._hold_dropship_increase(k, shadow_simulation=False)
        assert k["decision_mode"] == "automatic_reduction" and k["execution_authorized"]


class TestGateCountsRunningBudgets:
    def test_running_campaigns_use_up_the_cap(self, monkeypatch, live_approved):
        from core.risk.global_risk_engine import GlobalRiskEngine
        import backend.risk.gate as gate_mod
        engine = GlobalRiskEngine(max_daily_spend=10_000.0)
        monkeypatch.setattr(gate_mod, "_engine", lambda: engine)
        monkeypatch.setattr(gate_mod, "_capital_context", lambda: (1000.0, 1000.0))
        monkeypatch.setattr("backend.risk.profit_budget.realized_profit",
                            lambda: {"net_profit": 0.0})
        monkeypatch.delenv("DROPSHIP_BASE_DAILY_CAP", raising=False)
        from backend.dropship import launch_policy as policy
        # Yesterday's launch has left the 24h spend log but still runs $10/day.
        policy.record_launch("Lamp", [{"campaign_id": "t9", "platform": "tiktok",
                                       "budget": 10.0}], dry_run=False)
        policy.record_launch("Dry", [{"campaign_id": "dry_x", "budget": 10.0}], dry_run=True)
        assert engine.today_spend() == 0.0
        assert policy.committed_daily_budget() == 10.0
        verdict = gate_mod.check_spend(10.0)
        assert verdict["allowed"] is False
        assert verdict["triggered_cap"] == "profit_budget"
        # Once killed, its budget frees up again.
        policy.update_campaign("t9", status="killed", budget=0.0)
        assert gate_mod.check_spend(10.0)["allowed"] is True


# ── operator picks drive the launch ──────────────────────────────────────────

class TestSelectedProducts:
    def test_only_picked_products_are_ranked_and_top_launches(self, monkeypatch):
        monkeypatch.setenv("DROPSHIP_REQUIRE_APPROVAL", "false")  # launch without the approval step
        scores = {"Alpha": 0.7, "Beta": 0.95}
        monkeypatch.setattr("backend.validation.validate_product",
                            lambda name: _verdict(name, scores[name]))
        monkeypatch.setattr("backend.discovery.discover_products",
                            lambda **kw: pytest.fail("discovery must not run for picks"))
        launched = []
        monkeypatch.setattr("backend.dropship.launch_candidate",
                            lambda top, **kw: launched.append(top["product"])
                            or {"product": top["product"], "launch_status": "ok",
                                "campaigns": []})
        from backend.dropship import run_selected_products
        summary = run_selected_products(["Alpha", "Beta", "Alpha"], budget_daily=10.0)
        assert summary["picked"] == ["Alpha", "Beta"]
        assert launched == ["Beta"]
        assert [r["product"] for r in summary["ranking"]] == ["Beta", "Alpha"]

    def test_no_picks_launches_nothing(self):
        from backend.dropship import run_selected_products
        assert run_selected_products([])["reason"] == "no_products_picked"

    def test_onboarding_step4_launches_the_picks(self, monkeypatch):
        seen = {}

        def fake_run(products, budget_daily=10.0, platforms=None):
            seen["products"] = list(products)
            seen["budget"] = budget_daily
            return {"status": "pending_approval", "proposal": {"product": products[0]},
                    "ranking": [], "launches": [], "launched": 0}

        monkeypatch.setattr("backend.dropship.run_selected_products", fake_run)
        from api.onboarding import router
        app = FastAPI()
        app.include_router(router, prefix="/api/onboarding")
        client = TestClient(app)
        sid = client.post("/api/onboarding/start").json()["session_id"]
        client.post("/api/onboarding/step/1/store-info", json={
            "session_id": sid, "store_info": {"business_name": "S", "store_type": "generic",
                                              "budget_daily": 10.0}})
        client.post(f"/api/onboarding/step/{sid}/complete")
        resp = client.post("/api/onboarding/step/4/launch",
                           json={"session_id": sid, "product_ids": ["Desk Lamp"]})
        assert resp.status_code == 200
        assert seen == {"products": ["Desk Lamp"], "budget": 10.0}
        assert resp.json()["result_status"] == "pending_approval"


class TestLiveOnlyPlatforms:
    def test_default_platforms_from_env(self, monkeypatch):
        from backend.dropship import default_platforms
        monkeypatch.setenv("DROPSHIP_PLATFORMS", "meta")
        assert default_platforms() == ("meta",)
        monkeypatch.delenv("DROPSHIP_PLATFORMS")
        assert default_platforms() == ("tiktok", "meta")


# ── no exception text in API responses ───────────────────────────────────────

class TestPublicResponses:
    def test_approval_response_drops_messages(self):
        from api.dropship_dashboard import _public_approval
        out = _public_approval({"status": "error", "launch": {
            "product": "Lamp", "launch_status": "error", "error": "Traceback /srv/secret",
            "campaigns": [{"campaign_id": "c1", "platform": "meta", "status": "failed",
                           "error": "token abc expired at /srv/x"}]}})
        assert "Traceback" not in str(out) and "/srv" not in str(out)
        assert out["launch"]["campaigns"] == [{"campaign_id": "c1", "platform": "meta",
                                               "status": "failed"}]

    def test_profit_read_failure_reports_a_code_only(self, monkeypatch):
        from backend.risk import profit_budget as pb
        def boom(*a, **kw):
            raise RuntimeError("db at /srv/secret/marketos.db is locked")
        monkeypatch.setattr(pb, "_real_ad_spend", boom)
        monkeypatch.setattr("backend.data.repositories.order_repository.order_repository.orders_by_status",
                            boom, raising=False)
        profit = pb.realized_profit()
        assert "/srv" not in str(profit)
        from api.dropship_dashboard import _public_budget
        public = _public_budget(pb.budget_status())
        assert "/srv" not in str(public) and "error" not in public["profit"]


# ── financial review (PR 581): unknown spend, crash-safe cursors ─────────────

class TestUnknownSpendKeepsBaseCap:
    def test_absent_log_with_a_paid_order_keeps_ten_dollars(self, monkeypatch):
        monkeypatch.delenv("DROPSHIP_BASE_DAILY_CAP", raising=False)
        import backend.risk.profit_budget as pb
        monkeypatch.setattr(pb, "_order_profit", lambda: (1000.0, 10.0, 29.3, 1))
        # No metric log at all: spend is unknown, not zero.
        profit = pb.realized_profit()
        assert profit["error"] and profit["net_profit"] == 0.0
        assert pb.daily_cap() == 10.0

    def test_initialised_log_and_fresh_readings_let_profit_count(self, monkeypatch):
        monkeypatch.delenv("DROPSHIP_BASE_DAILY_CAP", raising=False)
        import backend.risk.profit_budget as pb
        from backend.dropship import launch_policy as policy
        from backend.metrics import campaign_metrics as cm
        policy.record_launch("Lamp", [{"campaign_id": "m1", "platform": "meta",
                                       "budget": 10.0}], dry_run=False)
        cm.record_lifetime_totals("m1", "meta", spend=40.0, account="")
        monkeypatch.setattr(pb, "_order_profit", lambda: (1000.0, 10.0, 29.3, 1))
        assert pb.realized_profit()["net_profit"] == pytest.approx(920.7)
        assert pb.daily_cap() == pytest.approx(138.1)

    def test_real_campaign_never_read_keeps_base(self, monkeypatch):
        monkeypatch.delenv("DROPSHIP_BASE_DAILY_CAP", raising=False)
        import backend.risk.profit_budget as pb
        from backend.dropship import launch_policy as policy
        from backend.metrics import campaign_metrics as cm
        cm.record_lifetime_totals("other", "meta", spend=1.0, account="")  # log exists
        policy.record_launch("Lamp", [{"campaign_id": "m2", "platform": "meta",
                                       "budget": 10.0}], dry_run=False)
        monkeypatch.setattr(pb, "_order_profit", lambda: (1000.0, 10.0, 29.3, 1))
        assert pb.daily_cap() == 10.0

    def test_stale_reading_for_a_running_campaign_keeps_base(self, monkeypatch):
        monkeypatch.delenv("DROPSHIP_BASE_DAILY_CAP", raising=False)
        monkeypatch.setenv("DROPSHIP_SPEND_MAX_AGE_S", "60")
        import time as _t
        import backend.risk.profit_budget as pb
        from backend.dropship import launch_policy as policy
        from backend.metrics import campaign_metrics as cm
        policy.record_launch("Lamp", [{"campaign_id": "m3", "platform": "meta",
                                       "budget": 10.0}], dry_run=False)
        cm.record_lifetime_totals("m3", "meta", spend=5.0, account="")
        real_time = _t.time
        monkeypatch.setattr("backend.metrics.campaign_metrics.time.time", lambda: real_time() + 3600)
        monkeypatch.setattr(pb, "_order_profit", lambda: (1000.0, 10.0, 29.3, 1))
        assert pb.daily_cap() == 10.0


class TestCrashSafeCursors:
    def _spend_rows(self):
        from backend.metrics import campaign_metrics as cm
        return [(r["campaign_id"], r["platform"], r["spend_usd"]) for r in cm._read_rows()]

    def test_crash_after_append_does_not_log_twice(self, monkeypatch):
        from backend.metrics import campaign_metrics as cm
        real_locked = cm._locked_cursors
        calls = {"n": 0}

        def crashing_locked():
            cm_ctx = real_locked()

            class Wrap:
                def __enter__(self):
                    data, save = cm_ctx.__enter__()

                    def save2(d):
                        calls["n"] += 1
                        if calls["n"] == 2:   # the save after the append
                            raise OSError("crash")
                        save(d)
                    return data, save2

                def __exit__(self, *a):
                    return cm_ctx.__exit__(*a)
            return Wrap()

        monkeypatch.setattr(cm, "_locked_cursors", crashing_locked)
        assert cm.record_lifetime_totals("shared", "meta", spend=9.0, account="") is None
        monkeypatch.setattr(cm, "_locked_cursors", real_locked)
        assert cm.record_lifetime_totals("shared", "meta", spend=9.0, account="") is None
        assert self._spend_rows() == [("shared", "meta", 9.0)]
        cm.record_lifetime_totals("shared", "meta", spend=11.0, account="")
        assert sum(s for _, _, s in self._spend_rows()) == pytest.approx(11.0)

    def test_crash_before_append_is_replayed_once(self, monkeypatch):
        from backend.metrics import campaign_metrics as cm
        real_append = cm._append_observation
        monkeypatch.setattr(cm, "_append_observation", lambda row: False)
        assert cm.record_lifetime_totals("c9", "meta", spend=9.0, account="") is None
        assert self._spend_rows() == []
        monkeypatch.setattr(cm, "_append_observation", real_append)
        # Next reading: the pending 9 is written first, then only the new 3.
        cm.record_lifetime_totals("c9", "meta", spend=12.0, account="")
        assert self._spend_rows() == [("c9", "meta", 9.0), ("c9", "meta", 3.0)]

    def test_replayed_row_written_twice_counts_once(self):
        from backend.metrics import campaign_metrics as cm
        for _ in range(2):
            cm.record_metric("c8", "meta", "", 9.0, obs_id="abc")
        assert self._spend_rows() == [("c8", "meta", 9.0)]

    def test_same_bare_id_on_two_platforms_keeps_separate_cursors(self):
        from backend.metrics import campaign_metrics as cm
        cm.record_lifetime_totals("shared", "meta", spend=9.0, account="act1")
        cm.record_lifetime_totals("shared", "tiktok", spend=4.0, account="adv1")
        assert self._spend_rows() == [("shared", "meta", 9.0), ("shared", "tiktok", 4.0)]

    def test_corrupt_cursor_state_writes_nothing_and_blocks_profit(self, monkeypatch):
        monkeypatch.delenv("DROPSHIP_BASE_DAILY_CAP", raising=False)
        from backend.metrics import campaign_metrics as cm
        import backend.risk.profit_budget as pb
        cm.record_lifetime_totals("c7", "meta", spend=5.0, account="")
        cm._CURSORS_PATH.write_text("{not json")
        assert cm.record_lifetime_totals("c7", "meta", spend=6.0, account="") is None
        assert self._spend_rows() == [("c7", "meta", 5.0)]
        monkeypatch.setattr(pb, "_order_profit", lambda: (1000.0, 10.0, 29.3, 1))
        assert pb.daily_cap() == 10.0

    def test_windows_lock_path(self, monkeypatch):
        import sys
        import types
        from backend.metrics import campaign_metrics as cm
        locked = []
        fake = types.SimpleNamespace(LK_LOCK=1, LK_UNLCK=0,
                                     locking=lambda fd, mode, n: locked.append(mode))
        monkeypatch.setitem(sys.modules, "fcntl", None)
        monkeypatch.setitem(sys.modules, "msvcrt", fake)
        assert cm.record_lifetime_totals("w1", "meta", spend=2.0, account="")
        assert locked and locked[0] == 1 and locked[-1] == 0


class TestScopedRanking:
    def test_results_on_another_platform_get_no_decision(self):
        from backend.dropship import launch_policy as policy
        from backend.optimization import campaign_ranking as cr
        policy.record_launch("Mug", [{"campaign_id": "x1", "platform": "meta",
                                      "budget": 10.0}], dry_run=True)
        perfs = [{"campaign_id": "x1", "platform": "tiktok", "product": "Mug", "spend": 20.0,
                  "revenue": 0.0, "roas": 0.0, "conversions": 0, "profit": -20.0}]
        assert cr.rank_dropship_decisions(perfs, {}) == []

    def test_one_id_launched_for_two_products_gets_no_decision(self):
        from backend.dropship import launch_policy as policy
        from backend.optimization import campaign_ranking as cr
        policy.record_launch("Mug", [{"campaign_id": "x2", "platform": "meta",
                                      "budget": 10.0}], dry_run=True)
        policy.record_launch("Lamp", [{"campaign_id": "x2", "platform": "meta",
                                       "budget": 10.0}], dry_run=True)
        perfs = [{"campaign_id": "x2", "platform": "meta", "product": "Mug", "spend": 20.0,
                  "revenue": 0.0, "roas": 0.0, "conversions": 0, "profit": -20.0}]
        assert cr.rank_dropship_decisions(perfs, {}) == []
