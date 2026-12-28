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
    # A fresh spend log per test, so one test's launch never uses another's daily cap.
    from core.risk.global_risk_engine import GlobalRiskEngine
    engine = GlobalRiskEngine(max_daily_spend=10_000.0)
    monkeypatch.setattr("backend.risk.gate._engine", lambda: engine)
    monkeypatch.setattr("backend.risk.gate._capital_context", lambda: (1000.0, 1000.0))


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
def live_approved(monkeypatch):
    """Pretend the operator's grant covers everything, with or without the grant step."""
    from backend.risk import gate

    monkeypatch.setattr(gate, "live_action_approved", lambda *_args, **_kwargs: True)
    monkeypatch.setattr(gate, "spend_approved", lambda *_args, **_kwargs: True, raising=False)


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


# ── approving is refused cleanly and is safe to repeat ───────────────────────

class TestLiveApprovalRefused:
    def test_refused_live_approval_keeps_the_proposal_pending(self, monkeypatch, meta_live):
        launched = meta_live()
        built = []
        monkeypatch.setattr("backend.creation.build_product", lambda v: built.append(v))
        pid = _stage()
        for _ in range(2):
            assert policy.approve_proposal(pid) == {"status": "refused",
                                                    "reason": "live_action_not_approved"}
            assert _status(pid) == "pending"
        assert launched == [] and built == [] and policy.launch_history() == []

    @pytest.mark.parametrize("gate_reason,reason", [
        ("live_action_not_approved", "live_action_not_approved"),
        ("Kill switch active", "risk_gate_blocked")])
    def test_refusal_by_the_gate_at_launch_time_also_stays_pending(
            self, monkeypatch, meta_live, live_approved, gate_reason, reason):
        launched = meta_live()
        monkeypatch.setattr("backend.risk.gate.check_spend",
                            lambda amount: {"allowed": False, "reason": gate_reason})
        pid = _stage()
        result = policy.approve_proposal(pid)
        assert (result["status"], result["reason"]) == ("refused", reason)
        assert _status(pid) == "pending"
        assert launched == [] and policy.launch_history() == []

    def test_unready_live_stage_is_refused(self, monkeypatch, meta_live, live_approved):
        launched = meta_live()
        pid = _stage()
        monkeypatch.setattr(policy, "live_readiness", lambda page_url=None: ["checkout_dry_run"])
        result = policy.approve_proposal(pid)
        assert result == {"status": "refused", "reason": "live_stage_mismatch",
                          "problems": ["checkout_dry_run"]}
        assert _status(pid) == "pending" and launched == []


