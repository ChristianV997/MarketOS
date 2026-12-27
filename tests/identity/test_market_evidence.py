"""Evidence store, read grants and gated collection, on SQLite and PostgreSQL.

Every provider response is synthetic. The eBay adapter's own approval gate is
opened only inside ``open_adapter_gate`` to exercise the code behind it; one test
proves the shipped gate still refuses.
"""
from __future__ import annotations

import dataclasses
import json
import sqlite3
import threading
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone

import pytest

import backend.adapters.research.ebay_browse as ebay
from backend.events.repository import InMemoryEventRepository
from backend.identity.errors import StorageConflict, WorkspaceAccessDenied
from backend.identity.repository import CLIENT_TYPE, OWNER_TYPE
from backend.identity.roles import CLIENT_VIEWER, INTERNAL_OPERATOR
from backend.workspaces.client_workspace import ClientWorkspace
from backend.workspaces.registry import WorkspaceRegistry
from evaluation.companyos.approval_ledger import default_approval_policies
from evaluation.companyos.credential_registry import build_credential_registry
from evaluation.companyos.research_read_grant import ReadGrant, ReadRequest
from services.market_research import collection
from services.market_research.collection import Gate, Source, SourceReport, collect, ebay_source
from services.market_research.evidence_store import ResearchSubject
from services.market_research.opportunity import evaluate_stored_opportunity
from services.market_research.read_grants import GrantNotFound, ResearchGrantStore
from services.market_research.snapshot import report_from_evidence
from tests.identity.conftest import ALICE, BOB, RESEARCH_UP_SQL, access_for, sqlite_connect
from tests.postgres_server import postgres_dsn, postgres_server  # noqa: F401

NOW = datetime(2026, 12, 27, 12, tzinfo=timezone.utc)
SUBJECT = ResearchSubject("cand-1", "portable blender", geography="US", offering_kind="goods")
A, B = access_for(ALICE, "ws_a"), access_for(BOB, "ws_b")


def manual(price=1, observed="2026-12-01"):
    return {"evidence_mode": "manual", "candidates": [
        {"candidate_id": "cand-1", "query": "portable blender", "observed_at": observed, "score": {"price": price}}]}


@pytest.fixture(params=["sqlite", "postgres"])
def store(request, tmp_path, db_path):
    if request.param == "sqlite":
        with closing(sqlite3.connect(db_path)) as connection:
            for path in RESEARCH_UP_SQL:
                connection.executescript(path.read_text())
        built = ResearchGrantStore(sqlite_connect(db_path), paramstyle="qmark")
    else:
        dsn = request.getfixturevalue("postgres_dsn")
        from backend.deployment.identity_wiring import postgres_connector
        from backend.deployment.migrations import apply_migrations

        connect = postgres_connector(dsn)
        apply_migrations(connect)
        built = ResearchGrantStore(connect)
    for workspace, principal in (("ws_a", ALICE), ("ws_b", BOB)):
        built.create_workspace(workspace, OWNER_TYPE, workspace)
        built.add_member(workspace, principal.issuer, principal.subject, INTERNAL_OPERATOR)
    built.create_workspace("ws_client", CLIENT_TYPE, "client")
    return built


def resolve(store, access=A, now=NOW, **selectors):
    return store.resolve(access, {"query": "portable blender", **selectors}, now=now)


def granted(store, report, since=NOW):
    return store.record_granted(A, "grant-1", SUBJECT, {"supplier_report": report}, read_since=since, now=NOW)


# -- evidence store --


def test_identical_content_is_idempotent_and_changes_add_versions(store):
    first = store.record("ws_a", SUBJECT, {"supplier_report": manual()}, now=NOW)
    again = store.record("ws_a", SUBJECT, {"supplier_report": manual()}, now=NOW + timedelta(hours=1))
    changed = store.record("ws_a", SUBJECT, {"supplier_report": manual(2)}, now=NOW)
    assert [(v[0].version, v[0].created) for v in (first, again, changed)] == [(1, True), (1, False), (2, True)]
    assert again[0].recorded_at == first[0].recorded_at
    assert resolve(store).pillars["supplier_report"]["candidates"][0]["score"] == {"price": 2}


