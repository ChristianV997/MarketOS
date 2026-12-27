"""Private review projections and explicit dependency composition controls."""
from dataclasses import replace
from datetime import datetime, timedelta, timezone
import importlib.util
import os

import pytest

from backend.contracts.events import Event
from backend.events.repository import InMemoryEventRepository
from backend.execution_cockpit import review_intake as intake
from backend.identity.roles import INTERNAL_OPERATOR
from backend.identity.workspaces import WorkspaceAccess
from evaluation.companyos.approval_ledger import transition_status

NOW = datetime(2026, 10, 15, 12, tzinfo=timezone.utc)
ACCESS = WorkspaceAccess("fixture", "operator", "ws-a", "internal", "Fixture operator", INTERNAL_OPERATOR)

# The composed suite imports C's real fixture, which itself uses A's real
# reviewed-event builder. Main-only tests do not fake those dependencies.
if importlib.util.find_spec("tests.test_campaign_budget_review") is not None:
    from tests.test_campaign_budget_review import campaign_review_fixture  # noqa: F401


def _fixture_projection(repository=None, **overrides):
    kwargs = dict(request_type="ad_budget_change", action_name="scale_up",
                  target_hash="a"*64, source_hash="b"*64,
                  details={"currency": "MXN", "proposed": "110.00", "current": "100.00"},
                  as_of=NOW, expires_at=NOW + timedelta(hours=1), currency="MXN",
                  repository=repository)
    return intake._project(ACCESS, **{**kwargs, **overrides})


def _require_dependency(name):
    if importlib.util.find_spec(name) is None:
        if os.getenv("MARKETOS_REQUIRE_MANAGED_REVIEW_COMPOSITION") == "1":
            pytest.fail("required managed review dependency is absent")
        pytest.skip("requires composed PR dependencies; mandatory in composed verification")


def test_existing_offline_contracts_remain_blocked_and_default_is_no_persistence():
    result = _fixture_projection()
    assert result.request.status == "blocked_by_policy"
    assert result.request.request_type == "ad_budget_change"
    assert result.request.requested_budget_cap.currency == "MXN"
    assert result.request.requested_budget_cap.per_run == 0
    assert result.governor.simulated_only
    assert result.governor.outcome == "hard_block"
    assert result.action.action_type == "advisory_manual"
    assert result.action.safe_payload == {} and result.action.safe_endpoint == ""
    assert result.event.payload["execution_authorized"] is False
    assert result.receipt is None
    with pytest.raises(ValueError, match="offline mode cannot grant live approval"):
        transition_status(result.request, "approved")


def test_receipt_replay_uses_existing_event_repository_not_registry():
    repo = InMemoryEventRepository()
    first = _fixture_projection(repo)
    replay = _fixture_projection(repo)
    assert first.event.replay_hash() == replay.event.replay_hash()
    assert first.receipt.appended and replay.receipt.idempotent
    assert len(repo.replay()) == 1
    changed = _fixture_projection(repo, details={"proposed": "105.00"})
    assert changed.event.event_id != first.event.event_id
    assert len(repo.replay()) == 2


def test_reused_id_with_conflicting_body_fails_closed():
    repo = InMemoryEventRepository()
    event = _fixture_projection().event
    repo.append(replace(event, payload={**event.payload, "execution_authorized": True}))
    with pytest.raises(intake.ReviewUnavailable, match="review_receipt_conflict"):
        _fixture_projection(repo)


def test_nonlocal_repository_and_expired_intent_are_rejected():
    with pytest.raises(intake.ReviewUnavailable, match="review_repository_not_local"):
        _fixture_projection(object())
    with pytest.raises(intake.ReviewUnavailable, match="review_expired"):
        _fixture_projection(expires_at=NOW)


def test_cross_workspace_or_non_operator_rejected():
    with pytest.raises(PermissionError):
        intake._scope(ACCESS, "other")
    with pytest.raises(PermissionError):
        intake._scope(replace(ACCESS, role="client_viewer"), ACCESS.workspace_id)


def test_client_service_operator_cannot_stage_internal_review_receipt():
    from backend.identity.repository import CLIENT_TYPE
    access = replace(ACCESS, workspace_type=CLIENT_TYPE)
    repo = InMemoryEventRepository()
    with pytest.raises(PermissionError, match="review_workspace_denied"):
        intake._project(access, request_type="ad_budget_change", action_name="scale_up",
                        target_hash="a" * 64, source_hash="b" * 64,
                        details={"proposed": "110.00"}, as_of=NOW,
                        expires_at=NOW + timedelta(hours=1), repository=repo)
    assert not list(repo.replay())


def test_missing_dependencies_fail_closed(monkeypatch):
    import builtins
    original = builtins.__import__
    def unavailable(name, *args, **kwargs):
        if name in {"backend.optimization.campaign_budget_review", "services.sales_automation.pilot"}:
            raise ImportError("test")
        return original(name, *args, **kwargs)
    monkeypatch.setattr(builtins, "__import__", unavailable)
    with pytest.raises(intake.ReviewUnavailable, match="campaign_review_dependency_unavailable"):
        intake.prepare_campaign_budget_review(object(), access=ACCESS)
    with pytest.raises(intake.ReviewUnavailable, match="sales_review_dependency_unavailable"):
        intake.prepare_sales_review([], access=ACCESS, inbox=object(), approved_faq_context={},
                                    conversation_id="unused", as_of=NOW)


