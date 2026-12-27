from dataclasses import replace
from types import SimpleNamespace

import pytest

from api.routes import commerce_mvp
from backend.events.repository import EventIdentityConflict, InMemoryEventRepository, JsonlEventRepository
from backend.identity.roles import INTERNAL_OPERATOR
from backend.identity.workspaces import WorkspaceAccess
from backend.signals.public_sources import ingest_public_rss, public_signal_event

OPERATOR_ACCESS = WorkspaceAccess("https://clerk.test", "user_operator", "commerce-mvp-public", "internal", "synthetic", INTERNAL_OPERATOR)


def _public_run(request, **kwargs):
    """The gate result is passed in because these tests call the handler directly."""
    return commerce_mvp.public_run(request, access=replace(OPERATOR_ACCESS, workspace_id=request.workspace_id), **kwargs)


def test_public_api_requires_server_network_gate(monkeypatch):
    monkeypatch.delenv("MARKETOS_PUBLIC_COMMERCE_RUNS", raising=False)
    request = commerce_mvp.PublicCommerceRunRequest(query="portable espresso maker")
    report = _public_run(request)
    assert report["status"] == "blocked"
    assert "MARKETOS_PUBLIC_COMMERCE_RUNS=1" in report["blockers"][0]


def test_public_api_accepts_only_fixed_source_and_returns_advisory_report(monkeypatch):
    monkeypatch.setenv("MARKETOS_PUBLIC_COMMERCE_RUNS", "1")
    fake = SimpleNamespace(status="succeeded", events=(), to_dict=lambda: {"public_source_status": "succeeded", "event_count": 0, "warnings": [], "blockers": []})
    monkeypatch.setattr(commerce_mvp, "run_commerce_mvp_from_public_rss", lambda **_kwargs: fake)
    report = _public_run(commerce_mvp.PublicCommerceRunRequest(query="portable espresso maker", allow_public_network=True))
    assert report["status"] == "succeeded"
    assert report["read_only"] is True
    assert report["mutated"] is False
    assert "source_url" not in commerce_mvp.PublicCommerceRunRequest.model_fields


