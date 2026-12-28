"""Tests for the safe-launch fixes (Dec 2026):

* CJ orders always carry the three required fields (customer name,
  shipping method, ship-from country), use a variant id, and never pay.
* Real ad spend is held to a $10/day cap that grows only at 15% of profit.
* The kill switch survives a restart; releasing it needs the operator token.
* The dropship cycle launches only the top fully validated product, never
  while a trial runs, and stages real-money launches for approval.
* Campaigns are ranked by results: winners boosted, losers killed fast,
  winning hooks/angles reused.
* The price check can fail.
"""
import pytest


@pytest.fixture(autouse=True)
def _owner_default_cap(monkeypatch):
    """These tests check the owner's $10 starting cap, not the suite-wide test value."""
    monkeypatch.delenv("DROPSHIP_BASE_DAILY_CAP", raising=False)


# ── CJ orders ────────────────────────────────────────────────────────────────

def _cj_order(**shipping_overrides):
    shipping = {"name": "Ana Ruiz", "line1": "1 Main St", "city": "Austin",
                "state": "TX", "postal_code": "78701", "country": "US"}
    shipping.update(shipping_overrides)
    return {"order_id": "ord_1", "supplier_product_id": "pid_1", "qty": 2,
            "shipping": shipping}


class TestCJOrderPayload:
    def test_complete_order_has_the_three_required_fields(self, monkeypatch):
        monkeypatch.delenv("CJ_PAY_TYPE", raising=False)
        monkeypatch.delenv("CJ_ORDER_SANDBOX", raising=False)
        from backend.validation.suppliers import build_cj_order_payload
        payload, missing = build_cj_order_payload(
            _cj_order(), vid="vid_9", logistic_name="CJPacket Ordinary", from_country="cn")
        assert missing == []
        assert payload["shippingCustomerName"] == "Ana Ruiz"
        assert payload["logisticName"] == "CJPacket Ordinary"
        assert payload["fromCountryCode"] == "CN"
        assert payload["products"] == [{"vid": "vid_9", "quantity": 2}]
        # Defaults: create the order only (no balance payment), sandbox.
        assert payload["payType"] == 3
        assert payload["isSandbox"] == 1

    def test_customer_name_falls_back_to_order_customer_name(self):
        from backend.validation.suppliers import build_cj_order_payload
        order = _cj_order(name="")
        order["customer_name"] = "Luis Paz"
        payload, missing = build_cj_order_payload(
            order, vid="v", logistic_name="L", from_country="CN")
        assert missing == []
        assert payload["shippingCustomerName"] == "Luis Paz"

    def test_missing_required_fields_are_listed(self):
        from backend.validation.suppliers import build_cj_order_payload
        _, missing = build_cj_order_payload(
            _cj_order(name="", country="United States"), vid="",
            logistic_name="", from_country="")
        for field in ("shippingCustomerName", "logisticName", "fromCountryCode",
                      "shippingCountryCode", "products.vid"):
            assert field in missing

    def test_balance_payment_only_when_explicitly_enabled(self, monkeypatch):
        from backend.validation.suppliers import build_cj_order_payload
        monkeypatch.setenv("CJ_PAY_TYPE", "1")  # deprecated page payment → ignored
        payload, _ = build_cj_order_payload(_cj_order(), vid="v", logistic_name="L",
                                            from_country="CN")
        assert payload["payType"] == 3
        monkeypatch.setenv("CJ_PAY_TYPE", "2")
        monkeypatch.setenv("CJ_ORDER_SANDBOX", "false")
        payload, _ = build_cj_order_payload(_cj_order(), vid="v", logistic_name="L",
                                            from_country="CN")
        assert payload["payType"] == 2 and payload["isSandbox"] == 0


class _Resp:
    def __init__(self, data):
        self._data = data

    def raise_for_status(self):
        pass

    def json(self):
        return {"data": self._data}