def test_actual_campaign_review_intake_composed(request):
    _require_dependency("backend.optimization.campaign_budget_review")
    _require_dependency("services.ecommerce_operator.reviewed_events")
    # Fixture imported above only when actual composed source exists.
    build = request.getfixturevalue("campaign_review_fixture")
    campaign = build(cap=110)
    access = replace(ACCESS, workspace_id=campaign.scope.workspace_id)
    repo = InMemoryEventRepository()
    outcome = intake.prepare_campaign_budget_review(campaign, access=access, repository=repo)
    detail = outcome.event.payload["details"]
    assert detail["currency"] == "MXN" and detail["proposed"] == "110.0"
    assert detail["campaign_id"] == campaign.scope.campaign_id
    assert detail["cohort_cutoff_at"] == "2026-10-15T06:00:00+00:00"
    assert detail["cohort_measurement_basis"] == "reviewed_capture_cohort_through_cutoff"
    # A still-valid cohort can expire before budget or source references.
    short_policy = replace(campaign.policy, max_cohort_age_hours=7)
    short_cohort = intake.prepare_campaign_budget_review(replace(campaign, policy=short_policy), access=access)
    assert short_cohort.event.payload["expires_at"] == "2026-10-15T13:00:00+00:00"
    assert short_cohort.event.payload["details"]["max_cohort_age_hours"] == 7
    with pytest.raises(intake.ReviewUnavailable, match="campaign_review_not_actionable"):
        intake.prepare_campaign_budget_review(replace(campaign, policy=replace(campaign.policy,
                                                    max_cohort_age_hours=6)), access=access)
    assert outcome.governor.outcome == "hard_block" and outcome.receipt.appended
    assert intake.prepare_campaign_budget_review(campaign, access=access, repository=repo).receipt.idempotent
    # A short-lived independently reviewed coverage proof must also bound
    # the receipt's lifetime, not merely the budget snapshot commitment.
    from backend.optimization.campaign_budget_review import campaign_coverage_hash, budget_snapshot_hash
    cutoff = campaign.as_of + timedelta(minutes=30)
    coverage = replace(campaign.budget.coverage_reference, valid_until=cutoff.isoformat())
    budget = replace(campaign.budget, coverage_reference=coverage)
    budget = replace(budget, coverage_reference=replace(coverage, snapshot_hash=campaign_coverage_hash(budget)))
    budget = replace(budget, reference=replace(budget.reference, snapshot_hash=budget_snapshot_hash(budget)))
    shortened = intake.prepare_campaign_budget_review(replace(campaign, budget=budget), access=access)
    assert shortened.event.payload["expires_at"] == cutoff.isoformat()
    assert shortened.event.event_id != outcome.event.event_id
    with pytest.raises(intake.ReviewUnavailable, match="campaign_review_not_actionable"):
        intake.prepare_campaign_budget_review(replace(campaign, budget=replace(campaign.budget,
                                                    campaign_products=(), coverage_reference=None)), access=access)
    reduction = intake.prepare_campaign_budget_review(build(supplier_cost=75), access=access)
    assert reduction.event.payload["action"] == "scale_down"
    assert reduction.event.payload["details"]["proposed"] == "80.0"
    with pytest.raises(intake.ReviewUnavailable, match="campaign_review_not_actionable"):
        intake.prepare_campaign_budget_review(build(min_orders=7), access=access)
    with pytest.raises(PermissionError):
        intake.prepare_campaign_budget_review(campaign, access=ACCESS)
    stale = replace(campaign, as_of=campaign.as_of + timedelta(days=3))
    with pytest.raises(intake.ReviewUnavailable, match="campaign_review_not_actionable"):
        intake.prepare_campaign_budget_review(stale, access=access)
    swapped = {**campaign.source_reviews, "payments": campaign.source_reviews["claims"],
               "claims": campaign.source_reviews["payments"]}
    with pytest.raises(intake.ReviewUnavailable, match="campaign_review_not_actionable"):
        intake.prepare_campaign_budget_review(replace(campaign, source_reviews=swapped), access=access)
    with pytest.raises(intake.ReviewUnavailable, match="campaign_review_requires_typed_source"):
        intake.prepare_campaign_budget_review({"action": "scale_up"}, access=access)


def test_actual_supervised_sales_intake_replays_new_optout_and_handoff():
    _require_dependency("services.sales_automation.pilot")
    from services.sales_automation.pilot import PilotInbox
    inbox = PilotInbox("ws-a", "fixture-inbox", "whatsapp", "car_sales", "faq-v1")
    conversation = inbox.conversation_id("fixture-contact", "fixture-conversation")
    def event(key, ts, message=None, consent=None):
        payload = {"inbox_id": inbox.inbox_id, "channel": inbox.channel,
                   "contact_id": "fixture-contact", "conversation_id": "fixture-conversation"}
        if consent is None:
            typ, source = "sales.inbound_message", "chatwoot"
            payload.update(message=message, direction="incoming", message_id=key)
        else:
            typ, source = "sales.outreach_consent", "marketos.operator"
            payload.update(granted=consent, evidence_ref="fixture-consent")
        return Event(key, inbox.workspace_id, "sales_conversation", conversation, typ, 1, ts,
                     source=source, payload=payload)
    as_of = datetime.fromtimestamp(20000, timezone.utc)
    faq = {"What are your opening hours?": "Private fixture answer"}
    consent = event("consent", 20, consent=True)
    first = event("first", 100, "What are your opening hours?")
    kwargs = dict(access=ACCESS, inbox=inbox, approved_faq_context=faq,
                  conversation_id=conversation, as_of=as_of)
    repo = InMemoryEventRepository()
    review = intake.prepare_sales_review([first, consent], repository=repo, **kwargs)
    assert review.event.payload["action"] == "follow_up_review"
    assert "Private fixture answer" not in review.event.canonical_json()
    assert "fixture-contact" not in review.event.canonical_json()
    assert review.request.status == "blocked_by_policy"
    assert intake.prepare_sales_review([consent, first, first], repository=repo, **kwargs).receipt.idempotent
    with pytest.raises(intake.ReviewUnavailable, match="sales_review_not_actionable"):
        intake.prepare_sales_review([first, consent, event("stop", 500, "unsubscribe")], **kwargs)
    with pytest.raises(intake.ReviewUnavailable, match="sales_review_superseded"):
        intake.prepare_sales_review([first, consent, event("new", 500, "What is your price?")],
                                    expected_review_id=review.event.payload["details"]["review_id"], **kwargs)
    handoff = intake.prepare_sales_review([event("price", 100, "What is the price?")], **kwargs)
    assert handoff.event.payload["action"] == "human_handoff"
    assert handoff.request.request_type == "crm_mutation"
    assert handoff.event.payload["execution_authorized"] is False


