"""Regression tests: one public article ingested for two workspaces.

Signal identity is workspace-agnostic (``signal_identifier`` hashes source, query,
URL and title), so ``public_signal_event`` yields the same ``event_id`` for both
synthetic workspaces. These tests fail on current main. Each assertion is an
invariant that every candidate identity option in
docs/ai/PUBLIC_SIGNAL_EVENT_IDENTITY.md must satisfy, so none of them pre-selects
an option. Persisted identity is not changed by this file.
"""
from __future__ import annotations

from pathlib import Path

from backend.events.adapters.supabase import SupabaseEventRepository, SupabaseEventRepositoryError
from backend.events.replay_certification import load_canonical_jsonl
from backend.events.repository import JsonlEventRepository
from backend.signals.public_sources import append_public_signal_events, ingest_public_rss, public_signal_event

ROOT = Path("tests/fixtures/public_signals")
WORKSPACE_ALPHA = "synthetic-workspace-alpha"
WORKSPACE_BETA = "synthetic-workspace-beta"


class _FakeQuery:
    """Models both legacy overwrite and explicit no-overwrite canonical upsert."""

    def __init__(self, rows):
        self.rows = rows
        self.filters = {}
        self.pending = None
        self.ignore_duplicates = False

    def upsert(self, row, on_conflict=None, ignore_duplicates=False, returning="representation"):
        assert on_conflict == "event_id" and returning == "representation"
        self.pending = dict(row)
        self.ignore_duplicates = ignore_duplicates
        return self

    def select(self, _columns):
        return self

    def eq(self, key, value):
        self.filters[key] = value
        return self

    def limit(self, _value):
        return self

    def execute(self):
        if self.pending is not None:
            if self.ignore_duplicates and any(
                row["event_id"] == self.pending["event_id"] for row in self.rows
            ):
                return {"data": []}
            self.rows[:] = [row for row in self.rows if row["event_id"] != self.pending["event_id"]]
            self.rows.append(self.pending)
            return {"data": [self.pending]}
        return {"data": [row for row in self.rows if all(
            row.get(key) == value for key, value in self.filters.items()
        )]}


class _FakeClient:
    def __init__(self):
        self.rows = []

    def table(self, _name):
        return _FakeQuery(self.rows)


def _signals():
    return ingest_public_rss("ecommerce trends", fixture_xml=(ROOT / "rss_sample.xml").read_text(encoding="utf-8")).signals


def _outcome(write):
    """Return the write result, or the refusal if the adapter refuses loudly."""
    try:
        return write()
    except SupabaseEventRepositoryError as exc:
        return exc


def test_supabase_second_workspace_does_not_reassign_first_workspace_row():
    """Separate adapter instances, as build_supabase_staging_repository() creates per call."""
    client = _FakeClient()
    signal = _signals()[0]
    SupabaseEventRepository(client=client).append(public_signal_event(signal, WORKSPACE_ALPHA, cache_status="fixture"))
    _outcome(lambda: SupabaseEventRepository(client=client).append(public_signal_event(signal, WORKSPACE_BETA, cache_status="fixture")))
    assert WORKSPACE_ALPHA in {row["workspace_id"] for row in client.rows}


def test_supabase_same_adapter_never_reports_other_workspace_write_as_idempotent():
    """One adapter instance: another workspace's write must not be treated as a replay."""
    repository = SupabaseEventRepository(client=_FakeClient())
    signal = _signals()[0]
    repository.append(public_signal_event(signal, WORKSPACE_ALPHA, cache_status="fixture"))
    outcome = _outcome(lambda: repository.append(public_signal_event(signal, WORKSPACE_BETA, cache_status="fixture")))
    assert isinstance(outcome, SupabaseEventRepositoryError) or not outcome.idempotent


def test_jsonl_second_workspace_write_is_not_reported_as_idempotent_duplicate(tmp_path):
    path = tmp_path / "shared-signals.jsonl"
    signal = _signals()[0]
    JsonlEventRepository(path).append(public_signal_event(signal, WORKSPACE_ALPHA, cache_status="fixture"))
    outcome = JsonlEventRepository(path).append(public_signal_event(signal, WORKSPACE_BETA, cache_status="fixture"))
    assert not outcome.idempotent


def test_reported_event_ids_equal_rows_persisted_for_each_workspace(tmp_path):
    """append_public_signal_events must report only IDs that were persisted for that workspace."""
    path = tmp_path / "shared-signals.jsonl"
    signals = _signals()
    reported = {}
    for workspace in (WORKSPACE_ALPHA, WORKSPACE_BETA):
        reported[workspace] = set(append_public_signal_events(signals, JsonlEventRepository(path), workspace_id=workspace, cache_status="fixture"))
    stored = load_canonical_jsonl(path)
    for workspace, event_ids in reported.items():
        assert event_ids == {event.event_id for event in stored if event.workspace_id == workspace}