def test_batch_is_all_or_nothing(store):
    bad = manual()
    bad["candidates"][0]["note"] = object()
    with pytest.raises(TypeError):
        store.record("ws_a", SUBJECT, {"consumer_report": manual(), "supplier_report": bad}, now=NOW)
    original = store._sql

    def fail_second(text):
        if "INSERT INTO market_evidence" in text:
            store.seen = getattr(store, "seen", 0) + 1
            if store.seen == 2:
                return "INSERT INTO no_such_table VALUES (1)"
        return original(text)

    store._sql = fail_second
    with pytest.raises(Exception):  # noqa: B017 - driver-specific mapping is tested elsewhere
        store.record("ws_a", SUBJECT, {"consumer_report": manual(), "supplier_report": manual()}, now=NOW)
    store._sql = original
    with pytest.raises(LookupError):
        resolve(store)
    assert store.record("ws_a", SUBJECT, {"consumer_report": manual()}, now=NOW)[0].version == 1


def test_other_workspaces_and_revoked_members_read_nothing(store):
    store.record("ws_a", SUBJECT, {"supplier_report": manual()}, now=NOW)
    with pytest.raises(LookupError):
        resolve(store, B)
    with pytest.raises(WorkspaceAccessDenied):
        resolve(store, dataclasses.replace(B, workspace_id="ws_a"))
    store.add_member("ws_a", BOB.issuer, BOB.subject, CLIENT_VIEWER)
    with pytest.raises(WorkspaceAccessDenied):
        resolve(store, dataclasses.replace(B, workspace_id="ws_a", role=INTERNAL_OPERATOR))
    store.remove_member("ws_a", ALICE.issuer, ALICE.subject)
    with pytest.raises(WorkspaceAccessDenied):
        resolve(store)


def test_same_subject_in_two_workspaces_stays_separate(store):
    store.record("ws_a", SUBJECT, {"supplier_report": manual(1)}, now=NOW)
    store.record("ws_b", SUBJECT, {"supplier_report": manual(9)}, now=NOW)
    assert resolve(store).pillars["supplier_report"]["candidates"][0]["score"] == {"price": 1}
    assert resolve(store, B).pillars["supplier_report"]["candidates"][0]["score"] == {"price": 9}
    assert resolve(store, B).versions[0].version == 1


@pytest.mark.parametrize("workspace", ["ws_client", "ws_unknown"])
def test_client_or_unknown_workspace_cannot_hold_evidence(store, workspace):
    with pytest.raises(StorageConflict):
        store.record(workspace, SUBJECT, {"supplier_report": manual()}, now=NOW)


def test_live_evidence_needs_a_grant_and_a_limit(store):
    live = {**manual(), "evidence_mode": "live_readonly"}
    with pytest.raises(ValueError):
        store.record("ws_a", SUBJECT, {"supplier_report": live}, now=NOW)
    with pytest.raises(GrantNotFound):
        granted(store, live)
    store.issue(A, grant())
    with pytest.raises(GrantNotFound):  # issued, but no request was ever counted under it
        granted(store, live)
    assert reserve(store).status == "contract_satisfied"
    with pytest.raises(GrantNotFound):  # counted before this run began
        granted(store, live, since=NOW + timedelta(seconds=1))
    with pytest.raises(ValueError):
        granted(store, manual())
    assert granted(store, live)[0].created
    with pytest.raises(LookupError):
        resolve(store, now=NOW + timedelta(days=7))
    store.revoke(A, "grant-1", reference="r", now=NOW)
    with pytest.raises(GrantNotFound):
        granted(store, {**live, "note": "after revocation"})
    with pytest.raises(GrantNotFound):
        store.record_granted(B, "grant-1", SUBJECT, {"supplier_report": live}, read_since=NOW, now=NOW)
    with pytest.raises(ValueError):
        store.record("ws_a", SUBJECT, {"supplier_report": {**manual(), "evidence_mode": "fixture"}}, now=NOW)