def _manual_campaign(request):
    _require_dependency("backend.optimization.campaign_budget_review")
    _require_dependency("services.ecommerce_operator.reviewed_events")
    campaign = request.getfixturevalue("campaign_review_fixture")(cap=110)
    return campaign, replace(ACCESS, workspace_id=campaign.scope.workspace_id)


def _post_budget(campaign, captured_at, *, amount=110, suffix="after"):
    from backend.economics.kernel import Money
    from tests.test_campaign_budget_review import _seal_budget
    budget = campaign.budget
    ref = replace(
        budget.reference, evidence_id="budget-" + suffix,
        document_ref="synthetic-private-budget-document-" + suffix,
        captured_at=captured_at.isoformat(),
    )
    coverage = replace(
        budget.coverage_reference, evidence_id="coverage-" + suffix,
        document_ref="synthetic-private-coverage-document-" + suffix,
        captured_at=captured_at.isoformat(),
    )
    return _seal_budget(replace(budget, daily_budget=Money(amount, campaign.scope.currency),
                                reference=ref, coverage_reference=coverage))


def test_manual_disposition_requires_exact_receipt_and_one_semantic_slot(request, tmp_path):
    from backend.events.repository import JsonlEventRepository
    campaign, access = _manual_campaign(request)
    path = tmp_path / "review-disposition.jsonl"
    repo = JsonlEventRepository(path)
    decision_at = campaign.as_of + timedelta(minutes=1)
    preview = intake.prepare_campaign_budget_review(campaign, access=access)
    kwargs = {
        "access": access, "expected_review_id": preview.event.event_id,
        "disposition": "selected_for_manual_review", "decided_at": decision_at,
    }
    with pytest.raises(intake.ReviewUnavailable, match="review_receipt_missing_or_conflicting"):
        intake.record_campaign_review_disposition(campaign, **kwargs, repository=repo)
    assert not path.exists()
    original = intake.prepare_campaign_budget_review(campaign, access=access, repository=repo)
    with pytest.raises(intake.ReviewUnavailable, match="review_disposition_invalid"):
        intake.record_campaign_review_disposition(campaign, **{**kwargs, "disposition": "approved"}, repository=repo)
    with pytest.raises(intake.ReviewUnavailable, match="review_disposition_outside_window"):
        intake.record_campaign_review_disposition(campaign, **{**kwargs, "decided_at": campaign.as_of-timedelta(seconds=1)}, repository=repo)
    with pytest.raises(intake.ReviewUnavailable, match="review_disposition_outside_window"):
        intake.record_campaign_review_disposition(campaign, **{**kwargs, "decided_at": datetime.fromisoformat(original.event.payload["expires_at"])}, repository=repo)
    with pytest.raises(PermissionError):
        intake.record_campaign_review_disposition(campaign, **{**kwargs, "access": replace(access, workspace_id="foreign")}, repository=repo)
    with pytest.raises(intake.ReviewUnavailable, match="review_selection_mismatch"):
        intake.record_campaign_review_disposition(campaign, **{**kwargs, "access": replace(access, subject="other-operator")}, repository=repo)
    assert len(repo.replay()) == 1
    selected = intake.record_campaign_review_disposition(campaign, **kwargs, repository=repo)
    assert selected.receipt.appended
    assert selected.event.payload["disposition"] == "selected_for_manual_review"
    assert selected.event.payload["execution_authorized"] is False
    assert selected.event.payload["approval_status"] == "blocked_by_policy"
    assert selected.event.causation_id == original.event.event_id
    assert selected.event.payload["review_hash"] == original.event.replay_hash()
    repo = JsonlEventRepository(path)
    before = path.read_bytes()
    retry = intake.record_campaign_review_disposition(campaign, **kwargs, repository=repo)
    assert retry.receipt.idempotent and retry.event.replay_hash() == selected.event.replay_hash()
    with pytest.raises(intake.ReviewUnavailable, match="review_receipt_conflict"):
        intake.record_campaign_review_disposition(campaign, **{**kwargs, "disposition": "declined"}, repository=repo)
    assert path.read_bytes() == before
    # Fresh time yields a different review ID but cannot create a competing
    # disposition for the same budget observation/proposal.
    refreshed = replace(campaign, as_of=campaign.as_of+timedelta(seconds=1))
    later = intake.prepare_campaign_budget_review(refreshed, access=access, repository=repo)
    assert later.event.event_id != original.event.event_id
    with pytest.raises(intake.ReviewUnavailable, match="review_receipt_conflict"):
        intake.record_campaign_review_disposition(refreshed, **{**kwargs, "expected_review_id": later.event.event_id}, repository=repo)
    other_access = replace(access, subject="other-operator")
    other_review = intake.prepare_campaign_budget_review(refreshed, access=other_access, repository=repo)
    with pytest.raises(intake.ReviewUnavailable, match="review_receipt_conflict"):
        intake.record_campaign_review_disposition(refreshed, **{
            **kwargs, "expected_review_id": other_review.event.event_id, "access": other_access,
        }, repository=repo)
    assert len(repo.replay(event_type="operator.review_disposition_recorded")) == 1


