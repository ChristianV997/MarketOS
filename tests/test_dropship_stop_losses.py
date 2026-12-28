"""A losing or unmeasured campaign is stopped in every phase, and the kill switch pauses what runs."""
from __future__ import annotations

import json
import time

import pytest

import backend.core.persistence as persistence
import orchestrator.main as om
from backend.dropship import launch_policy as policy
from backend.metrics import campaign_metrics as cm
from backend.optimization import budget_scaling as bs
from backend.optimization import campaign_ranking as ranking
from core.risk.global_risk_engine import GlobalRiskEngine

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


# ── kill switch pauses what runs ─────────────────────────────────────────────

@pytest.fixture
def client(monkeypatch, sign_in_operator):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    import backend.api  # noqa: F401 - the routes package needs it loaded first
    from api.routes import agents_risk

    engine = GlobalRiskEngine(persist_name="risk_engine.json")
    monkeypatch.setattr(agents_risk._core, "_global_risk_engine", engine)
    app = FastAPI()
    app.include_router(agents_risk.router)
    sign_in_operator(app)
    client = TestClient(app)
    client.engine = engine
    return client


def test_kill_switch_pauses_running_campaigns_and_names_the_ones_it_could_not(client, platform, monkeypatch):
    monkeypatch.setenv("BUDGET_APPLY_LIVE", "false")  # a person asked for this one
    for cid in ("a", "b", "gone"):
        launch(cid, 5)
    launch("dry_meta_1", 5, dry_run=True)
    policy.update_campaign("gone", status="killed", budget=0.0)
    platform.refuse = {"b"}

    body = client.post("/risk/killswitch/activate?reason=stop").json()

    assert body["kill_switch_active"] is True
    assert body["campaigns"] == {"paused": ["a"], "failed": ["b"]}
    assert (status("a"), status("b")) == ("paused", "active")
    assert policy.committed_daily_budget() == 20.0  # a paused campaign can be switched back on
    assert client.engine.kill_switch_active is True


def test_kill_switch_halts_even_when_pausing_breaks(client, monkeypatch):
    def boom(*_a, **_k):
        raise RuntimeError("/srv/secret")

    monkeypatch.setattr(ranking, "pause_running_campaigns", boom)
    response = client.post("/risk/killswitch/activate")
    assert response.status_code == 200 and "secret" not in response.text
    assert response.json()["campaigns"] == {"error": "pause_failed"}
    assert client.engine.kill_switch_active is True


# ── one switch, several processes ────────────────────────────────────────────

def two_processes():
    return (GlobalRiskEngine(max_daily_spend=100.0, persist_name="risk_engine.json"),
            GlobalRiskEngine(max_daily_spend=100.0, persist_name="risk_engine.json"))


def test_a_running_process_sees_the_switch_another_one_set_or_cleared():
    api, worker = two_processes()
    assert worker.kill_switch_active is False
    api.activate_kill_switch("stop")
    assert worker.status()["kill_switch_reason"] == "stop"
    assert worker.enforce(5.0, 0.0, 0.0).triggered_cap == "kill_switch"
    api.deactivate_kill_switch()
    assert worker.kill_switch_active is False


def test_recording_spend_never_undoes_the_switch_or_loses_spend():
    api, worker = two_processes()
    api.record_spend(1.0)
    worker.record_spend(2.0)
    api.activate_kill_switch("stop")
    worker.record_spend(4.0)

    saved = json.loads(open(persistence.state_path("risk_engine.json")).read())
    assert saved["kill_switch_active"] is True
    assert sorted(a for _, a in saved["spend_log"]) == [1.0, 2.0, 4.0]
    assert api.today_spend() == worker.today_spend() == 7.0
    assert GlobalRiskEngine(persist_name="risk_engine.json").kill_switch_active is True