def test_expired_newest_version_falls_back_to_the_last_valid_one(store):
    store.record("ws_a", SUBJECT, {"supplier_report": manual(1)}, now=NOW)
    store.record("ws_a", SUBJECT, {"supplier_report": manual(2)}, now=NOW, expires_at=NOW + timedelta(days=1))
    assert resolve(store).versions[0].version == 2
    assert resolve(store, now=NOW + timedelta(days=1)).versions[0].version == 1
    assert store.purge_expired(now=NOW + timedelta(days=1)) == 1
    # A purged number is never given to different content.
    assert store.record("ws_a", SUBJECT, {"supplier_report": manual(3)}, now=NOW)[0].version == 3


def test_a_repeated_import_with_a_new_limit_is_not_ignored(store):
    store.record("ws_a", SUBJECT, {"supplier_report": manual()}, now=NOW)
    (limited,) = store.record("ws_a", SUBJECT, {"supplier_report": manual()}, now=NOW, expires_at=NOW + timedelta(days=1))
    assert limited.created


def test_longest_multibyte_subject_fits(store):
    text = "\U0001f600" * 512
    subject = ResearchSubject("cand-1", text, geography=text, language=text, category=text, buyer_context=text)
    assert store.record("ws_a", subject, {"supplier_report": manual()}, now=NOW)[0].created


@pytest.mark.parametrize("text", ["a\x00b", "a\ud800", "a\nb"])
def test_unstorable_subject_text_is_refused(text):
    with pytest.raises(ValueError):
        ResearchSubject("cand-1", text)


def test_concurrent_writers_never_lose_or_duplicate_a_version(store):
    errors, results = [], []

    def write(price):
        try:
            results.append(store.record("ws_a", SUBJECT, {"supplier_report": manual(price)}, now=NOW)[0])
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=write, args=(price % 20,)) for price in range(24)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors
    created = sorted(item.version for item in results if item.created)
    assert created == list(range(1, len(created) + 1)) and 20 <= len(created) <= 24


# -- grants --

REGISTRY = build_credential_registry(generated_at="fixed")
# The shipped registry has no eBay provider, so the tests derive one from an existing read-only entry.
CAPABILITY = dataclasses.replace(
    next(item for item in REGISTRY.capabilities if item.capability_id == "cap-apify-read"), provider_id="ebay")
SHIPPED = next(item for item in REGISTRY.credentials if item.credential_id == "credential-apify")
POLICY = next(item for item in default_approval_policies() if item.request_type == "web_data_acquisition")


def credential(per_minute=30):
    """An active reference exists only in tests; the shipped registry has none."""
    return dataclasses.replace(
        SHIPPED, provider_id="ebay", status="active_reference_only", expires_at="2027-06-01T00:00:00+00:00", linked_approval_policy=POLICY.policy_id,
        rate_limit=dataclasses.replace(SHIPPED.rate_limit, provider_id="ebay", requests_per_minute=per_minute),
    )


def grant(**changes):
    active = credential()
    values = dict(
        grant_id="grant-1", workspace_id="ws_a", approval_request_id="req-1", policy_id=POLICY.policy_id,
        provider_id=CAPABILITY.provider_id, capability_id=CAPABILITY.capability_id, credential_id=active.credential_id,
        scope_ids=("apify:read_only",), fields=("price",), regions=("US",), purpose="market_research",
        max_cost_per_run=0.0, max_monthly_cost=0.0, max_requests_per_window=10, window_seconds=3600,
        terms_review_ref="terms-1", privacy_review_ref="privacy-1", retention_days=7,
        issued_at=NOW - timedelta(hours=1), expires_at=NOW + timedelta(days=2),
        approver_id=ALICE.subject, approver_role=POLICY.required_approver_role,
    )
    return ReadGrant(**{**values, **changes})