def test_newer_campaign_budget_blocks_old_disposition_after_cold_replay(request, tmp_path):
    from backend.events.repository import JsonlEventRepository

    campaign, access = _manual_campaign(request)
    path = tmp_path / "superseded-budget.jsonl"
    repo = JsonlEventRepository(path)
    original = intake.prepare_campaign_budget_review(campaign, access=access, repository=repo)
    captured = campaign.as_of + timedelta(minutes=1)
    newer = replace(campaign, budget=_post_budget(campaign, captured, amount=105),
                    as_of=captured + timedelta(minutes=1))
    replacement = intake.prepare_campaign_budget_review(newer, access=access, repository=repo)
    # Re-preparing old evidence later must not make its snapshot current again.
    stale_again = replace(campaign, as_of=newer.as_of + timedelta(seconds=1))
    stale = intake.prepare_campaign_budget_review(stale_again, access=access, repository=repo)
    decision_at = newer.as_of + timedelta(minutes=1)
    before = path.read_bytes()
    for current_repo in (repo, JsonlEventRepository(path)):
        for source, review in ((campaign, original), (stale_again, stale)):
            with pytest.raises(intake.ReviewUnavailable, match="review_disposition_superseded"):
                intake.record_campaign_review_disposition(
                    source, access=access, expected_review_id=review.event.event_id,
                    disposition="selected_for_manual_review", decided_at=decision_at,
                    repository=current_repo,
                )
        assert path.read_bytes() == before

    selected = intake.record_campaign_review_disposition(
        newer, access=access, expected_review_id=replacement.event.event_id,
        disposition="selected_for_manual_review", decided_at=decision_at,
        repository=JsonlEventRepository(path),
    )
    assert selected.event.payload["execution_authorized"] is False
    assert selected.event.payload["approval_status"] == "blocked_by_policy"
    retry = intake.record_campaign_review_disposition(
        newer, access=access, expected_review_id=replacement.event.event_id,
        disposition="selected_for_manual_review", decided_at=decision_at,
        repository=JsonlEventRepository(path),
    )
    assert retry.receipt.idempotent


def test_observed_budget_supersedes_selection_but_exact_historical_retry_is_idempotent(request, tmp_path):
    from backend.events.repository import JsonlEventRepository

    campaign, access = _manual_campaign(request)
    path = tmp_path / "observed-supersedes.jsonl"
    repo = JsonlEventRepository(path)
    original = intake.prepare_campaign_budget_review(campaign, access=access, repository=repo)
    kwargs = dict(access=access, expected_review_id=original.event.event_id,
                  disposition="selected_for_manual_review", decided_at=campaign.as_of + timedelta(minutes=1))
    selected = intake.record_campaign_review_disposition(campaign, **kwargs, repository=repo)
    observed_at = campaign.as_of + timedelta(minutes=3)
    observed = _post_budget(campaign, campaign.as_of + timedelta(minutes=2), amount=105)
    intake.record_campaign_budget_observation(
        campaign, access=access, expected_review_id=original.event.event_id,
        expected_disposition_id=selected.event.event_id, observed_budget=observed,
        observed_at=observed_at, repository=repo,
    )
    before = path.read_bytes()
    cold = JsonlEventRepository(path)
    with pytest.raises(intake.ReviewUnavailable, match="review_disposition_superseded"):
        intake.record_campaign_review_disposition(
            campaign, **{**kwargs, "decided_at": observed_at + timedelta(minutes=1)}, repository=cold,
        )
    assert intake.record_campaign_review_disposition(campaign, **kwargs, repository=cold).receipt.idempotent
    assert path.read_bytes() == before


def test_same_snapshot_different_policy_cannot_open_another_disposition_slot(request):
    from backend.economics.kernel import Money

    campaign, access = _manual_campaign(request)
    repo = InMemoryEventRepository()
    first = intake.prepare_campaign_budget_review(campaign, access=access, repository=repo)
    changed = replace(campaign, policy=replace(campaign.policy, daily_budget_cap=Money(105, campaign.scope.currency)))
    second = intake.prepare_campaign_budget_review(changed, access=access, repository=repo)
    assert first.event.payload["details"]["proposed"] != second.event.payload["details"]["proposed"]
    kwargs = dict(access=access, disposition="selected_for_manual_review",
                  decided_at=campaign.as_of + timedelta(minutes=1), repository=repo)
    intake.record_campaign_review_disposition(campaign, expected_review_id=first.event.event_id, **kwargs)
    with pytest.raises(intake.ReviewUnavailable, match="review_receipt_conflict"):
        intake.record_campaign_review_disposition(changed, expected_review_id=second.event.event_id, **kwargs)


