"""Regression tests for the Tier 0 runaway-campaign-launch fix:
_run_scaling used to be registered twice in Phase.SCALE's worker list with
no RateLimiter and no per-playbook relaunch cooldown, so a product whose
confidence crossed 0.6 could get a fresh campaign minted on every tick,
indefinitely. This locks in: (1) single registration, (2) a cooldown that
actually prevents an immediate relaunch of the same playbook."""
import pytest


@pytest.fixture(autouse=True)
def no_event_bus(monkeypatch):
    """The real emitter publishes to Redis."""
    monkeypatch.setattr("backend.events.emitter.emit_campaign_launched", lambda **_: None)


def test_run_scaling_registered_exactly_once_per_phase():
    from orchestrator.main import _PHASE_WORKERS, _run_scaling
    from core.system.phase_controller import Phase

    for phase in Phase:
        count = _PHASE_WORKERS.get(phase, []).count(_run_scaling)
        assert count <= 1, f"_run_scaling registered {count} times in {phase}"


def test_playbook_relaunch_cooldown_prevents_immediate_relaunch(monkeypatch):
    import orchestrator.main as main_mod
    import core.content.playbook as pb_mod
    from core.content.playbook import Playbook, PlaybookMemory

    fresh = PlaybookMemory()
    fresh.upsert(Playbook(
        product="cooldown-widget", phase="SCALE", top_hooks=[], top_angles=[],
        estimated_roas=2.0, confidence=0.9, evidence_count=100,
    ))
    monkeypatch.setattr(pb_mod, "playbook_memory", fresh)
    monkeypatch.setattr("backend.integrations.adobe_ajo.is_configured", lambda: False)

    launched_calls = []

    def fake_launch(pb_dict, phase):
        launched_calls.append(pb_dict["product"])
        return {"status": "ok", "campaign_id": f"camp_{len(launched_calls)}",
               "budget": 10.0, "dry_run": True, "adgroup_id": "ag_1", "ad_ids": []}

    monkeypatch.setattr("backend.integrations.tiktok_ads.launch_from_playbook", fake_launch)

    # Bypass the outer worker-level RateLimiter (Tier 0 also added one) so
    # this test isolates the per-playbook cooldown specifically.
    main_mod._scaling_limiter.last_run = 0.0
    result1 = main_mod._run_scaling()
    assert result1["status"] == "ok"
    assert result1["launched"] == 1
    assert launched_calls == ["cooldown-widget"]

    main_mod._scaling_limiter.last_run = 0.0
    result2 = main_mod._run_scaling()
    assert launched_calls == ["cooldown-widget"], (
        "same playbook launched again inside the cooldown window"
    )


def test_playbook_relaunch_allowed_after_cooldown_expires(monkeypatch):
    import orchestrator.main as main_mod
    import core.content.playbook as pb_mod
    from core.content.playbook import Playbook, PlaybookMemory

    fresh = PlaybookMemory()
    fresh.upsert(Playbook(
        product="stale-widget", phase="SCALE", top_hooks=[], top_angles=[],
        estimated_roas=2.0, confidence=0.9, evidence_count=100,
        last_launched_at=1.0,  # far enough in the past to be outside any cooldown
    ))
    monkeypatch.setattr(pb_mod, "playbook_memory", fresh)
    monkeypatch.setattr("backend.integrations.adobe_ajo.is_configured", lambda: False)

    launched_calls = []

    def fake_launch(pb_dict, phase):
        launched_calls.append(pb_dict["product"])
        return {"status": "ok", "campaign_id": f"camp_{len(launched_calls)}",
               "budget": 10.0, "dry_run": True, "adgroup_id": "ag_1", "ad_ids": []}

    monkeypatch.setattr("backend.integrations.tiktok_ads.launch_from_playbook", fake_launch)

    main_mod._scaling_limiter.last_run = 0.0
    result = main_mod._run_scaling()
    assert result["launched"] == 1
    assert launched_calls == ["stale-widget"]