def read_request(**changes):
    source = grant()
    values = dict(
        approval_request_id="req-1", workspace_id="ws_a", request_type="web_data_acquisition", side_effect_type="network_read",
        provider_id=source.provider_id, capability_id=source.capability_id, scope_id=source.scope_ids[0],
        fields=("price",), region="US", purpose="market_research", estimated_cost=0.0,
    )
    return ReadRequest(**{**values, **changes})


def reserve(store, access=A, *, now=NOW, active=None, request=None, grant_id="grant-1"):
    return store.reserve(access, grant_id, request or read_request(), credential=active or credential(),
                         capability=CAPABILITY, clock=lambda: now)


def test_grant_round_trip_and_window_limit(store):
    store.issue(A, grant(max_requests_per_window=2))
    assert store.get(A, "grant-1") == grant(max_requests_per_window=2)
    assert [reserve(store).status for _ in range(3)] == ["contract_satisfied", "contract_satisfied", "blocked"]
    assert "rate_window_exceeded" in reserve(store).reasons
    assert reserve(store, now=NOW + timedelta(hours=1)).status == "contract_satisfied"


@pytest.mark.parametrize("change,reason", [
    ({"expires_at": NOW - timedelta(minutes=1)}, "grant_expired"),
    ({"expires_at": NOW + timedelta(days=30)}, "grant_ttl_exceeded"),
    ({"retention_days": 31}, "retention_policy_invalid"),
    ({"terms_review_ref": ""}, "terms_review_missing"),
    ({"approver_role": "workspace_owner"}, "approver_role_invalid"),
])
def test_out_of_policy_grant_never_authorizes(store, change, reason):
    store.issue(A, grant(**change))
    decision = reserve(store)
    assert decision.status == "blocked" and reason in decision.reasons


def test_cost_and_shipped_credentials_are_refused(store):
    store.issue(A, grant(max_cost_per_run=5.0, max_monthly_cost=5.0))
    assert "budget_per_run_exceeded" in reserve(store, request=read_request(estimated_cost=0.01)).reasons
    assert "credential_not_active" in reserve(store, active=SHIPPED).reasons
    assert all(item.status != "active_reference_only" for item in REGISTRY.credentials)


def test_revocation_and_lost_operator_role_stop_the_next_request(store):
    store.issue(A, grant())
    store.add_member("ws_a", BOB.issuer, BOB.subject, INTERNAL_OPERATOR)
    second = dataclasses.replace(B, workspace_id="ws_a")
    assert reserve(store, second).status == "contract_satisfied"
    store.revoke(second, "grant-1", reference="rev-1", now=NOW)
    store.revoke(A, "grant-1", reference="rev-2", now=NOW + timedelta(hours=1))
    assert store.get(A, "grant-1").revocation_ref == "rev-1"
    assert "grant_revoked" in reserve(store).reasons
    store.issue(A, grant(grant_id="grant-2"))
    store.remove_member("ws_a", ALICE.issuer, ALICE.subject)
    with pytest.raises(GrantNotFound):
        reserve(store, second, grant_id="grant-2")
    with pytest.raises(WorkspaceAccessDenied):
        reserve(store, A, grant_id="grant-2")


def test_foreign_or_impersonated_grants_are_refused(store):
    with pytest.raises(WorkspaceAccessDenied):
        store.issue(B, grant())
    with pytest.raises(WorkspaceAccessDenied):
        store.issue(B, grant(workspace_id="ws_b"))
    store.issue(A, grant())
    for call in (lambda: reserve(store, B), lambda: store.get(B, "grant-1"),
                 lambda: store.revoke(B, "grant-1", reference="r", now=NOW)):
        with pytest.raises(GrantNotFound):
            call()