def test_conflicting_budget_commitments_at_same_capture_time_fail_closed(request):
    campaign, access = _manual_campaign(request)
    repo = InMemoryEventRepository()
    original = intake.prepare_campaign_budget_review(campaign, access=access, repository=repo)
    captured = datetime.fromisoformat(campaign.budget.reference.captured_at.replace("Z", "+00:00"))
    conflicting = replace(campaign, budget=_post_budget(campaign, captured, amount=105))
    other = intake.prepare_campaign_budget_review(conflicting, access=access, repository=repo)
    for source, review in ((campaign, original), (conflicting, other)):
        with pytest.raises(intake.ReviewUnavailable, match="review_disposition_superseded"):
            intake.record_campaign_review_disposition(
                source, access=access, expected_review_id=review.event.event_id,
                disposition="selected_for_manual_review", decided_at=campaign.as_of + timedelta(minutes=1),
                repository=repo,
            )
    assert not repo.replay(event_type="operator.review_disposition_recorded")


@pytest.mark.parametrize("amount,classification", [(110, "matching_proposal"), (105, "different_observed_budget")])
def test_campaign_budget_observation_requires_independent_evidence_and_cold_replay(request, tmp_path, amount, classification):
    from backend.events.repository import JsonlEventRepository
    campaign, access = _manual_campaign(request)
    path = tmp_path / "observed-budget.jsonl"
    repo = JsonlEventRepository(path)
    original = intake.prepare_campaign_budget_review(campaign, access=access, repository=repo)
    decision_at = campaign.as_of+timedelta(minutes=1)
    selected = intake.record_campaign_review_disposition(
        campaign, access=access, expected_review_id=original.event.event_id,
        disposition="selected_for_manual_review", decided_at=decision_at, repository=repo,
    )
    captured = decision_at+timedelta(minutes=1)
    observed = _post_budget(campaign, captured, amount=amount)
    kwargs = dict(access=access, expected_review_id=original.event.event_id,
                  expected_disposition_id=selected.event.event_id, observed_budget=observed,
                  observed_at=captured+timedelta(minutes=1))
    result = intake.record_campaign_budget_observation(campaign, **kwargs, repository=repo)
    assert result.receipt.appended
    assert result.event.payload["observation"] == classification
    assert float(result.event.payload["observed"]) == amount
    assert result.event.payload["operator_action_verified"] is False
    assert result.event.payload["incremental_lift"] is None
    assert result.event.payload["execution_authorized"] is False
    assert result.event.payload["approval_status"] == "blocked_by_policy"
    assert result.event.causation_id == selected.event.event_id
    assert result.event.payload["disposition_hash"] == selected.event.replay_hash()
    before = path.read_bytes()
    assert b"synthetic-private-budget-document" not in before and b"synthetic-private-coverage-document" not in before
    repo = JsonlEventRepository(path)
    retry = intake.record_campaign_budget_observation(campaign, **kwargs, repository=repo)
    assert retry.receipt.idempotent and retry.event.replay_hash() == result.event.replay_hash()
    different = _post_budget(campaign, captured, amount=105 if amount == 110 else 110, suffix="different")
    with pytest.raises(intake.ReviewUnavailable, match="review_receipt_conflict"):
        intake.record_campaign_budget_observation(campaign, **{**kwargs, "observed_budget": different}, repository=repo)
    assert len(repo.replay()) == 3 and path.read_bytes() == before


@pytest.mark.parametrize("history_kind", ["review", "observation"])
@pytest.mark.parametrize("relation", ["older", "equal", "newer"])
def test_new_observation_checks_current_campaign_history_after_disposition(
    request, tmp_path, history_kind, relation,
):
    from backend.events.repository import JsonlEventRepository

    campaign, access = _manual_campaign(request)
    path = tmp_path / "observation-history.jsonl"
    repo = JsonlEventRepository(path)
    start = campaign.as_of
    original = intake.prepare_campaign_budget_review(campaign, access=access, repository=repo)
    selected = intake.record_campaign_review_disposition(
        campaign, access=access, expected_review_id=original.event.event_id,
        disposition="selected_for_manual_review", decided_at=start + timedelta(seconds=60),
        repository=repo,
    )
    candidate_time = start + timedelta(seconds=180)
    history_time = start + timedelta(seconds={"older": 200, "equal": 180, "newer": 160}[relation])
    if history_kind == "review":
        other = replace(campaign, budget=_post_budget(campaign, history_time, amount=105, suffix="other"),
                        as_of=start + timedelta(seconds=220))
        intake.prepare_campaign_budget_review(other, access=access, repository=repo)
    else:
        other = replace(campaign, budget=_post_budget(campaign, start + timedelta(seconds=90),
                                                      amount=105, suffix="other"),
                        as_of=start + timedelta(seconds=100))
        other_review = intake.prepare_campaign_budget_review(other, access=access, repository=repo)
        other_selection = intake.record_campaign_review_disposition(
            other, access=access, expected_review_id=other_review.event.event_id,
            disposition="selected_for_manual_review", decided_at=start + timedelta(seconds=110),
            repository=repo,
        )
        intake.record_campaign_budget_observation(
            other, access=access, expected_review_id=other_review.event.event_id,
            expected_disposition_id=other_selection.event.event_id,
            observed_budget=_post_budget(other, history_time, amount=105, suffix="other-result"),
            observed_at=start + timedelta(seconds=230), repository=repo,
        )
    kwargs = dict(access=access, expected_review_id=original.event.event_id,
                  expected_disposition_id=selected.event.event_id,
                  observed_budget=_post_budget(campaign, candidate_time, amount=110, suffix="candidate"),
                  observed_at=start + timedelta(seconds=240))
    before = path.read_bytes()
    if relation == "newer":
        result = intake.record_campaign_budget_observation(campaign, **kwargs, repository=JsonlEventRepository(path))
        assert result.receipt.appended
        assert result.event.payload["execution_authorized"] is False
        assert result.event.payload["approval_status"] == "blocked_by_policy"
        assert intake.record_campaign_budget_observation(
            campaign, **kwargs, repository=JsonlEventRepository(path),
        ).receipt.idempotent
        return
    for current in (repo, JsonlEventRepository(path)):
        with pytest.raises(intake.ReviewUnavailable, match="review_observation_superseded"):
            intake.record_campaign_budget_observation(campaign, **kwargs, repository=current)
        assert path.read_bytes() == before