@pytest.fixture
def _cj_live(monkeypatch):
    monkeypatch.setenv("CJ_API_KEY", "fake")
    monkeypatch.setenv("CJ_EMAIL", "ops@example.com")
    monkeypatch.delenv("CJ_DEFAULT_LOGISTIC_NAME", raising=False)
    monkeypatch.delenv("CJ_FROM_COUNTRY_CODE", raising=False)
    import backend.validation.suppliers as sup_mod
    monkeypatch.setattr(sup_mod, "_cj_token_manager", sup_mod._CJTokenManager())
    monkeypatch.setattr(sup_mod._cj_token_manager, "access_token", lambda: "tok")
    return sup_mod


class TestCJLiveOrder:
    def test_resolves_vid_picks_cheapest_shipping_and_uses_v2(self, monkeypatch, _cj_live):
        posts = []

        def fake_get(url, **kw):
            if url.endswith("/product/variant/query"):
                assert kw["params"] == {"pid": "pid_1"}
                return _Resp([{"vid": "vid_A", "pid": "pid_1"}])
            return _Resp({"list": []})  # no existing order

        def fake_post(url, **kw):
            posts.append((url, kw["json"]))
            if url.endswith("/logistic/freightCalculate"):
                return _Resp([{"logisticName": "Slow", "logisticPrice": 9.0},
                              {"logisticName": "CJPacket", "logisticPrice": 3.5}])
            return _Resp({"orderId": "cj_123"})

        monkeypatch.setattr("requests.get", fake_get)
        monkeypatch.setattr("requests.post", fake_post)
        result = _cj_live.CJDropshippingClient()._live_place_order(_cj_order())
        assert result["status"] == "ok" and result["supplier_order_id"] == "cj_123"
        assert result["paid"] is False and result["sandbox"] is True
        create_url, body = posts[-1]
        assert create_url.endswith("/shopping/order/createOrderV2")
        assert body["products"][0]["vid"] == "vid_A"
        assert body["logisticName"] == "CJPacket"
        assert body["fromCountryCode"] == "CN"
        assert body["shippingCustomerName"] == "Ana Ruiz"

    def test_refuses_to_submit_without_customer_name(self, monkeypatch, _cj_live):
        monkeypatch.setenv("CJ_DEFAULT_LOGISTIC_NAME", "CJPacket")
        created = []
        monkeypatch.setattr("requests.get", lambda url, **kw: _Resp({"list": []}))

        def fake_post(url, **kw):
            if url.endswith("createOrderV2"):
                created.append(kw)
            return _Resp([])

        monkeypatch.setattr("requests.post", fake_post)
        result = _cj_live.CJDropshippingClient()._live_place_order(_cj_order(name=""))
        assert created == []
        assert result["status"] == "error"
        assert "shippingCustomerName" in result["error"]

    def test_refuses_without_any_shipping_method(self, monkeypatch, _cj_live):
        monkeypatch.setattr("requests.get", lambda url, **kw: _Resp({"list": []}))
        monkeypatch.setattr("requests.post", lambda url, **kw: _Resp([]))
        result = _cj_live.CJDropshippingClient()._live_place_order(_cj_order())
        assert result["status"] == "error"
        assert "logisticName" in result["error"]


# ── profit-based daily cap ───────────────────────────────────────────────────

