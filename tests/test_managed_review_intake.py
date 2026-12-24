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