def test_observation_exact_historical_retry_survives_later_conflicting_history(request, tmp_path):
    from backend.events.repository import JsonlEventRepository

    campaign, access = _manual_campaign(request)
    path = tmp_path / "observation-retry.jsonl"
    repo = JsonlEventRepository(path)
    original = intake.prepare_campaign_budget_review(campaign, access=access, repository=repo)
    selected = intake.record_campaign_review_disposition(
        campaign, access=access, expected_review_id=original.event.event_id,
        disposition="selected_for_manual_review", decided_at=campaign.as_of + timedelta(minutes=1),
        repository=repo,
    )
    captured = campaign.as_of + timedelta(minutes=2)
    kwargs = dict(access=access, expected_review_id=original.event.event_id,
                  expected_disposition_id=selected.event.event_id,
                  observed_budget=_post_budget(campaign, captured, amount=110, suffix="first"),
                  observed_at=captured + timedelta(minutes=1))
    first = intake.record_campaign_budget_observation(campaign, **kwargs, repository=repo)
    conflicting = replace(campaign, budget=_post_budget(campaign, captured, amount=105, suffix="conflict"),
                          as_of=captured + timedelta(minutes=2))
    intake.prepare_campaign_budget_review(conflicting, access=access, repository=repo)
    before = path.read_bytes()
    retry = intake.record_campaign_budget_observation(campaign, **kwargs, repository=JsonlEventRepository(path))
    assert retry.receipt.idempotent and retry.event.replay_hash() == first.event.replay_hash()
    assert path.read_bytes() == before


def test_campaign_budget_observation_denies_unverified_stale_mismatched_or_declined(request, tmp_path):
    from backend.economics.kernel import Money
    from backend.events.repository import JsonlEventRepository
    campaign, access = _manual_campaign(request)
    from tests.test_campaign_budget_review import _seal_budget
    path = tmp_path / "review-invalid-observation.jsonl"
    repo = JsonlEventRepository(path)
    original = intake.prepare_campaign_budget_review(campaign, access=access, repository=repo)
    decision_at = campaign.as_of+timedelta(minutes=1)
    selected = intake.record_campaign_review_disposition(
        campaign, access=access, expected_review_id=original.event.event_id,
        disposition="selected_for_manual_review", decided_at=decision_at, repository=repo,
    )
    captured = decision_at+timedelta(minutes=1)
    observed = _post_budget(campaign, captured)
    kwargs = dict(access=access, expected_review_id=original.event.event_id,
                  expected_disposition_id=selected.event.event_id, observed_budget=observed,
                  observed_at=captured+timedelta(minutes=1))
    before = path.read_bytes()
    invalid = (
        campaign.budget,
        _post_budget(campaign, decision_at),
        _post_budget(campaign, captured, amount=120),
        _seal_budget(replace(observed, scope=replace(observed.scope, campaign_id="campaign:"+"c"*32))),
        _seal_budget(replace(observed, daily_budget=Money(110, "USD"))),
        _seal_budget(replace(observed, reference=replace(observed.reference, document_ref=campaign.budget.reference.document_ref))),
        _seal_budget(replace(observed, reference=replace(observed.reference, evidence_id=campaign.budget.reference.evidence_id))),
        replace(observed, reference=replace(observed.reference, snapshot_hash="0"*64)),
        _seal_budget(replace(observed, reference=replace(observed.reference, human_confirmed=False))),
        _seal_budget(replace(observed, coverage_reference=replace(observed.coverage_reference, evidence_state="observed"))),
        replace(observed, coverage_reference=None),
    )
    for budget in invalid:
        with pytest.raises(intake.ReviewUnavailable):
            intake.record_campaign_budget_observation(campaign, **{**kwargs, "observed_budget": budget}, repository=repo)
    with pytest.raises(intake.ReviewUnavailable, match="review_observation_outside_window"):
        intake.record_campaign_budget_observation(campaign, **{**kwargs, "observed_at": datetime.fromisoformat(selected.event.payload["expires_at"])}, repository=repo)
    with pytest.raises(intake.ReviewUnavailable, match="review_disposition_missing_or_conflicting"):
        intake.record_campaign_budget_observation(campaign, **{**kwargs, "expected_disposition_id": "missing"}, repository=repo)
    with pytest.raises(PermissionError):
        intake.record_campaign_budget_observation(campaign, **{**kwargs, "access": replace(access, workspace_id="foreign")}, repository=repo)
    with pytest.raises(PermissionError):
        intake.record_campaign_budget_observation(campaign, **{**kwargs, "access": replace(access, workspace_type="client_service")}, repository=repo)
    with pytest.raises(intake.ReviewUnavailable, match="review_selection_mismatch"):
        intake.record_campaign_budget_observation(campaign, **{**kwargs, "access": replace(access, subject="another")}, repository=repo)
    assert path.read_bytes() == before

    declined_repo = InMemoryEventRepository()
    intake.prepare_campaign_budget_review(campaign, access=access, repository=declined_repo)
    declined = intake.record_campaign_review_disposition(
        campaign, access=access, expected_review_id=original.event.event_id,
        disposition="declined", decided_at=decision_at, repository=declined_repo)
    with pytest.raises(intake.ReviewUnavailable, match="review_disposition_missing_or_conflicting"):
        intake.record_campaign_budget_observation(campaign, **{**kwargs, "expected_disposition_id": declined.event.event_id}, repository=declined_repo)
    assert len(declined_repo.replay()) == 2

    spoofed_repo = InMemoryEventRepository()
    intake.prepare_campaign_budget_review(campaign, access=access, repository=spoofed_repo)
    spoofed_repo.append(replace(selected.event, payload={**selected.event.payload, "execution_authorized": True}))
    with pytest.raises(intake.ReviewUnavailable, match="review_receipt_missing_or_conflicting"):
        intake.record_campaign_budget_observation(campaign, **kwargs, repository=spoofed_repo)
    assert len(spoofed_repo.replay()) == 2