def _isolate_scaling(monkeypatch, *products):
    """Fresh playbooks and dry-run TikTok; no event bus, AJO, or provider."""
    import orchestrator.main as main_mod
    import core.content.playbook as pb_mod
    from backend.integrations import tiktok_ads
    from core.content.playbook import Playbook, PlaybookMemory

    fresh = PlaybookMemory()
    for product in products:
        fresh.upsert(Playbook(
            product=product, phase="SCALE", top_hooks=["hook"], top_angles=["angle"],
            estimated_roas=2.0, confidence=0.9, evidence_count=100,
        ))
    anomalies = []
    monkeypatch.setattr(pb_mod, "playbook_memory", fresh)
    monkeypatch.setattr(tiktok_ads, "_DRY_RUN", True)
    monkeypatch.setattr(main_mod, "_COMMERCE_LOOP_LIVE", False)
    monkeypatch.setattr(main_mod, "_commerce_cycle_completed_this_tick", False)
    monkeypatch.setattr(main_mod, "_campaign_artifacts", {})
    monkeypatch.setattr("backend.integrations.adobe_ajo.is_configured", lambda: False)
    monkeypatch.setattr("backend.events.emitter.emit_anomaly",
                        lambda **kw: anomalies.append(kw))

    def tick():
        main_mod._scaling_limiter.last_run = 0.0
        return main_mod._run_scaling()

    return main_mod, tiktok_ads, tick, anomalies


def _fake_post(calls, *, ad_fails, pause_fails=False):
    def post(path, payload):
        calls.append(path)
        if path == "/campaign/status/update/":
            if pause_fails:
                raise RuntimeError("synthetic failure")
            return {"code": 0, "data": {}}
        if path == "/ad/create/" and ad_fails:
            raise RuntimeError("synthetic failure")
        key = path.strip("/").split("/")[0] + "_id"
        return {"code": 0, "data": {key: f"{key}_{len(calls)}"}}

    return post


def test_partial_launch_starts_cooldown_and_counts_toward_cap(monkeypatch):
    main_mod, tiktok_ads, tick, anomalies = _isolate_scaling(monkeypatch, "p-one", "p-two")
    calls = []
    monkeypatch.setattr(tiktok_ads, "_post", _fake_post(calls, ad_fails=True))

    first = tick()
    assert first == {"status": "ok", "scaled": 0, "launched": 0, "partial": 1}
    assert calls.count("/campaign/create/") == 1
    assert calls.count("/campaign/status/update/") == 1
    assert main_mod._campaign_artifacts == {}
    assert anomalies == []

    tick()  # the other product; the first one is cooling down
    third = tick()
    assert third["status"] == "skipped"
    assert calls.count("/campaign/create/") == 2


def test_partial_launch_with_failed_pause_is_reported(monkeypatch):
    _main, tiktok_ads, tick, anomalies = _isolate_scaling(monkeypatch, "p-one")
    calls = []
    monkeypatch.setattr(tiktok_ads, "_post",
                        _fake_post(calls, ad_fails=True, pause_fails=True))
    assert tick()["partial"] == 1
    assert len(anomalies) == 1
    assert "pause_failed" in anomalies[0]["message"]
    assert "campaign_id_1" in anomalies[0]["message"]
    assert tick()["status"] == "skipped"
    assert calls.count("/campaign/create/") == 1


def test_successful_launch_completes_and_stays_at_one_per_tick(monkeypatch):
    main_mod, tiktok_ads, tick, _ = _isolate_scaling(monkeypatch, "p-one", "p-two")
    calls, warnings = [], []
    monkeypatch.setattr(tiktok_ads, "_post", _fake_post(calls, ad_fails=False))
    monkeypatch.setattr(main_mod._log, "warning", lambda *a, **_: warnings.append(a))
    monkeypatch.setattr(main_mod._log, "debug", lambda *a, **_: warnings.append(a))
    result = tick()
    assert result == {"status": "ok", "scaled": 0, "launched": 1, "partial": 0}
    assert not [w for w in warnings if "playbook_launch_failed" in str(w[0])]
    assert calls.count("/campaign/create/") == 1