class TestProfitBudget:
    def test_cap_starts_at_ten_and_grows_at_fifteen_percent(self, monkeypatch):
        monkeypatch.delenv("DROPSHIP_BASE_DAILY_CAP", raising=False)
        monkeypatch.delenv("DROPSHIP_PROFIT_BUDGET_SHARE", raising=False)
        from backend.risk.profit_budget import daily_cap
        assert daily_cap(0.0) == 10.0
        assert daily_cap(-500.0) == 10.0
        assert daily_cap(50.0) == 10.0      # 15% of 50 = 7.50 < base
        assert daily_cap(1000.0) == 150.0   # 15% of 1000

    def test_profit_error_falls_back_to_base(self, monkeypatch):
        import backend.risk.profit_budget as pb
        monkeypatch.setattr(pb, "_order_profit",
                            lambda: (_ for _ in ()).throw(RuntimeError("db down")))
        assert pb.realized_profit()["net_profit"] == 0.0
        assert pb.daily_cap() == 10.0

    def test_dry_run_campaign_spend_is_not_counted(self, monkeypatch):
        import backend.risk.profit_budget as pb
        # Rows are increments (lifetime totals are logged as increases), so
        # real spend is their sum; dry-run campaigns never count.
        rows = [{"campaign_id": "dry_tt_1", "timestamp": 1_000, "spend_usd": 99.0},
                {"campaign_id": "c1", "timestamp": 1_000, "spend_usd": 4.0},
                {"campaign_id": "c1", "timestamp": 2_000, "spend_usd": 6.0},
                {"campaign_id": "c1", "timestamp": 90_000, "spend_usd": 5.0}]
        monkeypatch.setattr("backend.metrics.campaign_metrics._read_rows", lambda since=0.0, strict=False: rows)
        assert pb._real_ad_spend() == 15.0


class TestGateProfitCap:
    @pytest.fixture(autouse=True)
    def _engine(self, monkeypatch):
        from core.risk.global_risk_engine import GlobalRiskEngine
        import backend.risk.gate as gate_mod
        engine = GlobalRiskEngine(max_daily_spend=10_000.0)
        monkeypatch.setattr(gate_mod, "_engine", lambda: engine)
        monkeypatch.setattr(gate_mod, "_capital_context", lambda: (1000.0, 1000.0))
        monkeypatch.setattr("backend.risk.profit_budget.realized_profit",
                            lambda: {"net_profit": 0.0})
        monkeypatch.delenv("DROPSHIP_BASE_DAILY_CAP", raising=False)
        return engine

    def test_spend_capped_to_ten_dollars_a_day(self, _engine, live_approved):
        from backend.risk.gate import check_spend, record_spend
        first = check_spend(50.0)
        assert first["allowed"] is True
        assert first["adjusted_amount"] == 10.0
        assert first["triggered_cap"] == "profit_budget"
        record_spend(10.0)
        second = check_spend(5.0)
        assert second["allowed"] is False
        assert second["triggered_cap"] == "profit_budget"

    def test_cap_rises_with_profit(self, monkeypatch, _engine, live_approved):
        monkeypatch.setattr("backend.risk.profit_budget.realized_profit",
                            lambda: {"net_profit": 400.0})
        from backend.risk.gate import check_spend
        assert check_spend(100.0)["adjusted_amount"] == 60.0  # 15% of 400


# ── kill switch ──────────────────────────────────────────────────────────────

class TestKillSwitchPersistence:
    def test_kill_switch_and_spend_survive_restart(self, tmp_path, monkeypatch):
        import backend.core.persistence as persistence
        monkeypatch.setattr(persistence, "STATE_DIR", str(tmp_path))
        from core.risk.global_risk_engine import GlobalRiskEngine
        first = GlobalRiskEngine(persist_name="risk_test.json")
        first.record_spend(7.0)
        first.activate_kill_switch(reason="ops")
        restarted = GlobalRiskEngine(persist_name="risk_test.json")
        assert restarted.kill_switch_active is True
        assert restarted.today_spend() == 7.0
        assert restarted.enforce(5.0, 1000.0, 1000.0).allowed is False
        restarted.deactivate_kill_switch()
        assert GlobalRiskEngine(persist_name="risk_test.json").kill_switch_active is False


# ── launch policy ────────────────────────────────────────────────────────────