def test_review_lifetime_is_capped_by_the_earliest_row_evidence_expiry(request):
    campaign, access = _manual_campaign(request)
    from services.ecommerce_operator.reviewed_events import source_review_hash

    expiry = campaign.as_of + timedelta(minutes=30)
    events = list(campaign.events)
    original = next(event for event in events if event.event_type == "PaymentCaptured")
    changed = replace(original, payload={**original.payload, "evidence_ref": {
        **original.payload["evidence_ref"], "valid_until": expiry.isoformat()}})
    events[events.index(original)] = changed
    review = campaign.source_reviews["payments"]
    review = replace(review, event_hashes=tuple(
        (event_id, changed.replay_hash() if event_id == original.event_id else digest)
        for event_id, digest in review.event_hashes))
    review = replace(review, review_reference=replace(
        review.review_reference, snapshot_hash=source_review_hash("payments", review)))
    shortened = replace(campaign, events=tuple(events),
                        source_reviews={**campaign.source_reviews, "payments": review})
    projection = intake.prepare_campaign_budget_review(shortened, access=access)
    assert projection.event.payload["expires_at"] == expiry.astimezone(timezone.utc).isoformat()


@pytest.mark.parametrize("first", ["older_evidence", "newer_evidence"])
def test_newer_economics_on_one_budget_snapshot_blocks_the_old_increase(request, tmp_path, first):
    from backend.events.repository import JsonlEventRepository

    increase, access = _manual_campaign(request)
    build = request.getfixturevalue("campaign_review_fixture")
    # Same budget snapshot; corrected supplier costs turn the increase into a cut.
    cut = build(cap=110, supplier_cost=75)
    assert cut.budget.reference.snapshot_hash == increase.budget.reference.snapshot_hash
    path = tmp_path / "reviews.jsonl"
    repo = JsonlEventRepository(path)
    ordered = [increase, cut] if first == "older_evidence" else [cut, increase]
    reviews = {id(item): intake.prepare_campaign_budget_review(item, access=access, repository=repo)
               for item in ordered}
    assert reviews[id(increase)].event.payload["action"] == "scale_up"
    assert reviews[id(cut)].event.payload["action"] == "scale_down"
    # Neither order says which is current, so neither proposal may be selected.
    for target in (repo, JsonlEventRepository(path)):
        for item in (increase, cut):
            with pytest.raises(intake.ReviewUnavailable, match="review_disposition_superseded"):
                intake.record_campaign_review_disposition(
                    item, access=access, expected_review_id=reviews[id(item)].event.event_id,
                    disposition="selected_for_manual_review",
                    decided_at=item.as_of + timedelta(minutes=1), repository=target,
                )
    # A newer budget capture, reviewed with the current evidence, recovers.
    captured = cut.as_of + timedelta(minutes=5)
    fresh = replace(cut, budget=_post_budget(cut, captured, amount=100), as_of=captured)
    review = intake.prepare_campaign_budget_review(fresh, access=access, repository=repo)
    chosen = intake.record_campaign_review_disposition(
        fresh, access=access, expected_review_id=review.event.event_id,
        disposition="selected_for_manual_review",
        decided_at=captured + timedelta(minutes=1), repository=repo,
    )
    assert chosen.receipt.appended and chosen.event.payload["execution_authorized"] is False


def test_manual_review_receipt_contract_never_accepts_unconfigured_repository():
    with pytest.raises(intake.ReviewUnavailable, match="review_repository_not_local"):
        intake.record_campaign_review_disposition(object(), access=ACCESS,
            expected_review_id="fixture", disposition="declined", decided_at=NOW, repository=None)
    with pytest.raises(intake.ReviewUnavailable, match="review_repository_not_local"):
        intake.record_campaign_budget_observation(object(), access=ACCESS,
            expected_review_id="fixture", expected_disposition_id="invalid",
            observed_budget=object(), observed_at=NOW, repository=None)