def test_supplier_evidence_flag_ignored_without_server_gate(monkeypatch):
    monkeypatch.setenv("MARKETOS_PUBLIC_COMMERCE_RUNS", "1")
    monkeypatch.delenv("MARKETOS_SUPPLIER_EVIDENCE_LIVE", raising=False)
    captured = {}

    def _fake(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(status="succeeded", events=(), to_dict=lambda: {"public_source_status": "succeeded", "event_count": 0, "warnings": [], "blockers": []})

    monkeypatch.setattr(commerce_mvp, "run_commerce_mvp_from_public_rss", _fake)
    request = commerce_mvp.PublicCommerceRunRequest(query="portable espresso maker", allow_public_network=True, attempt_supplier_evidence=True)
    report = _public_run(request)
    assert captured["attempt_supplier_evidence"] is False
    assert report["supplier_evidence_attempted"] is False


def test_supplier_evidence_flag_propagates_when_server_gate_and_request_both_set(monkeypatch):
    monkeypatch.setenv("MARKETOS_PUBLIC_COMMERCE_RUNS", "1")
    monkeypatch.setenv("MARKETOS_SUPPLIER_EVIDENCE_LIVE", "1")
    captured = {}

    def _fake(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(status="succeeded", events=(), to_dict=lambda: {"public_source_status": "succeeded", "event_count": 0, "warnings": [], "blockers": []})

    monkeypatch.setattr(commerce_mvp, "run_commerce_mvp_from_public_rss", _fake)
    request = commerce_mvp.PublicCommerceRunRequest(
        query="portable espresso maker", allow_public_network=True, attempt_supplier_evidence=True,
        supplier_candidate_urls=["https://www.cjdropshipping.com/product/x.html"],
    )
    report = _public_run(request)
    assert captured["attempt_supplier_evidence"] is True
    assert captured["supplier_candidate_urls"] == ["https://www.cjdropshipping.com/product/x.html"]
    assert report["supplier_evidence_attempted"] is True


def test_opportunity_ranking_flag_propagates_and_reported(monkeypatch):
    monkeypatch.setenv("MARKETOS_PUBLIC_COMMERCE_RUNS", "1")
    captured = {}

    def _fake(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(status="succeeded", events=(), to_dict=lambda: {"public_source_status": "succeeded", "event_count": 0, "warnings": [], "blockers": []})

    monkeypatch.setattr(commerce_mvp, "run_commerce_mvp_from_public_rss", _fake)
    request = commerce_mvp.PublicCommerceRunRequest(query="portable espresso maker", allow_public_network=True, use_opportunity_ranking=True)
    report = _public_run(request)
    assert captured["use_opportunity_ranking"] is True
    assert report["opportunity_ranking_used"] is True


def test_opportunity_ranking_defaults_to_false(monkeypatch):
    monkeypatch.setenv("MARKETOS_PUBLIC_COMMERCE_RUNS", "1")
    captured = {}

    def _fake(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(status="succeeded", events=(), to_dict=lambda: {"public_source_status": "succeeded", "event_count": 0, "warnings": [], "blockers": []})

    monkeypatch.setattr(commerce_mvp, "run_commerce_mvp_from_public_rss", _fake)
    report = _public_run(commerce_mvp.PublicCommerceRunRequest(query="portable espresso maker", allow_public_network=True))
    assert captured["use_opportunity_ranking"] is False
    assert report["opportunity_ranking_used"] is False


def test_competition_evidence_flag_ignored_without_server_gate(monkeypatch):
    monkeypatch.setenv("MARKETOS_PUBLIC_COMMERCE_RUNS", "1")
    monkeypatch.delenv("MARKETOS_COMPETITION_EVIDENCE_LIVE", raising=False)
    captured = {}

    def _fake(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(status="succeeded", events=(), to_dict=lambda: {"public_source_status": "succeeded", "event_count": 0, "warnings": [], "blockers": []})

    monkeypatch.setattr(commerce_mvp, "run_commerce_mvp_from_public_rss", _fake)
    request = commerce_mvp.PublicCommerceRunRequest(query="portable espresso maker", allow_public_network=True, attempt_competition_evidence=True)
    report = _public_run(request)
    assert captured["attempt_competition_evidence"] is False
    assert report["competition_evidence_attempted"] is False


def test_competition_evidence_flag_propagates_when_server_gate_and_request_both_set(monkeypatch):
    monkeypatch.setenv("MARKETOS_PUBLIC_COMMERCE_RUNS", "1")
    monkeypatch.setenv("MARKETOS_COMPETITION_EVIDENCE_LIVE", "1")
    captured = {}

    def _fake(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(status="succeeded", events=(), to_dict=lambda: {"public_source_status": "succeeded", "event_count": 0, "warnings": [], "blockers": []})

    monkeypatch.setattr(commerce_mvp, "run_commerce_mvp_from_public_rss", _fake)
    request = commerce_mvp.PublicCommerceRunRequest(
        query="portable espresso maker", allow_public_network=True, attempt_competition_evidence=True,
        competitor_urls=["https://example.com/product/x"],
    )
    report = _public_run(request)
    assert captured["attempt_competition_evidence"] is True
    assert captured["competitor_urls"] == ["https://example.com/product/x"]
    assert report["competition_evidence_attempted"] is True


def _rss(*names):
    items = "".join(
        f"<item><title>{name} espresso maker</title><link>https://news.example/{name}</link>"
        "<pubDate>Mon, 05 Jan 2026 10:00:00 GMT</pubDate></item>"
        for name in names
    )
    return f"<rss><channel>{items}</channel></rss>"


def _repeatable_public_run(monkeypatch, tmp_path):
    """Drive the route twice against one local journal without any network."""
    journal = tmp_path / "events.jsonl"
    feed = {"xml": _rss("alpha", "beta")}
    real_run = commerce_mvp.run_commerce_mvp_from_public_rss

    def _fetch(_url, _timeout):
        if feed["xml"] is None:
            raise OSError("offline")
        return feed["xml"]

    monkeypatch.setenv("MARKETOS_PUBLIC_COMMERCE_RUNS", "1")
    monkeypatch.setenv("MARKETOS_EVENT_WRITE_JSONL_PATH", str(journal))
    monkeypatch.setenv("MARKETOS_PUBLIC_SIGNAL_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.setattr(commerce_mvp, "ARTIFACTS", tmp_path.resolve())
    monkeypatch.setattr(commerce_mvp, "check_rate_limit", lambda *_args: SimpleNamespace(allowed=True))
    monkeypatch.setattr(commerce_mvp, "run_commerce_mvp_from_public_rss", lambda **kwargs: real_run(fetcher=_fetch, **kwargs))

    def _run(**overrides):
        return _public_run(commerce_mvp.PublicCommerceRunRequest(
            query="portable espresso maker", allow_public_network=True, **{"event_target": "jsonl", **overrides}))

    return feed, _run, lambda: {event.event_id: event for event in JsonlEventRepository(journal).stream()}


def _public_ids(events):
    return sorted(key for key, event in events.items() if event.event_type == "public_signal_observed")


def test_repeat_run_after_feed_reorder_keeps_first_observation_and_writes_new_run(monkeypatch, tmp_path):
    feed, run, stored = _repeatable_public_run(monkeypatch, tmp_path)
    run()
    first = stored()

    feed["xml"] = _rss("beta", "alpha")
    report = run()
    second = stored()

    assert report["status"] == "succeeded"
    assert report["skipped_event_ids"] == _public_ids(first)
    assert "conflicting_event_ids" not in report
    assert all(second[key] == event for key, event in first.items())
    assert len(second) - len(first) == report["event_count"] - len(report["skipped_event_ids"])


def test_repeat_run_from_stale_cache_blocks_without_writing_dependent_events(monkeypatch, tmp_path):
    feed, run, stored = _repeatable_public_run(monkeypatch, tmp_path)
    run()
    first = stored()

    feed["xml"] = None
    report = run(use_opportunity_ranking=True)
    second = stored()

    assert report["status"] == "blocked"
    assert "canonical_event_identity_conflict" in report["blockers"]
    assert report["write_targets"] == []
    assert "skipped_event_ids" not in report
    completed = [key for key, event in first.items() if event.event_type == "commerce_mvp_run_completed"]
    assert set(completed) <= set(report["conflicting_event_ids"])
    assert all(second[key] == event for key, event in first.items())
    assert second == first


def test_second_workspace_observation_is_namespaced_or_blocks_without_writes(monkeypatch, tmp_path):
    _feed, run, stored = _repeatable_public_run(monkeypatch, tmp_path)
    run(workspace_id="workspace-a")
    first = stored()

    report = run(workspace_id="workspace-b")

    if report["status"] == "blocked":
        assert report["write_targets"] == []
        assert report["conflicting_event_ids"] == _public_ids(first)
        assert "skipped_event_ids" not in report
        assert stored() == first
    else:
        # #473 supplies the upstream workspace-scoped event identity. In that
        # composition, the second authorized workspace is an independent run.
        assert report["status"] == "succeeded"
        assert report["write_targets"] == ["jsonl"]
        assert any(event.workspace_id == "workspace-b" for event in stored().values())


def test_both_mode_validates_supabase_before_jsonl_write(monkeypatch, tmp_path):
    _feed, run, _stored = _repeatable_public_run(monkeypatch, tmp_path)
    journal = tmp_path / "events.jsonl"
    monkeypatch.setattr(commerce_mvp, "explain_supabase_staging_readiness", lambda: {"configured": True})
    monkeypatch.setattr(commerce_mvp, "build_supabase_staging_repository", lambda: InMemoryEventRepository())

    def _reject_before_jsonl(events):
        assert not journal.exists()
        raise ValueError("synthetic Supabase validation failure")

    monkeypatch.setattr(commerce_mvp, "validate_events_for_supabase", _reject_before_jsonl)
    with pytest.raises(ValueError, match="synthetic Supabase validation failure"):
        run(event_target="both")
    assert not journal.exists()


def test_both_mode_supabase_identity_conflict_blocks_jsonl_write(monkeypatch, tmp_path):
    feed, run, _stored = _repeatable_public_run(monkeypatch, tmp_path)
    journal = tmp_path / "events.jsonl"
    repository = InMemoryEventRepository()
    monkeypatch.setattr(commerce_mvp, "explain_supabase_staging_readiness", lambda: {"configured": True})
    monkeypatch.setattr(commerce_mvp, "build_supabase_staging_repository", lambda: repository)

    run(event_target="supabase_staging", workspace_id="workspace-a")
    feed["xml"] = _rss("alpha", "beta").replace(
        "<pubDate>Mon, 05 Jan 2026 10:00:00 GMT</pubDate>",
        "<pubDate>Tue, 06 Jan 2026 10:00:00 GMT</pubDate>",
        1,
    )
    report = run(event_target="both", workspace_id="workspace-a")

    assert report["status"] == "blocked"
    assert report["write_targets"] == []
    assert "canonical_event_identity_conflict" in report["blockers"]
    assert not journal.exists()


def test_repeat_run_to_supabase_target_skips_stored_observations(monkeypatch, tmp_path):
    feed, run, _stored = _repeatable_public_run(monkeypatch, tmp_path)
    repository = InMemoryEventRepository()
    monkeypatch.setattr(commerce_mvp, "explain_supabase_staging_readiness", lambda: {"configured": True})
    monkeypatch.setattr(commerce_mvp, "build_supabase_staging_repository", lambda: repository)
    run(event_target="supabase_staging")

    feed["xml"] = _rss("beta", "alpha")
    report = run(event_target="supabase_staging")

    assert report["status"] == "succeeded"
    assert report["write_targets"] == ["supabase_staging"]
    assert len(report["skipped_event_ids"]) == 2


@pytest.mark.parametrize("changed", [
    "<description>Updated summary</description>",
    "<pubDate>Tue, 06 Jan 2026 10:00:00 GMT</pubDate>",
    "<source>Another Publisher</source>",
])
def test_repeat_run_with_changed_content_is_reported_not_skipped(monkeypatch, tmp_path, changed):
    feed, run, stored = _repeatable_public_run(monkeypatch, tmp_path)
    run()
    first = stored()
    changed_id = next(key for key, event in first.items()
                      if event.event_type == "public_signal_observed" and event.payload["title"].startswith("alpha"))

    # Same title and link, so the same event ID, but different observed content.
    original = feed["xml"]
    pub_date = "<pubDate>Mon, 05 Jan 2026 10:00:00 GMT</pubDate>"
    feed["xml"] = original.replace(pub_date, changed if changed.startswith("<pubDate>") else pub_date + changed, 1)
    assert feed["xml"] != original
    report = run()

    assert report["status"] == "blocked"
    assert changed_id in report["conflicting_event_ids"]
    assert changed_id not in report.get("skipped_event_ids", [])
    assert "skipped_event_ids" not in report
    assert stored()[changed_id] == first[changed_id]


def test_conflict_found_while_writing_stops_dependent_events_and_later_targets(monkeypatch, tmp_path):
    """Another writer can land between preflight and append on a shared store."""

    class _RacedRepository(InMemoryEventRepository):
        def __init__(self):
            super().__init__()
            self.attempted = []

        def append(self, event):
            self.attempted.append(event.event_id)
            raise EventIdentityConflict("conflicting canonical event identity")

    _feed, run, _stored = _repeatable_public_run(monkeypatch, tmp_path)
    repository = _RacedRepository()
    monkeypatch.setattr(commerce_mvp, "explain_supabase_staging_readiness", lambda: {"configured": True})
    monkeypatch.setattr(commerce_mvp, "build_supabase_staging_repository", lambda: repository)

    report = run(event_target="both")

    assert report["status"] == "blocked"
    assert "canonical_event_identity_conflict" in report["blockers"]
    assert report["conflicting_event_ids"] == repository.attempted
    assert len(repository.attempted) == 1
    assert "jsonl" not in report["write_targets"]
    assert not (tmp_path / "events.jsonl").exists()


def _seed_legacy_observations(tmp_path, workspace_id):
    """Rows as main stored them: unscoped ID, everything else as public_signal_event builds it."""
    signals = ingest_public_rss("portable espresso maker", fixture_xml=_rss("alpha", "beta")).signals
    journal = tmp_path / "events.jsonl"
    repository = JsonlEventRepository(journal)
    for signal in signals:
        event = public_signal_event(signal, workspace_id, cache_status="fresh")
        repository.append(replace(event, event_id=f"event:{signal.signal_id}"))
    return journal, sorted(f"event:{signal.signal_id}" for signal in signals)


def test_route_does_not_store_a_second_row_for_a_legacy_observation(monkeypatch, tmp_path):
    feed, run, stored = _repeatable_public_run(monkeypatch, tmp_path)
    journal, legacy_ids = _seed_legacy_observations(tmp_path, "commerce-mvp-public")
    before = journal.read_bytes()

    feed["xml"] = _rss("beta", "alpha")
    report = run()

    assert report["status"] == "succeeded"
    assert report["skipped_event_ids"] == legacy_ids
    assert _public_ids(stored()) == legacy_ids
    assert journal.read_bytes().startswith(before)


def test_route_blocks_when_a_legacy_observation_has_changed(monkeypatch, tmp_path):
    feed, run, _stored = _repeatable_public_run(monkeypatch, tmp_path)
    journal, legacy_ids = _seed_legacy_observations(tmp_path, "commerce-mvp-public")
    before = journal.read_bytes()

    feed["xml"] = _rss("alpha", "beta").replace("05 Jan 2026", "06 Jan 2026")
    report = run()

    assert report["status"] == "blocked"
    assert report["write_targets"] == []
    assert report["conflicting_event_ids"] == legacy_ids
    assert journal.read_bytes() == before


def test_route_ignores_another_workspaces_legacy_observation(monkeypatch, tmp_path):
    _feed, run, stored = _repeatable_public_run(monkeypatch, tmp_path)
    journal, legacy_ids = _seed_legacy_observations(tmp_path, "workspace-a")
    before = journal.read_bytes()

    report = run(workspace_id="workspace-b")

    assert report["status"] == "succeeded"
    assert "skipped_event_ids" not in report
    written = [event for key, event in stored().items() if key in _public_ids(stored()) and key not in legacy_ids]
    assert [event.workspace_id for event in written] == ["workspace-b", "workspace-b"]
    assert journal.read_bytes().startswith(before)