def test_parallel_reservations_cannot_pass_a_shared_credential_limit(store):
    store.issue(A, grant())
    store.issue(A, grant(grant_id="grant-2"))
    active, statuses, errors = credential(per_minute=3), [], []

    def work(number):
        try:
            statuses.append(reserve(store, active=active, grant_id=f"grant-{number % 2 + 1}").status)
        except Exception as exc:  # noqa: BLE001
            errors.append(exc)

    threads = [threading.Thread(target=work, args=(n,)) for n in range(8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors and statuses.count("contract_satisfied") == 3


# -- collection --


class Pages:
    """Synthetic provider. ``script`` gives one entry per call: a row count or an exception."""

    def __init__(self, *script, kind="live"):
        self.script, self.kind, self.calls = list(script), kind, 0
        self.credential_ref = CONFIG.credential_ref

    def __call__(self, request, *, timeout_s):
        step = self.script[self.calls]
        self.calls += 1
        if isinstance(step, Exception):
            raise step
        offset = int(request.params["offset"])
        return {"itemSummaries": [
            {"itemId": f"i{offset + n}", "title": "Blender", "price": {"value": "19.99", "currency": "USD"},
             "itemWebUrl": f"https://www.ebay.com/itm/{offset + n}"} for n in range(step)]}


CONFIG = ebay.EbayBrowseConfig(credential_ref="credential-apify", allow_network=True, transport_kind="live", page_size=50)


@pytest.fixture
def open_adapter_gate(monkeypatch):
    allowed = ebay.EbayBrowseAuthorizationDecision(True, "provider_call", "test", True, (), ())
    monkeypatch.setattr(ebay, "evaluate_ebay_browse_authorization", lambda **_: allowed)


def marketplace(store, transport, *, config=CONFIG, access=A, **options):
    gate = Gate(store, access, "grant-1", read_request(), credential(), CAPABILITY, lambda: NOW)
    return ebay_source("ebay", gate, config, transport, sleep=lambda _: None, **options)


def run(store, *sources, **kwargs):
    return collect(A, SUBJECT, sources, store, clock=lambda: NOW, **kwargs)


def test_shipped_adapter_gate_refuses_before_any_call(store):
    store.issue(A, grant())
    transport = Pages(1)
    result = run(store, marketplace(store, transport))
    assert result.status == "blocked" and result.outcomes[0].reasons == ("approval_denied",) and transport.calls == 0


def test_full_collection_is_stored_and_builds_a_fresh_report(store, open_adapter_gate):
    store.issue(A, grant())
    events = InMemoryEventRepository()
    result = run(store, marketplace(store, Pages(50, 50, 50)), events=events, run_id="run-1")
    (outcome,) = result.outcomes
    assert outcome.status == "recorded" and outcome.calls == 3 and not outcome.complete  # page cap reached
    stored = resolve(store)
    assert stored.pillars["marketplace_report"]["collection_complete"] is False
    row = stored.pillars["marketplace_report"]["candidates"][0]
    assert row["evidence_total"] == 150 and len(row["evidence"]) == collection.MAX_EVIDENCE_ROWS
    report = report_from_evidence("ws_a", stored, now=NOW)
    matrix = {item["pillar"]: item for item in report["evidence_matrix"]}
    assert matrix["marketplace"]["status"] == "supplied" and matrix["marketplace"]["observed_at"].startswith("2026-12-27")
    assert matrix["supplier"]["status"] == "missing"
    (event,) = events.replay()
    assert event.workspace_id == "ws_a" and event.payload["evidence"][0]["version"] == 1
    assert "19.99" not in event.canonical_json()
    with pytest.raises(LookupError):
        resolve(store, now=NOW + timedelta(days=7))


def test_repeat_collection_does_not_add_a_version(store, open_adapter_gate):
    store.issue(A, grant())
    assert run(store, marketplace(store, Pages(2))).outcomes[0].status == "recorded"
    assert run(store, marketplace(store, Pages(2))).outcomes[0].status == "unchanged"


def test_every_retry_is_counted_and_retries_are_bounded(store, open_adapter_gate):
    store.issue(A, grant())
    transport = Pages(TimeoutError(), RuntimeError("secret detail"), 2)
    outcome = run(store, marketplace(store, transport, attempts=3)).outcomes[0]
    assert outcome.status == "recorded" and outcome.calls == transport.calls == 3 and outcome.complete
    transport = Pages(*[TimeoutError()] * 5)
    result = run(store, marketplace(store, transport, attempts=3))
    assert transport.calls == 3 and result.status == "failed" and result.outcomes[0].reasons == ("timeout",)
    transport = Pages(TimeoutError(), 2)
    assert run(store, marketplace(store, transport)).status == "failed" and transport.calls == 1  # default: no retry
    assert resolve(store).versions[0].version == 1  # earlier evidence survives a failed run


@pytest.mark.parametrize("error,code", [
    (ebay.EbayBrowseRateLimitError("x"), "rate_limited"), (PermissionError("x"), "auth_failed"),
])
def test_rate_limit_and_auth_answers_are_not_retried_and_keep_read_pages(store, open_adapter_gate, error, code):
    store.issue(A, grant())
    transport = Pages(50, error)
    result = run(store, marketplace(store, transport))
    assert transport.calls == 2 and result.status == "partial"
    assert result.outcomes[0].reasons == (code,) and not result.outcomes[0].complete
    body = resolve(store).pillars["marketplace_report"]
    assert body["collection_complete"] is False and body["candidates"][0]["evidence_total"] == 50


def test_grant_limit_reached_mid_run_stops_calls(store, open_adapter_gate):
    store.issue(A, grant(max_requests_per_window=1))
    transport = Pages(50, 50)
    outcome = run(store, marketplace(store, transport)).outcomes[0]
    assert transport.calls == 1 and outcome.reasons == ("rate_window_exceeded",) and outcome.status == "recorded"


def test_fixture_transport_is_never_stored(store):
    store.issue(A, grant())
    config = dataclasses.replace(CONFIG, transport_kind="fixture")
    result = run(store, marketplace(store, Pages(1, kind="fixture"), config=config))
    assert result.status == "failed" and result.outcomes[0].reasons == ("evidence_rejected",)
    with pytest.raises(LookupError):
        resolve(store)


def test_one_failing_source_does_not_affect_the_others(store, open_adapter_gate):
    store.issue(A, grant())
    live = json.loads(json.dumps({**manual(), "evidence_mode": "live_readonly"}))

    def crash(subject):
        raise RuntimeError("provider text with a secret")

    result = run(
        store,
        marketplace(store, Pages(3)),
        Source("supplier", "supplier_report", "grant-1", crash),
        Source("consumer", "consumer_report", "no-such-grant", lambda s: SourceReport(live, True, "ok")),
    )
    assert result.status == "partial"
    assert [(o.status, o.reasons) for o in result.outcomes] == [
        ("recorded", ()), ("failed", ("RuntimeError",)), ("blocked", ("grant_not_available",))]
    assert set(resolve(store).pillars) == {"marketplace_report"}



@pytest.mark.parametrize("config,request_changes", [
    (dataclasses.replace(CONFIG, credential_ref="another"), {}),
    (dataclasses.replace(CONFIG, marketplace_id="EBAY_DE"), {}),
    (CONFIG, {"provider_id": "apify"}),
])
def test_grant_for_something_else_cannot_open_the_provider(config, request_changes):
    gate = Gate(None, A, "grant-1", read_request(**request_changes), credential(), CAPABILITY, lambda: NOW)
    with pytest.raises(ValueError):
        ebay_source("ebay", gate, config, Pages(1))


def test_live_transport_with_another_credential_is_refused():
    gate = Gate(None, A, "grant-1", read_request(), credential(), CAPABILITY, lambda: NOW)
    for reference in ("other", None):
        transport = Pages(1)
        transport.credential_ref = reference
        with pytest.raises(ValueError):
            ebay_source("ebay", gate, CONFIG, transport)


def losing(store, change):
    """A transport whose first page succeeds and then triggers ``change``."""
    pages = Pages(50, 50)

    def call(request, *, timeout_s):
        body = pages(request, timeout_s=timeout_s)
        change()
        return body

    call.kind, call.pages, call.credential_ref = "live", pages, CONFIG.credential_ref
    return call


def test_losing_access_mid_run_ends_it_and_stores_nothing(store, open_adapter_gate):
    store.issue(A, grant())
    store.add_member("ws_a", BOB.issuer, BOB.subject, INTERNAL_OPERATOR)
    second = dataclasses.replace(B, workspace_id="ws_a")
    transport = losing(store, lambda: store.remove_member("ws_a", BOB.issuer, BOB.subject))
    events = InMemoryEventRepository()
    unused = Source("supplier", "supplier_report", "grant-1", lambda s: pytest.fail("ran after access was lost"))
    with pytest.raises(WorkspaceAccessDenied):
        collect(second, SUBJECT, [marketplace(store, transport, access=second), unused], store,
                clock=lambda: NOW, events=events, run_id="r")
    assert transport.pages.calls == 1
    (event,) = events.replay()
    assert [(item["reasons"], item["calls"]) for item in event.payload["sources"]] == [
        (["workspace_not_authorized"], 1), (["run_ended"], 0)]
    with pytest.raises(LookupError):
        resolve(store)


def test_revocation_mid_run_stops_calls_and_discards_the_pages(store, open_adapter_gate):
    store.issue(A, grant())
    transport = losing(store, lambda: store.revoke(A, "grant-1", reference="r", now=NOW))
    (outcome,) = run(store, marketplace(store, transport)).outcomes
    assert transport.pages.calls == 1 and outcome.status == "blocked" and outcome.calls == 1
    with pytest.raises(LookupError):
        resolve(store)


def test_unstorable_result_fails_only_its_own_source(store, open_adapter_gate):
    store.issue(A, grant())
    store.record("ws_a", dataclasses.replace(SUBJECT, offering_kind="service"), {"supplier_report": manual()}, now=NOW)
    events = InMemoryEventRepository()
    result = run(store, marketplace(store, Pages(1)), events=events, run_id="r")
    assert result.outcomes[0].reasons == ("evidence_not_stored",) and len(events.replay()) == 1


# -- stored evidence to synthesis, Decimal economics and TrustOS --


def test_stored_evidence_reaches_decimal_economics_and_trustos(store, open_adapter_gate, tmp_path):
    store.issue(A, grant())
    run(store, marketplace(store, Pages(50, 50, 50)))
    store.record("ws_a", SUBJECT, {"supplier_report": manual()}, now=NOW)
    stored = resolve(store)

    unknown = evaluate_stored_opportunity(stored, run_id="r-1", now=NOW).to_dict()["decisions"][0]
    assert unknown["synthesis"]["status"] == "derived"
    assert unknown["scenarios"]["base"] == {"status": "unavailable", "missing_inputs": ["price", "product_cost", "shipping"]}
    assert not any("freshness" in item for item in unknown["blockers"]) and unknown["readiness"] != "ready"

    registry = WorkspaceRegistry(str(tmp_path / "workspaces.json"))
    workspace = registry.register(ClientWorkspace("ws_a", "Mine", "internal"))
    known = {"currency": "USD", "price": "19.99", "product_cost": "7.10", "assumptions": {"supplier_shipping": "3.25"}}
    decision = evaluate_stored_opportunity(
        stored, run_id="r-1", now=NOW, economics=known, workspace=workspace, registry=registry,
    ).to_dict()["decisions"][0]
    assert decision["scenarios"]["base"]["net_sales"]["amount"] == "19.99"
    assert "return_rate" in decision["scenarios"]["base"]["missing_inputs"]  # an unknown rate is never read as zero
    assert decision["trustos_export"]["status"] == "validated"
    assert decision["trustos_export"]["payload"]["workspace_id"] == "ws_a"


def test_evidence_cannot_be_exported_for_another_workspace(store, tmp_path):
    store.record("ws_a", SUBJECT, {"supplier_report": manual()}, now=NOW)
    registry = WorkspaceRegistry(str(tmp_path / "workspaces.json"))
    other = registry.register(ClientWorkspace("ws_b", "Other", "internal"))
    with pytest.raises(ValueError):
        evaluate_stored_opportunity(resolve(store), run_id="r", now=NOW, workspace=other, registry=registry)
    with pytest.raises(ValueError):
        report_from_evidence("ws_b", resolve(store), now=NOW)


def test_stale_and_undated_evidence_is_named(store):
    store.record("ws_a", SUBJECT, {"supplier_report": manual(observed="2025-01-01"), "consumer_report": manual(observed="")}, now=NOW)
    gaps = evaluate_stored_opportunity(resolve(store), run_id="r-1", now=NOW).to_dict()["decisions"][0]["evidence_gaps"]
    assert {"supply_evidence_stale", "consumer_evidence_unknown"} <= set(gaps)


# -- PostgreSQL only: lock timing and the operator command --


@pytest.mark.parametrize("change", ["revoke", "remove_member"])
def test_authority_lost_while_a_write_waits_for_its_lock_stops_the_write(postgres_dsn, change):  # noqa: F811
    from backend.deployment.identity_wiring import postgres_connector
    from backend.deployment.migrations import apply_migrations

    connect = postgres_connector(postgres_dsn)
    apply_migrations(connect)
    owner = ResearchGrantStore(connect)
    owner.create_workspace("ws_a", OWNER_TYPE, "a")
    owner.add_member("ws_a", ALICE.issuer, ALICE.subject, INTERNAL_OPERATOR)
    owner.issue(A, grant())
    assert reserve(owner).status == "contract_satisfied"
    owner.record("ws_a", SUBJECT, {"consumer_report": manual()}, now=NOW)
    errors = []

    def write():
        try:
            granted(owner, {**manual(), "evidence_mode": "live_readonly"})
        except Exception as exc:  # noqa: BLE001
            errors.append(type(exc))

    writer = threading.Thread(target=write)
    with connect() as holder, closing(connect()) as watcher:
        holder.execute("UPDATE market_research_subjects SET revision = revision")
        writer.start()
        deadline = time.monotonic() + 4
        while not watcher.execute("SELECT count(*) FROM pg_locks WHERE NOT granted").fetchone()[0]:
            assert time.monotonic() < deadline, "the write never waited"
            watcher.rollback()
            time.sleep(0.01)
        if change == "revoke":
            owner.revoke(A, "grant-1", reference="r", now=NOW)
        else:
            owner.remove_member("ws_a", ALICE.issuer, ALICE.subject)
    writer.join(10)
    assert errors == [GrantNotFound if change == "revoke" else WorkspaceAccessDenied]


def test_import_command_checks_first_and_writes_only_with_apply(postgres_dsn, tmp_path, monkeypatch, capsys):  # noqa: F811
    from backend.deployment.identity_wiring import postgres_connector
    from backend.deployment.migrations import apply_migrations
    from scripts import market_evidence_admin as admin

    connect = postgres_connector(postgres_dsn)
    apply_migrations(connect)
    owner = ResearchGrantStore(connect)
    owner.create_workspace("ws_a", OWNER_TYPE, "a")
    owner.add_member("ws_a", ALICE.issuer, ALICE.subject, INTERNAL_OPERATOR)
    monkeypatch.setenv("DATABASE_URL", postgres_dsn)
    path = tmp_path / "evidence.json"
    path.write_text(json.dumps({"workspace_id": "ws_a", "candidate_id": "cand-1", "supplier_report": manual()}))
    arguments = ["import", "--workspace", "ws_a", "--file", str(path)]
    assert admin.main(arguments) == 0
    with pytest.raises(LookupError):
        resolve(owner)
    assert admin.main([*arguments, "--apply"]) == 0
    assert resolve(owner).versions[0].version == 1
    path.write_text(json.dumps({"workspace_id": "ws_a", "candidate_id": "cand-1", "supplier_report": {**manual(), "evidence_mode": "live_readonly"}}))
    assert admin.main([*arguments, "--apply"]) != 0
    assert postgres_dsn not in "".join(capsys.readouterr())