def test_older_sales_draft_is_refused_when_a_newer_conversation_needs_a_human():
    _require_dependency("services.sales_automation.pilot")
    from services.sales_automation.pilot import PilotInbox
    inbox = PilotInbox("ws-a", "fixture-inbox", "whatsapp", "car_sales", "faq-v1")

    def inbound(key, ts, thread, message):
        return Event(key, inbox.workspace_id, "sales_conversation",
                     inbox.conversation_id("fixture-contact", thread), "sales.inbound_message", 1, ts,
                     source="chatwoot", payload={
                         "inbox_id": inbox.inbox_id, "channel": inbox.channel, "contact_id": "fixture-contact",
                         "conversation_id": thread, "message": message, "direction": "incoming", "message_id": key})

    events = [inbound("older", 100, "old-thread", "What are your opening hours?"),
              inbound("newer", 500, "new-thread", "What is your price?")]
    kwargs = dict(access=ACCESS, inbox=inbox, approved_faq_context={"What are your opening hours?": "Fixture"},
                  as_of=datetime.fromtimestamp(20000, timezone.utc))
    old_thread = inbox.conversation_id("fixture-contact", "old-thread")
    repo = InMemoryEventRepository()
    with pytest.raises(intake.ReviewUnavailable, match="sales_review_not_actionable"):
        intake.prepare_sales_review(events, conversation_id=old_thread, repository=repo, **kwargs)
    assert not repo.replay()
    # The escalation itself must still be stageable.
    current = intake.prepare_sales_review(
        events, conversation_id=inbox.conversation_id("fixture-contact", "new-thread"), **kwargs)
    assert current.event.payload["action"] == "human_handoff"
    assert current.governor.action_type == "crm_mutation"


def test_review_retry_after_a_failed_first_write_never_reports_success(tmp_path, monkeypatch):
    from backend.events.repository import EventRepositoryStorageError, JsonlEventRepository

    repo = JsonlEventRepository(tmp_path / "review.jsonl")
    with monkeypatch.context() as patch:
        def fail_sync(fd):
            raise OSError("fixture sync failure")

        patch.setattr(os, "fsync", fail_sync)
        with pytest.raises(EventRepositoryStorageError, match="append failed"):
            _fixture_projection(repo)
    assert not repo.replay()
    with pytest.raises(EventRepositoryStorageError, match="operator recovery"):
        _fixture_projection(repo)


@pytest.mark.parametrize("damage", ["removed", "appended_by_another_writer"])
def test_review_retry_does_not_report_a_receipt_from_memory_only(tmp_path, damage):
    from backend.events.repository import EventRepositoryStorageError, JsonlEventRepository

    path = tmp_path / "review.jsonl"
    repo = JsonlEventRepository(path)
    assert _fixture_projection(repo).receipt.appended
    if damage == "removed":
        path.unlink()
    else:
        _fixture_projection(JsonlEventRepository(path), details={"proposed": "105.00"})
    with pytest.raises(EventRepositoryStorageError, match="changed outside"):
        _fixture_projection(repo)


@pytest.mark.parametrize("form", ["double_slash", "backslash_share", "backslash_device"])
def test_review_receipts_refuse_network_style_journal_paths(tmp_path, monkeypatch, form):
    from backend.events.repository import JsonlEventRepository

    if form == "double_slash" and os.name == "nt":
        pytest.skip("POSIX leading '//' path with drive letter is not a valid Windows path")
    monkeypatch.chdir(tmp_path)
    # All three stay inside tmp_path on POSIX, so a regression writes nothing else.
    path = {"double_slash": "/" + str(tmp_path) + "/review.jsonl",
            "backslash_share": r"\\server\share\review.jsonl",
            "backslash_device": r"\\?\UNC\server\share\review.jsonl"}[form]
    repo = JsonlEventRepository(path)
    with pytest.raises(intake.ReviewUnavailable, match="review_repository_not_local"):
        _fixture_projection(repo)
    assert not repo.replay() and not list(tmp_path.iterdir())


def test_review_receipts_refuse_a_journal_that_resolves_to_a_share(tmp_path, monkeypatch):
    from backend.events.repository import JsonlEventRepository

    repo = JsonlEventRepository(tmp_path / "review.jsonl")
    # A mapped Windows drive or a link into a share resolves to a UNC name.
    monkeypatch.setattr(os.path, "realpath", lambda *args, **kwargs: r"\\server\share\review.jsonl")
    with pytest.raises(intake.ReviewUnavailable, match="review_repository_not_local"):
        _fixture_projection(repo)
    assert not repo.replay()


@pytest.mark.parametrize("request_type, action_name, governed", [
    ("ad_budget_change", "scale_up", "scale_ad_budget"),
    ("ad_budget_change", "scale_down", "reduce_ad_budget"),
    ("crm_mutation", "human_handoff", "crm_mutation"),
    ("customer_message", "draft_review", "send_sales_outreach"),
    ("customer_message", "follow_up_review", "send_sales_outreach"),
])
def test_governor_is_asked_about_the_action_that_was_reviewed(request_type, action_name, governed):
    result = _fixture_projection(request_type=request_type, action_name=action_name)
    assert result.governor.action_type == governed
    assert result.governor.outcome == "hard_block"
    assert result.event.payload["execution_authorized"] is False


def test_unknown_review_action_is_not_guessed():
    with pytest.raises(intake.ReviewUnavailable, match="review_governor_action_invalid"):
        _fixture_projection(action_name="pause")