def _verdict(product, confidence=0.8, net_margin_pct=25.0, supplier_source=None, green=True):
    supplier = {"supplier": "cj_dropshipping", "landed_cost": 10.0}
    if supplier_source:
        supplier["source"] = supplier_source
    return {"product": product, "confidence": confidence, "ready_for_creation": green,
            "margin": {"net_margin_pct": net_margin_pct, "margin_status": "profitable"},
            "supplier": supplier, "retail_price": 29.0}


class TestLaunchPolicy:
    def test_ranking_puts_best_expected_results_first(self):
        from backend.dropship.launch_policy import rank_candidates
        ranked = rank_candidates(
            [_verdict("A", 0.65, 10.0), _verdict("B", 0.9, 30.0), _verdict("C", 0.7, 20.0)],
            [{"product": "A", "opportunity_score": 0.9},
             {"product": "B", "opportunity_score": 0.8},
             {"product": "C", "opportunity_score": 0.2}],
            real_money=False)
        assert [r["product"] for r in ranked] == ["B", "A", "C"]
        assert all(r["fully_validated"] for r in ranked)

    def test_real_money_requires_live_research(self):
        from backend.dropship.launch_policy import research_problems
        mock_problems = research_problems(_verdict("A"), {"source": "mock"}, real_money=True)
        assert set(mock_problems) == {"trend_signal_is_mock", "competition_data_is_mock",
                                      "supplier_quote_is_mock"}
        live = research_problems(_verdict("A", supplier_source="live"),
                                 {"source": "google_trends", "competition_source": "live"},
                                 real_money=True)
        assert live == []

    def test_no_new_launch_during_trial_or_gap(self, monkeypatch):
        from backend.dropship import launch_policy as policy
        monkeypatch.setenv("DROPSHIP_TRIAL_HOURS", "72")
        monkeypatch.setenv("DROPSHIP_MIN_LAUNCH_GAP_H", "24")
        assert policy.launch_block_reason() == ""
        policy.record_launch("A", [{"campaign_id": "c1"}], dry_run=True)
        assert policy.launch_block_reason() == "trial_in_progress"
        policy.set_product_status("A", "killed")
        assert policy.launch_block_reason() == "min_launch_gap"
        import time
        assert policy.launch_block_reason(now=time.time() + 25 * 3600) == ""

    def test_live_readiness_lists_dry_stages_and_bad_pages(self):
        from backend.dropship.launch_policy import live_readiness, _public_https
        problems = live_readiness("https://dry-run.local/products/x")
        for p in ("store_page_dry_run", "checkout_dry_run", "supplier_quotes_dry_run",
                  "supplier_orders_dry_run", "fulfillment_not_live", "page_not_public_https"):
            assert p in problems
        assert _public_https("https://shop.example.com/p/1")
        assert not _public_https("http://shop.example.com/p/1")
        assert not _public_https("https://localhost:8000/s/x")
        assert not _public_https("https://127.0.0.1/s/x")


def _opps(*names):
    return lambda **kw: [{"product": n, "signal_score": 0.8, "source": "mock",
                          "platform": "tiktok", "market_saturation": 0.2,
                          "competitor_count": 3, "competition_difficulty": "easy",
                          "opportunity_score": 0.7} for n in names]