def test_a_stuck_process_does_not_hold_up_a_halt(monkeypatch):
    import fcntl

    api, _ = two_processes()
    api.record_spend(1.0)
    monkeypatch.setattr("core.risk.global_risk_engine.time.sleep", lambda _s: None)
    with open(persistence.state_path("risk_engine.json.lock"), "a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        api.activate_kill_switch("stop")
    assert two_processes()[1].kill_switch_active is True


def test_a_switch_that_could_not_be_saved_still_halts_here(monkeypatch):
    api, _ = two_processes()
    api.record_spend(1.0)
    monkeypatch.setattr(persistence, "save_json_atomic", lambda *_a: False)
    api.activate_kill_switch("stop")
    assert api.kill_switch_active is True


def test_an_unreadable_state_file_does_not_clear_an_active_switch():
    api, _ = two_processes()
    api.activate_kill_switch("stop")
    open(persistence.state_path("risk_engine.json"), "w").write("{broken")
    assert api.kill_switch_active is True


# ── what a second review reproduced ──────────────────────────────────────

def test_a_tiktok_pause_that_was_not_sent_is_not_a_pause(monkeypatch, tmp_path):
    from backend.integrations import tiktok_ads
    from backend.optimization.budget_actuator import apply_decision

    monkeypatch.setattr("backend.core.persistence.STATE_DIR", str(tmp_path))
    monkeypatch.setattr(tiktok_ads, "_DRY_RUN", True)
    policy.record_launch("tt", [{"campaign_id": "17000000001", "platform": "tiktok", "budget": 10.0}],
                         dry_run=False)
    real = apply_decision({"campaign_id": "17000000001", "platform": "tiktok", "action": "kill"})
    assert real["status"] == "error"
    # Not in the launch records either: it may be real, so it is not reported as paused.
    unrecorded = apply_decision({"campaign_id": "17000000002", "platform": "tiktok", "action": "kill"})
    assert unrecorded["status"] == "error"
    assert apply_decision({"campaign_id": "dry_1_1", "platform": "tiktok", "action": "kill"})["status"] == "ok"


@pytest.mark.parametrize("platform,paused", [("meta", True), ("meta", False), ("tiktok", True)])
def test_a_campaign_left_without_ads_is_paused_and_still_reported(monkeypatch, platform, paused):
    from backend.integrations import meta_ads_client, tiktok_ads
    from backend.launch import orchestrator

    calls = []

    def refuse(*args, **kwargs):
        raise RuntimeError("ads refused")

    module = meta_ads_client if platform == "meta" else tiktok_ads
    monkeypatch.setattr(module, "create_campaign", lambda **k: "c_1")
    monkeypatch.setattr(module, "create_ad_set" if platform == "meta" else "create_ad_group",
                        lambda *a, **k: "s_1")
    monkeypatch.setattr(module, "create_ads_batch", refuse)
    monkeypatch.setattr(module, "pause_campaign", lambda cid: calls.append(cid) or paused)
    result = getattr(orchestrator, f"_launch_{platform}")("widget", "https://x", 10.0, {})
    assert calls == ["c_1"]
    assert (result["status"], result["campaign_id"], result["paused"]) == ("error", "c_1", paused)


def test_a_stop_from_the_kill_switch_keeps_the_campaign_watched(monkeypatch, tmp_path):
    from backend.dropship import launch_policy
    from backend.optimization import budget_actuator, campaign_ranking

    monkeypatch.setattr("backend.core.persistence.STATE_DIR", str(tmp_path))
    launch_policy.record_launch("widget", [{"campaign_id": "c_1", "platform": "meta", "budget": 10.0}],
                                dry_run=False)
    monkeypatch.setattr(budget_actuator, "apply_decision", lambda decision: {"status": "ok"})
    assert campaign_ranking.pause_running_campaigns("test")["paused"] == ["c_1"]
    assert list(campaign_ranking.running_campaigns()) == ["c_1"]
    assert launch_policy.committed_daily_budget() == 10.0


def test_the_kill_switch_file_pauses_running_ads(monkeypatch, tmp_path):
    from backend.optimization import campaign_ranking
    from orchestrator import main

    reasons = []
    monkeypatch.setattr(campaign_ranking, "pause_running_campaigns",
                        lambda reason: reasons.append(reason) or {"paused": ["c_1"], "failed": []})
    switch = tmp_path / "KILL_SWITCH"
    monkeypatch.setenv("MARKETOS_KILL_SWITCH_FILE", str(switch))
    monkeypatch.setattr(main._kill_switch_pause_limiter, "last_run", 0.0)
    assert main._pause_ads_while_halted()["status"] == "skipped" and not reasons
    switch.touch()
    assert main._pause_ads_while_halted()["paused"] == 1 and len(reasons) == 1


def test_a_stop_that_cannot_list_the_ads_is_announced(monkeypatch):
    from backend.optimization import campaign_ranking
    from core.risk.global_risk_engine import global_risk_engine
    from orchestrator import main

    def unreadable(reason):
        raise RuntimeError("launch records unreadable")

    raised = []
    monkeypatch.setattr(campaign_ranking, "pause_running_campaigns", unreadable)
    monkeypatch.setattr(campaign_ranking, "_alert", raised.append)
    monkeypatch.setattr(type(global_risk_engine), "kill_switch_active", property(lambda self: True))
    monkeypatch.setattr(main._kill_switch_pause_limiter, "last_run", 0.0)
    assert main._pause_ads_while_halted()["status"] == "error"
    assert len(raised) == 1 and "pause them" in raised[0]


@pytest.mark.parametrize("live,refused", [("true", {"c_1"}), ("false", set())])
def test_a_stop_loss_that_could_not_pause_is_announced(monkeypatch, live, refused):
    from backend.optimization import campaign_ranking
    from orchestrator import main

    messages = []
    monkeypatch.setenv("BUDGET_APPLY_LIVE", live)
    monkeypatch.setattr(campaign_ranking, "running_campaigns", lambda: {"c_1": {}})
    monkeypatch.setattr(campaign_ranking, "_alert", messages.append)
    main._alert_unpaused_kills([{"action": "kill", "campaign_id": "c_1"}], refused)
    assert len(messages) == 1 and "c_1" in messages[0]


@pytest.mark.parametrize("damage", ["corrupt", "overwritten"])
def test_a_kill_switch_survives_a_damaged_or_overwritten_state_file(monkeypatch, tmp_path, damage):
    from core.risk.global_risk_engine import GlobalRiskEngine

    monkeypatch.setattr("backend.core.persistence.STATE_DIR", str(tmp_path))
    first = GlobalRiskEngine(persist_name="risk.json")
    first.activate_kill_switch("test")
    text = "{not json" if damage == "corrupt" else '{"kill_switch_active": false, "spend_log": []}'
    (tmp_path / "risk.json").write_text(text)
    other = GlobalRiskEngine(persist_name="risk.json")
    assert other.kill_switch_active and first.kill_switch_active
    other.deactivate_kill_switch()
    assert not other.kill_switch_active and not first.kill_switch_active