class TestApprovalIsSafeToRepeat:
    def test_second_approval_does_not_launch_again(self, meta_live, live_approved):
        launched = meta_live()
        pid = _stage()
        assert policy.approve_proposal(pid)["status"] == "ok"
        assert policy.approve_proposal(pid)["reason"] == "proposal_approved"
        assert launched == ["Lamp"]

    @pytest.mark.parametrize("same_proposal", [True, False])
    def test_concurrent_approvals_launch_once(self, monkeypatch, meta_live, live_approved,
                                              same_proposal):
        launched = meta_live()
        pids = [_stage()] * 2 if same_proposal else [_stage(), _stage("Mug")]
        both_checked = threading.Barrier(2, timeout=10)
        validate = policy._revalidate

        def validate_together(*args):
            result = validate(*args)
            both_checked.wait()  # both callers passed every check before either claims
            return result

        monkeypatch.setattr(policy, "_revalidate", validate_together)
        # Keep the winner busy while the other one claims.
        monkeypatch.setattr(policy, "record_launch",
                            lambda *a, _r=policy.record_launch, **kw: (time.sleep(0.3), _r(*a, **kw)))
        results = []
        threads = [threading.Thread(target=lambda p=p: results.append(policy.approve_proposal(p)))
                   for p in pids]
        [t.start() for t in threads]
        [t.join() for t in threads]
        assert sorted(r["status"] == "ok" for r in results) == [False, True]
        assert len(launched) == 1 and len(policy.launch_history()) == 1

    def test_claim_is_exclusive_across_processes(self, meta_live, live_approved):
        """Another process holding the lock file keeps this one from claiming."""
        import subprocess
        import sys
        from backend.core.persistence import state_path
        launched = meta_live()
        pid = _stage()
        lock_file = state_path("dropship_proposals.json") + ".lock"
        holder = subprocess.Popen(
            [sys.executable, "-c",
             "import fcntl,sys,time; f=open(sys.argv[1],'a+'); fcntl.flock(f,fcntl.LOCK_EX);"
             "print('held',flush=True); sys.stdin.read()", lock_file],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
        try:
            assert holder.stdout.readline().strip() == "held"
            thread = threading.Thread(target=policy.approve_proposal, args=(pid,))
            thread.start()
            thread.join(0.5)
            assert thread.is_alive() and launched == []
        finally:
            holder.communicate("")
        thread.join(10)
        assert launched == ["Lamp"] and _status(pid) == "approved"

    def test_unsaved_claim_does_not_launch(self, monkeypatch, meta_live, live_approved):
        launched = meta_live()
        pid = _stage()
        monkeypatch.setattr(policy, "save_json_atomic", lambda path, data: False)
        assert policy.approve_proposal(pid)["reason"] == "proposal_state_not_saved"
        assert launched == []

    def test_interrupted_launch_needs_a_person(self, monkeypatch, meta_live, live_approved):
        """A crash after the claim may have left a campaign on Meta: nothing
        launches until the operator has looked and rejected the proposal."""
        launched = meta_live()
        stuck, other = _stage(), _stage("Mug")

        def crash(*a, **kw):
            raise KeyboardInterrupt

        with monkeypatch.context() as m:
            m.setattr("backend.dropship.launch_candidate", crash)
            with pytest.raises(KeyboardInterrupt):
                policy.approve_proposal(stuck)
        assert policy.approve_proposal(stuck)["reason"] == "proposal_launching"
        assert policy.approve_proposal(other)["reason"] == "launch_in_progress"
        assert policy.reject_proposal(stuck) is None  # may still be running
        policy._set_proposal(stuck, claimed_ts=time.time() - 2 * HOUR)
        assert policy.reject_proposal(stuck)["status"] == "rejected"
        assert policy.approve_proposal(other)["status"] == "ok"
        assert launched == ["Mug"]

    def test_unexpected_launch_error_is_not_retryable(self, monkeypatch, meta_live, live_approved):
        meta_live()
        pid = _stage()

        def boom(*a, **kw):
            raise RuntimeError("secret detail")

        monkeypatch.setattr("backend.dropship.launch_candidate", boom)
        result = policy.approve_proposal(pid)
        assert result == {"status": "error", "reason": "launch_failed"}
        assert _status(pid) == "failed"


class TestApprovalRechecks:
    def test_proposal_expires_after_a_day(self, research):
        pid = _stage()
        policy._set_proposal(pid, ts=time.time() - 25 * HOUR)
        assert policy.list_proposals() == []
        assert _status(pid) == "expired"
        assert policy.approve_proposal(pid)["reason"] == "proposal_expired"
        assert policy.launch_history() == []
        assert _stage() != pid  # the product can be picked again

    def test_product_launched_since_is_refused(self, research):
        pid = _stage()
        policy.record_launch("Lamp", [{"campaign_id": "dry1"}], dry_run=True)
        policy.set_product_status("Lamp", "killed")
        data = policy._load(policy._LAUNCHES)
        data["launches"][0]["ts"] = time.time() - 30 * HOUR
        policy.save_json_atomic(policy.state_path(policy._LAUNCHES), data)
        assert policy.approve_proposal(pid) == {"status": "refused", "reason": "already_launched"}
        assert len(policy.launch_history()) == 1

    def test_product_that_no_longer_validates_is_refused(self, research):
        pid = _stage()
        research["green"] = False
        assert policy.approve_proposal(pid) == {
            "status": "refused", "reason": "no_longer_validated", "problems": ["not_green"]}
        research["green"] = True
        assert policy.approve_proposal(pid)["status"] == "ok"

    def test_validation_error_is_refused(self, monkeypatch, research):
        pid = _stage()

        def boom(name):
            raise RuntimeError("supplier down")

        monkeypatch.setattr("backend.validation.validate_product", boom)
        assert policy.approve_proposal(pid)["problems"] == ["validation_failed"]
        assert _status(pid) == "pending"

    def test_launch_uses_the_fresh_validation(self, monkeypatch, research):
        pid = _stage()
        monkeypatch.setattr("backend.validation.validate_product",
                            lambda name: _verdict(name, price=33.0))
        assert policy.approve_proposal(pid)["launch"]["retail_price"] == 33.0

    def test_rehearsal_proposal_cannot_spend_on_test_day(self, meta_live, live_approved, research):
        """Its trend signal was the built-in mock data; a fresh proposal replaces it."""
        run_dropship_cycle()
        old = policy.list_proposals()[0]["id"]
        launched = meta_live()
        result = policy.approve_proposal(old)
        assert result["problems"] == ["trend_signal_is_mock"]
        assert launched == []
        new = run_dropship_cycle()["proposal"]["id"]
        assert new != old and _status(old) == "superseded"
        assert policy.approve_proposal(new)["status"] == "ok"

    def test_decided_proposal_cannot_be_rejected(self, research):
        pid = _stage()
        policy.approve_proposal(pid)
        assert policy.reject_proposal(pid) is None
        assert _status(pid) == "approved"


# ── the HTTP routes ──────────────────────────────────────────────────────────

@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from backend.api import app
    return TestClient(app)


@pytest.fixture
def operator(monkeypatch, client):
    """The same client, signed in with commerce execution rights."""
    from backend.identity.operator_gates import commerce_execution_gate
    from backend.identity.workspaces import WorkspaceAccess
    access = WorkspaceAccess("https://issuer.test", "synthetic-operator", "ws_synthetic",
                             "internal", "synthetic", "internal_operator")
    monkeypatch.setitem(client.app.dependency_overrides, commerce_execution_gate, lambda: access)
    return client


def test_approve_route_returns_the_refusal(operator, research):
    pid = _stage()
    research["green"] = False
    response = operator.post(f"/api/dropship/proposals/{pid}/approve")
    assert response.json() == {"status": "refused", "reason": "no_longer_validated",
                               "problems": ["not_green"]}


class TestPickRoute:
    PICK = {"products": ["Lamp"]}

    def test_refused_without_sign_in(self, monkeypatch, client):
        ran = []
        monkeypatch.setattr("backend.dropship.run_selected_products", lambda *a, **kw: ran.append(a))
        assert client.post("/api/dropship/proposals", json=self.PICK).status_code in (401, 403, 503)
        assert ran == []

    def test_pick_then_approve_runs_the_whole_rehearsal(self, operator, research):
        picked = operator.post("/api/dropship/proposals", json=self.PICK).json()
        assert picked["status"] == "pending_approval"
        assert picked["ranking"][0]["product"] == "Lamp"
        assert "launch" not in picked and policy.launch_history() == []

        approved = operator.post(f"/api/dropship/proposals/{picked['proposal']['id']}/approve").json()
        assert approved["status"] == "ok"
        assert approved["launch"]["campaigns"][0]["campaign_id"].startswith("dry")
        assert "/s/" in approved["launch"]["page_url"]

    def test_live_pick_reports_what_is_not_ready(self, monkeypatch, operator, meta_live):
        launched = meta_live()
        monkeypatch.setattr(policy, "live_readiness", lambda page_url=None: ["checkout_dry_run"])
        body = operator.post("/api/dropship/proposals", json=self.PICK).json()
        assert (body["status"], body["reason"]) == ("skipped", "live_stage_mismatch")
        assert body["problems"] == ["checkout_dry_run"]
        assert launched == []

    @pytest.mark.parametrize("products", [[], ["x"] * 11, ["x" * 201], "Lamp", None])
    def test_bad_lists_are_refused(self, monkeypatch, operator, products):
        ran = []
        monkeypatch.setattr("backend.dropship.run_selected_products", lambda *a, **kw: ran.append(a))
        assert operator.post("/api/dropship/proposals", json={"products": products}).status_code == 422
        assert ran == []

    def test_failure_does_not_return_exception_text(self, monkeypatch, operator):
        def boom(*a, **kw):
            raise RuntimeError("/srv/secret-canary")

        monkeypatch.setattr("backend.dropship.run_selected_products", boom)
        response = operator.post("/api/dropship/proposals", json=self.PICK)
        assert response.json()["error"] == "product_pick_failed"
        assert "secret-canary" not in response.text


class TestReadinessForRealOrders:
    @pytest.fixture(autouse=True)
    def _live_checkout(self, monkeypatch):
        monkeypatch.setenv("CHECKOUT_DRY_RUN", "false")
        monkeypatch.setenv("STRIPE_SECRET_KEY", "sk_live_fake")
        monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_fake")
        monkeypatch.setenv("CJ_ORDER_SANDBOX", "false")

    CODES = {"stripe_webhook_secret_missing", "stripe_test_key", "cj_orders_sandboxed"}

    def test_real_order_settings_are_complete(self):
        assert not self.CODES & set(policy.live_readiness())

    @pytest.mark.parametrize("name,value,problem", [
        ("STRIPE_WEBHOOK_SECRET", "", "stripe_webhook_secret_missing"),
        ("STRIPE_SECRET_KEY", "sk_test_fake", "stripe_test_key"),
        ("CJ_ORDER_SANDBOX", "true", "cj_orders_sandboxed"),
        ("CJ_ORDER_SANDBOX", None, "cj_orders_sandboxed")])
    def test_each_missing_setting_is_reported(self, monkeypatch, name, value, problem):
        if value is None:
            monkeypatch.delenv(name)
        else:
            monkeypatch.setenv(name, value)
        assert self.CODES & set(policy.live_readiness()) == {problem}

    def test_dry_run_checkout_takes_no_orders(self, monkeypatch):
        monkeypatch.setenv("CHECKOUT_DRY_RUN", "true")
        monkeypatch.delenv("STRIPE_WEBHOOK_SECRET")
        monkeypatch.delenv("CJ_ORDER_SANDBOX")
        problems = policy.live_readiness()
        assert "checkout_dry_run" in problems and not self.CODES & set(problems)


# ── what a second review reproduced ──────────────────────────────────────

def test_damaged_launch_records_block_launching_and_are_not_overwritten(monkeypatch, tmp_path):
    from backend.dropship import launch_policy as policy

    monkeypatch.setattr("backend.core.persistence.STATE_DIR", str(tmp_path))
    (tmp_path / "dropship_launches.json").write_text("{not json")
    assert policy.launch_block_reason() == "launch_records_unreadable"
    with pytest.raises(policy.LaunchRecordsUnreadable):
        policy.record_launch("Mug", [{"campaign_id": "c1"}], dry_run=False)
    assert (tmp_path / "dropship_launches.json").read_text() == "{not json"


@pytest.mark.parametrize("paused", [True, False])
def test_a_campaign_that_got_no_ads_is_recorded(monkeypatch, tmp_path, paused):
    from backend.dropship import launch_policy as policy

    monkeypatch.setattr("backend.core.persistence.STATE_DIR", str(tmp_path))
    policy.record_launch("Mug", [{"campaign_id": "123", "platform": "meta", "budget": 10.0,
                                  "record_status": "killed" if paused else "active"}],
                         dry_run=False, nothing_running=paused)
    assert policy.launch_history()[0]["campaigns"][0]["campaign_id"] == "123"
    assert ("Mug" in policy.launched_products()) is not paused
    assert (policy.committed_daily_budget() == 0.0) is paused
    assert (policy.launch_block_reason() == "") is paused


def test_a_running_campaign_is_still_measured_after_45_days(monkeypatch, tmp_path):
    from backend.dropship import launch_policy as policy
    from backend.dropship.performance import live_dropship_campaigns

    monkeypatch.setattr("backend.core.persistence.STATE_DIR", str(tmp_path))
    policy.record_launch("Mug", [{"campaign_id": "1", "platform": "meta"},
                                 {"campaign_id": "2", "platform": "meta", "record_status": "killed"}],
                         dry_run=False)
    later = time.time() + 60 * 86400
    assert [c["campaign_id"] for c in live_dropship_campaigns(later)] == ["1"]


@pytest.mark.parametrize("granted,covered", [({"meta": 10.0}, True), ({"meta": 5.0}, False),
                                             ({"tiktok": 10.0}, False), ({}, False)])
def test_approval_asks_the_gate_for_each_live_platform(monkeypatch, granted, covered):
    from backend.risk import gate, profit_budget

    monkeypatch.setattr(policy, "ads_live", lambda platforms: "meta" in platforms)
    monkeypatch.setattr(profit_budget, "daily_cap", lambda: 10.0)
    monkeypatch.setattr(gate, "live_action_approved",
                        lambda platform=None, budget=None: platform in granted and budget <= granted[platform])
    assert policy._grant_covers(("tiktok", "meta"), 10.0) is covered


def test_a_gate_without_platforms_approves_nothing(monkeypatch):
    from backend.risk import gate

    monkeypatch.setattr(policy, "ads_live", lambda platforms: True)
    monkeypatch.setattr(gate, "live_action_approved", lambda: True)
    assert not policy._grant_covers(("meta",), 10.0)


def test_live_meta_ads_need_a_page_and_a_pixel(monkeypatch):
    from backend.integrations import meta_ads_client

    monkeypatch.setenv("META_DRY_RUN", "false")
    monkeypatch.setattr(meta_ads_client, "ACCESS_TOKEN", "fake")
    monkeypatch.setattr(meta_ads_client, "AD_ACCOUNT_ID", "fake")
    monkeypatch.delenv("META_PAGE_ID", raising=False)
    monkeypatch.delenv("META_PIXEL_ID", raising=False)
    needed = {"meta_page_id_missing", "meta_pixel_id_missing"}
    assert needed <= set(policy.live_readiness())
    monkeypatch.setenv("META_PAGE_ID", "111")
    monkeypatch.setenv("META_PIXEL_ID", "222")
    assert not needed & set(policy.live_readiness())