class TestDropshipCycle:
    def test_launches_only_the_top_product_then_waits_for_its_trial(self, monkeypatch):
        monkeypatch.setenv("DROPSHIP_REQUIRE_APPROVAL", "false")  # launch without the approval step
        monkeypatch.setattr("backend.discovery.discover_products", _opps("Alpha", "Beta", "Gamma"))
        scores = {"Alpha": 0.7, "Beta": 0.95, "Gamma": 0.8}
        monkeypatch.setattr("backend.validation.validate_product",
                            lambda name: _verdict(name, scores[name]))
        from backend.dropship import run_dropship_cycle
        first = run_dropship_cycle(max_products=3, budget_daily=10.0)
        assert first["launched"] == 1
        assert [l["product"] for l in first["launches"]] == ["Beta"]
        assert first["ranking"][0]["product"] == "Beta"

        second = run_dropship_cycle(max_products=3, budget_daily=10.0)
        assert second["status"] == "skipped"
        assert second["reason"] == "trial_in_progress"

    def test_real_money_stages_a_proposal_instead_of_launching(self, monkeypatch):
        monkeypatch.setattr("backend.discovery.discover_products", _opps("Alpha"))
        monkeypatch.setattr(
            "backend.validation.validate_product",
            lambda name: _verdict(name, 0.9, supplier_source="live"))
        from backend.dropship import launch_policy as policy
        monkeypatch.setattr(policy, "ads_live", lambda platforms=(): True)
        monkeypatch.setattr(policy, "live_readiness", lambda page_url=None: [])
        launched = []
        monkeypatch.setattr("backend.dropship.launch_candidate",
                            lambda *a, **kw: launched.append(a) or {})

        # Mock research is never enough for real money.
        from backend.dropship import run_dropship_cycle
        summary = run_dropship_cycle(max_products=1)
        assert summary["reason"] == "no_fully_validated_products"

        live_opp = lambda **kw: [dict(_opps("Alpha")()[0], source="google_trends",
                                      competition_source="live")]
        monkeypatch.setattr("backend.discovery.discover_products", live_opp)
        summary = run_dropship_cycle(max_products=1)
        assert summary["status"] == "pending_approval"
        assert summary["proposal"]["product"] == "Alpha"
        assert launched == []
        assert [p["product"] for p in policy.list_proposals()] == ["Alpha"]

    def test_real_money_with_dry_stages_does_nothing(self, monkeypatch):
        monkeypatch.setattr("backend.discovery.discover_products",
                            lambda **kw: [dict(_opps("Alpha")()[0], source="google_trends",
                                               competition_source="live")])
        monkeypatch.setattr("backend.validation.validate_product",
                            lambda name: _verdict(name, 0.9, supplier_source="live"))
        from backend.dropship import launch_policy as policy
        monkeypatch.setattr(policy, "ads_live", lambda platforms=(): True)
        from backend.dropship import run_dropship_cycle
        summary = run_dropship_cycle(max_products=1)
        assert summary["reason"] == "live_stage_mismatch"
        assert "store_page_dry_run" in summary["problems"]
        assert policy.list_proposals() == []


class TestProposalRoutes:
    def test_approve_needs_the_commerce_execution_gate(self, monkeypatch):
        from fastapi.testclient import TestClient
        from backend.api import app
        from backend.identity.operator_gates import commerce_execution_gate
        from backend.identity.workspaces import WorkspaceAccess
        client = TestClient(app)
        assert client.post("/api/dropship/proposals/abc/approve").status_code in (401, 403, 503)  # refused; 503 when sign-in is not configured
        operator = WorkspaceAccess("https://issuer.test", "synthetic-operator", "ws_synthetic",
                                   "internal", "synthetic", "internal_operator")
        monkeypatch.setitem(app.dependency_overrides, commerce_execution_gate, lambda: operator)
        resp = client.post("/api/dropship/proposals/abc/approve")
        assert resp.status_code == 200
        assert resp.json()["reason"] == "proposal_not_found"


# ── campaign ranking ─────────────────────────────────────────────────────────