def test_workspace_identity_keeps_signal_aggregate_and_exact_retry(tmp_path):
    path = tmp_path / "shared-signals.jsonl"
    signal = _signals()[0]
    alpha = public_signal_event(signal, WORKSPACE_ALPHA, cache_status="fixture")
    beta = public_signal_event(signal, WORKSPACE_BETA, cache_status="fixture")
    assert alpha.aggregate_id == beta.aggregate_id == signal.signal_id
    assert alpha.event_id != beta.event_id
    assert append_public_signal_events([signal], JsonlEventRepository(path), workspace_id=WORKSPACE_ALPHA, cache_status="fixture") == [alpha.event_id]
    assert append_public_signal_events([signal], JsonlEventRepository(path), workspace_id=WORKSPACE_ALPHA, cache_status="fixture") == []
    assert append_public_signal_events([signal], JsonlEventRepository(path), workspace_id=WORKSPACE_BETA, cache_status="fixture") == [beta.event_id]
    assert {event.workspace_id for event in load_canonical_jsonl(path)} == {WORKSPACE_ALPHA, WORKSPACE_BETA}


def test_legacy_exact_same_workspace_retry_does_not_rewrite_or_hide_other_workspace(tmp_path):
    from dataclasses import replace
    path = tmp_path / "legacy-signals.jsonl"
    signal = _signals()[0]
    legacy = replace(public_signal_event(signal, WORKSPACE_ALPHA, cache_status="fixture"), event_id=f"event:{signal.signal_id}")
    JsonlEventRepository(path).append(legacy)
    original_bytes = path.read_bytes()
    assert append_public_signal_events([signal], JsonlEventRepository(path), workspace_id=WORKSPACE_ALPHA, cache_status="fixture") == []
    assert path.read_bytes() == original_bytes
    new_ids = append_public_signal_events([signal], JsonlEventRepository(path), workspace_id=WORKSPACE_BETA, cache_status="fixture")
    assert len(new_ids) == 1
    assert load_canonical_jsonl(path)[0].replay_hash() == legacy.replay_hash()


def test_changed_body_is_visible_conflict_not_silent_success(tmp_path):
    from dataclasses import replace
    import pytest
    path = tmp_path / "signals.jsonl"
    signal = _signals()[0]
    append_public_signal_events([signal], JsonlEventRepository(path), workspace_id=WORKSPACE_ALPHA, cache_status="fixture")
    before = path.read_bytes()
    for observation in [
        replace(signal, description="Modified synthetic observation"),
        replace(signal, observed_at=signal.observed_at + 1),
        replace(signal, attribution={"publisher": "Another synthetic publisher"}),
    ]:
        with pytest.raises(ValueError, match="conflicting scoped public observation"):
            append_public_signal_events([observation], JsonlEventRepository(path), workspace_id=WORKSPACE_ALPHA, cache_status="fixture")
    assert path.read_bytes() == before


def _rerun_variants(signal):
    """Same observation as a later run sees it: feed reorder, then a stale cache."""
    from dataclasses import replace
    return [(replace(signal, rank=signal.rank + 3, score=0.25), "fixture"), (signal, "stale")]


def test_rank_score_and_cache_status_keep_the_first_stored_observation(tmp_path):
    path = tmp_path / "signals.jsonl"
    signal = _signals()[0]
    append_public_signal_events([signal], JsonlEventRepository(path), workspace_id=WORKSPACE_ALPHA, cache_status="fixture")
    before = path.read_bytes()
    for observation, cache in _rerun_variants(signal):
        assert append_public_signal_events([observation], JsonlEventRepository(path), workspace_id=WORKSPACE_ALPHA, cache_status=cache) == []
    assert path.read_bytes() == before


def test_legacy_row_is_matched_on_the_same_terms_as_a_scoped_row(tmp_path):
    from dataclasses import replace
    import pytest
    path = tmp_path / "legacy-signals.jsonl"
    signal = _signals()[0]
    legacy = replace(public_signal_event(signal, WORKSPACE_ALPHA, cache_status="fixture"), event_id=f"event:{signal.signal_id}")
    JsonlEventRepository(path).append(legacy)
    before = path.read_bytes()
    for observation, cache in _rerun_variants(signal):
        assert append_public_signal_events([observation], JsonlEventRepository(path), workspace_id=WORKSPACE_ALPHA, cache_status=cache) == []
    with pytest.raises(ValueError, match="conflicting historical public observation"):
        append_public_signal_events([replace(signal, description="Modified synthetic observation")],
                                    JsonlEventRepository(path), workspace_id=WORKSPACE_ALPHA, cache_status="fixture")
    assert path.read_bytes() == before