class TestCampaignRanking:
    def test_trial_decisions(self, monkeypatch):
        monkeypatch.setenv("DROPSHIP_TRIAL_HOURS", "72")
        from backend.optimization.campaign_ranking import trial_decision
        now = 1_000_000.0
        young = now - 10 * 3600
        old = now - 80 * 3600
        # Kill fast: $15 spent, no sale, even early in the trial.
        assert trial_decision({"spend": 15.0, "roas": 0.0, "conversions": 0},
                              young, 10.0, now)[0] == "kill"
        # Winner gets boosted.
        action, budget, _ = trial_decision({"spend": 20.0, "roas": 2.0, "conversions": 3},
                                           young, 10.0, now)
        assert action == "scale_up" and budget == pytest.approx(13.0)
        # Still proving itself inside the trial.
        assert trial_decision({"spend": 8.0, "roas": 0.5, "conversions": 1},
                              young, 10.0, now)[0] == "maintain"
        # Trial over and below breakeven: killed.
        assert trial_decision({"spend": 30.0, "roas": 0.8, "conversions": 1},
                              old, 10.0, now)[0] == "kill"

    def test_ranking_boosts_winner_kills_loser_and_learns(self, monkeypatch):
        from backend.dropship import launch_policy as policy
        from backend.optimization import campaign_ranking as cr
        policy.record_launch("Lamp", [{"campaign_id": "w1", "hook": "This Lamp changed my desk",
                                       "angle": "social-proof", "budget": 10.0}], dry_run=True)
        policy.record_launch("Mug", [{"campaign_id": "l1", "hook": "Meet the Mug",
                                      "angle": "urgency", "budget": 10.0}], dry_run=True)
        perfs = [
            {"campaign_id": "l1", "platform": "tiktok", "product": "Mug", "spend": 16.0,
             "revenue": 0.0, "roas": 0.0, "conversions": 0, "profit": -16.0},
            {"campaign_id": "w1", "platform": "tiktok", "product": "Lamp", "spend": 20.0,
             "revenue": 50.0, "roas": 2.5, "conversions": 3, "profit": 30.0},
        ]
        decisions = cr.rank_dropship_decisions(perfs, {})
        assert [(d["campaign_id"], d["action"], d["rank"]) for d in decisions] == [
            ("w1", "scale_up", 1), ("l1", "kill", 2)]
        status = {l["product"]: l["status"] for l in policy.launch_history()}
        assert status == {"Lamp": "winner", "Mug": "killed"}

        build = {"product": "Kettle", "ad_copy": {"tiktok": {
            "hooks": ["Meet the Kettle"], "angles": ["curiosity", "urgency"]}}}
        learned = cr.apply_learning(build)["ad_copy"]["tiktok"]
        assert learned["hooks"][0] == "This Kettle changed my desk"
        assert learned["angles"][0] == "social-proof"

    def test_low_spend_dropship_campaign_still_judged(self, monkeypatch):
        from backend.dropship import launch_policy as policy
        policy.record_launch("Mug", [{"campaign_id": "l1", "budget": 10.0}], dry_run=True)
        monkeypatch.setattr(
            "backend.metrics.campaign_metrics.campaign_performance",
            lambda lookback_days=3, platform=None: [
                {"campaign_id": "l1", "platform": "tiktok", "product": "Mug", "spend": 15.0,
                 "revenue": 0.0, "roas": 0.0, "conversions": 0, "profit": -15.0,
                 "roi_pct": -100.0, "data_points": 2}])
        from backend.optimization.budget_scaling import compute_scaling_decisions
        decisions = compute_scaling_decisions(min_spend_threshold=20.0)
        assert [(d["campaign_id"], d["action"]) for d in decisions] == [("l1", "kill")]


# ── price check ──────────────────────────────────────────────────────────────

class TestPriceCheck:
    def test_price_above_ceiling_fails_validation(self, monkeypatch):
        monkeypatch.setenv("MARGIN_MAX_MARKUP", "2.0")
        from backend.validation import validate_product
        verdict = validate_product("Ceiling Test Gadget")
        assert "price_above_market_ceiling" in verdict["risk_flags"]
        assert verdict["ready_for_creation"] is False
        assert verdict["ad_cost_pct"] == 0.30

    def test_normal_markup_passes_ceiling(self, monkeypatch):
        monkeypatch.delenv("MARGIN_MAX_MARKUP", raising=False)
        from backend.validation import validate_product
        verdict = validate_product("Ceiling Test Gadget")
        assert "price_above_market_ceiling" not in verdict["risk_flags"]
        assert verdict["retail_price"] <= verdict["price_ceiling"]
