"""Scoped campaign recommendations never infer live authority or product attribution."""
from dataclasses import replace
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

import pytest

from backend.contracts.events import Event
from backend.economics.kernel import EvidenceRef, Money
from backend.optimization import budget_scaling as bs
from backend.optimization.campaign_budget_review import (
    CampaignBudgetPolicy,
    CampaignBudgetReviewRequest,
    CampaignContributionScope,
    ReviewedCampaignBudget, budget_snapshot_hash, campaign_coverage_hash,
)


AS_OF = datetime(2026, 10, 15, 12, tzinfo=timezone.utc)
COHORT_CUTOFF = "2026-10-15T06:00:00+00:00"
LINKED_COHORT_ROLES = {"refunds", "chargebacks", "payment_fees", "supplier_costs", "other_variable_costs"}
SCOPE = CampaignContributionScope(
    workspace_id="workspace-fixture", product_name="fixture-offer", currency="MXN",
    period_start="2026-10-01", period_end="2026-10-12", timezone="America/Mexico_City",
    platform="meta", ad_account_ref="ad-account:" + "a" * 32, campaign_id="campaign:" + "b" * 32,
)


def _ref(evidence_id, *, captured_at="2026-10-15T06:00:00Z"):
    return EvidenceRef(
        evidence_id=evidence_id, source_type="reviewed_export", document_ref="fixture:" + evidence_id,
        evidence_state="verified", human_confirmed=True, snapshot_hash="a" * 64,
        captured_at=captured_at, valid_until="2026-10-16T00:00:00Z",
    )


def _policy(scope=SCOPE, **kwargs):
    return replace(CampaignBudgetPolicy(
        scope, Money(120, scope.currency), Money(50, scope.currency), 5,
        Decimal("0.10"), Decimal("0.20"),
    ), **kwargs)


def _request(scope=SCOPE):
    event = Event(
        "fixture-event", scope.workspace_id, "campaign", scope.campaign_id,
        "AdSpendObserved", 1, datetime(2026, 10, 11, tzinfo=timezone.utc).timestamp(),
        source="fixture", payload={"platform": scope.platform,
                                   "ad_account_ref": scope.ad_account_ref, "campaign_id": scope.campaign_id},
    )
    budget = ReviewedCampaignBudget(scope, Money(100, scope.currency), _ref("budget"))
    budget = replace(budget, reference=replace(budget.reference, snapshot_hash=budget_snapshot_hash(budget)))
    return CampaignBudgetReviewRequest(
        scope=scope, events=(event,), source_reviews={"fixture": SimpleNamespace()},
        budget=budget,
        policy=_policy(scope), as_of=AS_OF,
    )


def _seal_budget(budget, *, seal_coverage=True):
    if seal_coverage and budget.coverage_reference is not None:
        budget = replace(budget, coverage_reference=replace(
            budget.coverage_reference, snapshot_hash=campaign_coverage_hash(budget)))
    return replace(budget, reference=replace(budget.reference, snapshot_hash=budget_snapshot_hash(budget)))


def _decision(request):
    return bs.compute_scaling_decisions(reviewed_campaign=request)[0]


@pytest.fixture
def reviewed_source_policy():
    import os
    try:
        from services.ecommerce_operator.contribution_profit import _reviewable_source_type  # noqa: F401
    except ImportError:
        if os.getenv("MARKETOS_REQUIRE_CAMPAIGN_ECONOMICS_TEST") == "1":
            pytest.fail("required canonical source policy #529 is not present")
        pytest.skip("requires canonical source policy #529")


def test_missing_canonical_source_policy_fails_closed(monkeypatch):
    import builtins
    from backend.optimization.campaign_budget_review import _valid_reference

    original_import = builtins.__import__

    def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "services.ecommerce_operator.contribution_profit":
            raise ImportError("canonical source policy unavailable")
        return original_import(name, globals, locals, fromlist, level)

    monkeypatch.setattr(builtins, "__import__", fake_import)
    earliest = datetime(2026, 10, 15, tzinfo=timezone.utc)
    assert not _valid_reference(_ref("budget"), AS_OF, earliest=earliest)
    assert not _valid_reference(_ref("source"), AS_OF, earliest=earliest, reviewed=False)


def test_scoped_review_does_not_read_global_metrics_or_write_shared_log(monkeypatch, tmp_path):
    def unexpected(*a, **kw):
        raise AssertionError("scoped review must not read global campaign state")

    monkeypatch.setattr(bs, "_current_budgets", unexpected)
    monkeypatch.setattr("backend.metrics.campaign_metrics.campaign_performance", unexpected)
    monkeypatch.setattr(bs, "_DECISIONS_PATH", tmp_path / "shared.jsonl")
    monkeypatch.setenv("BUDGET_APPLY_LIVE", "true")
    decision = _decision(_request())
    assert decision["action"] == "maintain"
    assert decision["execution_authorized"] is False
    assert decision["measurement_scope"]["workspace_id"] == SCOPE.workspace_id
    assert decision["profit"] is None
    result = bs.apply_scaling_decisions([decision])
    assert result["scoped_advisory_not_recorded"] == 1
    assert result["actuated"] == 0
    assert not (tmp_path / "shared.jsonl").exists()


@pytest.mark.parametrize("changed", [
    {"workspace_id": "other-workspace"}, {"ad_account_ref": "ad-account:" + "c" * 32},
    {"campaign_id": "campaign:" + "d" * 32}, {"platform": "tiktok"},
    {"currency": "USD"}, {"period_start": "2026-10-02"},
])
def test_budget_scope_mismatch_is_held_without_exposing_measurement(changed):
    request = _request()
    bad_scope = replace(request.scope, **changed)
    decision = _decision(replace(request, budget=replace(request.budget, scope=bad_scope)))
    assert decision["blockers"] == ["current_budget_unverified_stale_or_scope_mismatch"]
    assert decision["current_budget"] is None
    assert decision["profit"] is None
    assert decision["execution_authorized"] is False


def test_wrong_money_currency_stale_budget_and_unsettled_period():
    request = _request()
    for snapshot in (
        replace(request.budget, daily_budget=Money(100, "USD")),
        replace(request.budget, reference=_ref("stale", captured_at="2026-10-13T06:00:00Z")),
        replace(request.budget, reference=replace(request.budget.reference,
                                                 valid_until="2026-10-15T11:59:00Z")),
    ):
        assert _decision(replace(request, budget=snapshot))["profit"] is None
        assert _decision(replace(request, budget=snapshot))["blockers"] == [
            "current_budget_unverified_stale_or_scope_mismatch"]
    unsettled = replace(request, as_of=datetime(2026, 10, 12, 12, tzinfo=timezone.utc))
    assert _decision(unsettled)["blockers"] == ["campaign_period_unsettled_or_stale"]


def test_policy_caps_and_no_implicit_shadow_mode(reviewed_source_policy):
    request = _request()
    assert _decision(replace(request, policy=_policy(max_change_fraction=Decimal("0.40"))))[
        "blockers"] == ["invalid_policy_or_as_of"]
    assert _decision(replace(request, policy=_policy(daily_budget_cap=Money(90, "MXN"))))[
        "blockers"] == ["current_budget_exceeds_operator_cap"]
    with pytest.raises(ValueError):
        bs.compute_scaling_decisions(shadow_simulation=True, reviewed_campaign=request)


def test_missing_reviewed_events_fails_closed(reviewed_source_policy):
    assert _decision(replace(_request(), events=()))["blockers"] == ["missing_reviewed_campaign_events"]


def test_missing_cross_pr_dependency_is_explicit(monkeypatch, reviewed_source_policy):
    # This guard is exercised both standalone and on the composed candidate:
    # simulate unavailable reviewed_event_economics even if A has landed.
    import builtins
    original_import = builtins.__import__
    def fake_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "backend.economics.kernel" and "realized_contribution" in fromlist:
            raise ImportError("dependency test")
        return original_import(name, globals, locals, fromlist, level)
    monkeypatch.setattr(builtins, "__import__", fake_import)
    decision = _decision(_request())
    assert decision["blockers"] == ["reviewed_event_economics_dependency_unavailable"]
    assert decision["profit"] is None
    assert decision["new_budget"] == decision["current_budget"] == 100


def test_budget_reference_cannot_transfer_to_changed_amount_or_account():
    request = _request()
    changed = replace(request.budget, daily_budget=Money(111, "MXN"))
    assert _decision(replace(request, budget=changed))["blockers"] == [
        "current_budget_unverified_stale_or_scope_mismatch"]
    new_scope = replace(SCOPE, ad_account_ref="ad-account:" + "c" * 32)
    changed = replace(request.budget, scope=new_scope)
    assert _decision(replace(request, scope=new_scope, budget=changed, policy=_policy(new_scope)))[
        "blockers"] == ["current_budget_unverified_stale_or_scope_mismatch"]


@pytest.fixture
def campaign_review_fixture():
    import os
    try:
        from backend.economics.kernel import realized_contribution  # noqa: F401
        from services.ecommerce_operator.reviewed_events import ReviewedEventSource, source_review_hash
    except ImportError:
        if os.getenv("MARKETOS_REQUIRE_CAMPAIGN_ECONOMICS_TEST") == "1":
            pytest.fail("required reviewed event/economics dependency #529 is not present")
        pytest.skip("requires composed reviewed-event/economics PR #529; mandatory on composed verification")

    def build(*, supplier_cost=20, min_orders=5, cap=120, payout=100,
              cohort_cutoff=COHORT_CUTOFF, late_refund=0):
        scope = SCOPE
        product_scope = scope.product_scope()
        events = []
        role_rows = {role: [] for role in (
            "payments", "refunds", "chargebacks", "payment_fees", "supplier_costs",
            "other_variable_costs", "spend", "claims",
        )}

        source_refs = {
            role: replace(_ref(f"source-{role}"), evidence_state="observed", human_confirmed=False)
            for role in role_rows
        }

        def add(role, event_type, event_key, amount, *, timestamp=None, **extra):
            source_ref = source_refs[role]
            row_ref = replace(source_ref, evidence_id=f"row-{event_key}")
            payload = {
                "platform": scope.platform, "ad_account_ref": scope.ad_account_ref,
                "campaign_id": scope.campaign_id, "product_name": scope.product_name,
                "currency": scope.currency, "tax_basis": scope.tax_basis,
                "amount": amount, "evidence_ref": row_ref.to_dict(), **extra,
            }
            event = Event(
                event_key, scope.workspace_id, "campaign", scope.campaign_id, event_type, 1,
                (timestamp or datetime(2026, 10, 10, 18, tzinfo=timezone.utc)).timestamp(),
                source=f"review-fixture-{role}", payload=payload,
            )
            events.append(event)
            role_rows[role].append(event)

        merchant = {"provider": "stripe", "merchant_account_ref": "merchant-fixture", "status": "succeeded"}
        for i in range(6):
            order, capture = f"order-fixture-{i}", f"capture-fixture-{i}"
            add("payments", "PaymentCaptured", f"payment-row-{i}", payout,
                order_id=order, transaction_id=capture, **merchant)
            add("payment_fees", "PaymentFeeObserved", f"fee-row-{i}", 5,
                order_id=order, transaction_id=f"fee-fixture-{i}", capture_transaction_id=capture,
                **merchant)
            add("supplier_costs", "SupplierCostObserved", f"supplier-row-{i}", supplier_cost,
                order_id=order, cost_id=f"supplier-fixture-{i}")
            add("other_variable_costs", "OtherVariableCostObserved", f"variable-row-{i}", 5,
                order_id=order, cost_id=f"variable-fixture-{i}")
        add("refunds", "RefundIssued", "refund-row", 20,
            order_id="order-fixture-0", transaction_id="refund-fixture-0",
            capture_transaction_id="capture-fixture-0", **merchant)
        if late_refund:
            add("refunds", "RefundIssued", "late-refund-row", late_refund,
                timestamp=datetime(2026, 10, 14, 12, tzinfo=timezone.utc),
                order_id="order-fixture-1", transaction_id="late-refund-fixture",
                capture_transaction_id="capture-fixture-1", **merchant)
        add("spend", "AdSpendObserved", "spend-row", 100, spend_id="spend-fixture")
        # This platform claim is inflated; it must not drive the contribution
        # or net-receipt ROAS proposal. Captures, not claims, determine receipts.
        add("claims", "AttributionClaimObserved", "claim-row", 9999,
            order_id="order-fixture-0", claim_id="claim-fixture")

        reviews = {}
        for role, rows in role_rows.items():
            reviewer = _ref(f"review-{role}")
            review = ReviewedEventSource(
                scope=product_scope, source=f"review-fixture-{role}",
                source_reference=source_refs[role], review_reference=reviewer,
                event_hashes=tuple((row.event_id, row.replay_hash()) for row in rows),
                expected_count=len(rows),
                expected_amount=Money(sum(row.payload["amount"] for row in rows),
                                      scope.currency, tax_inclusion_state="exclusive"),
                campaign_key=scope.campaign_key,
                **({"cohort_cutoff_at": cohort_cutoff}
                   if cohort_cutoff is not None and role in LINKED_COHORT_ROLES else {}),
            )
            reviews[role] = replace(review, review_reference=replace(
                reviewer, snapshot_hash=source_review_hash(role, review)))
        request = _request(scope)
        return replace(request, events=tuple(events), source_reviews=reviews,
                       budget=_seal_budget(replace(
                           request.budget, campaign_products=(scope.product_name,),
                           coverage_reference=_ref("whole-campaign-roster"))),
                       policy=_policy(scope, minimum_retained_orders=min_orders,
                                      daily_budget_cap=Money(cap, scope.currency)))

    return build


def test_composed_positive_reviewed_contribution_proposes_bounded_increase(campaign_review_fixture):
    request = campaign_review_fixture(cap=110)
    result = _decision(request)
    assert result["economics_evidence"] == "operator_reviewed_campaign_events", result
    assert result["profit"] == 300
    assert result["revenue"] == 580
    assert result["spend"] == 100
    assert result["roas"] == 5.8
    assert result["retained_paid_orders"] == 6
    assert result["action"] == "scale_up"
    assert result["campaign_product_coverage"] == (
        "operator_reviewed_single_product_through_period_and_budget_capture")
    assert result["economics_scope_basis"] == "reviewed_single_product_campaign"
    assert result["new_budget"] == 110
    assert result["cohort_coverage_complete_through_cutoff"] is True
    assert result["cohort_cutoff_at"] == COHORT_CUTOFF
    assert result["cohort_measurement_basis"] == "reviewed_capture_cohort_through_cutoff"
    assert result["cohort_cutoff_freshness"] == "reviewed_within_policy"
    assert result["max_cohort_age_hours"] == 24
    assert result["execution_authorized"] is False
    assert result["incremental_lift"] is None


def test_composed_high_roas_negative_profit_recommends_reduction(campaign_review_fixture):
    result = _decision(campaign_review_fixture(supplier_cost=75))
    assert result["roas"] == 5.8, result
    assert result["profit"] == -30
    assert result["action"] == "scale_down"
    assert result["new_budget"] == 80
    assert result["execution_authorized"] is False


def test_composed_positive_economics_below_sample_floor_holds(campaign_review_fixture):
    decision = _decision(campaign_review_fixture(min_orders=7))
    assert decision["profit"] == 300
    assert decision["action"] == "maintain"
    assert decision["blockers"] == ["insufficient_retained_order_or_spend_sample"]


@pytest.mark.parametrize("field,value", [
    ("platform", "tiktok"), ("ad_account_ref", "ad-account:" + "c" * 32),
    ("campaign_id", "campaign:" + "d" * 32), ("currency", "USD"), ("product_name", "different"),
])
def test_composed_cross_scope_rows_block_measurement(campaign_review_fixture, field, value):
    request = campaign_review_fixture()
    event = request.events[0]
    event = replace(event, payload={**event.payload, field: value})
    decision = _decision(replace(request, events=(event, *request.events[1:])))
    assert decision["profit"] is None
    assert decision["action"] == "maintain"


def test_composed_source_control_mismatch_stale_and_missing_roles(campaign_review_fixture):
    request = campaign_review_fixture()
    wrong_count = replace(request.source_reviews["payments"], expected_count=1)
    stale_ref = replace(request.source_reviews["payments"].review_reference,
                        valid_until="2026-10-15T11:59:00Z")
    stale = replace(request.source_reviews["payments"], review_reference=stale_ref)
    for reviews in (
        {**request.source_reviews, "payments": wrong_count},
        {**request.source_reviews, "payments": stale},
        {key: ref for key, ref in request.source_reviews.items() if key != "refunds"},
    ):
        decision = _decision(replace(request, source_reviews=reviews))
        assert decision["profit"] is None
        assert decision["action"] == "maintain"


def test_composed_reviewed_recommendation_cannot_actuate_or_persist(campaign_review_fixture,
                                                               monkeypatch, tmp_path):
    request = campaign_review_fixture()
    d = _decision(request)
    assert d["action"] == "scale_up"
    monkeypatch.setenv("BUDGET_APPLY_LIVE", "true")
    writes = []
    monkeypatch.setattr("backend.integrations.meta_ads_client.update_ad_set_budget",
                        lambda *a, **kw: writes.append(a) or True)
    monkeypatch.setattr(bs, "_DECISIONS_PATH", tmp_path / "global.jsonl")
    from backend.optimization.budget_actuator import apply_decision
    assert apply_decision({**d, "execution_authorized": True}, adgroup_id="fixture")["status"] == "blocked"
    result = bs.apply_scaling_decisions([d])
    assert result["actuated"] == 0
    assert result["scoped_advisory_not_recorded"] == 1
    assert not (tmp_path / "global.jsonl").exists()
    assert writes == []


def test_campaign_scope_rejects_raw_platform_identifiers():
    with pytest.raises(ValueError, match="opaque reviewed aliases"):
        replace(SCOPE, ad_account_ref="raw-platform-account")
    with pytest.raises(ValueError, match="opaque reviewed aliases"):
        replace(SCOPE, campaign_id="123456789")


def test_composed_cross_workspace_or_out_of_period_event_blocks(campaign_review_fixture):
    request = campaign_review_fixture()
    for event in (replace(request.events[0], workspace_id="different-workspace"),
                  replace(request.events[0], occurred_at=AS_OF.timestamp())):
        result = _decision(replace(request, events=(event, *request.events[1:])))
        assert result["profit"] is None
        assert result["action"] == "maintain"


def test_composed_exact_event_replay_does_not_inflate_outcome(campaign_review_fixture):
    request = campaign_review_fixture()
    first = _decision(request)
    repeated = _decision(replace(request, events=(*request.events, request.events[0])))
    assert repeated["profit"] == first["profit"] == 300
    assert repeated["retained_paid_orders"] == first["retained_paid_orders"] == 6


def test_composed_spend_margin_and_unchanged_cap_control_proposals(campaign_review_fixture):
    request = campaign_review_fixture()
    insufficient = replace(request, policy=replace(request.policy, minimum_observed_spend=Money(101, "MXN")))
    assert _decision(insufficient)["blockers"] == ["insufficient_retained_order_or_spend_sample"]
    margin_floor = replace(request, policy=replace(request.policy, minimum_contribution_margin=Decimal("0.90")))
    d = _decision(margin_floor)
    assert d["profit"] == 300
    assert d["action"] == "maintain"
    capped = _decision(campaign_review_fixture(cap=100))
    assert capped["action"] == "maintain"
    assert capped["new_budget"] == capped["current_budget"] == 100


@pytest.mark.parametrize("supplier_cost,profit", [(20, 300), (75, -30)])
def test_product_only_campaign_economics_cannot_move_entire_campaign_budget(
    campaign_review_fixture, supplier_cost, profit,
):
    request = campaign_review_fixture(supplier_cost=supplier_cost)
    # A complete reviewed product-period slice is not a proof that the
    # provider campaign's daily budget covers only this one product.
    budget = ReviewedCampaignBudget(request.scope, request.budget.daily_budget, _ref("product-slice-budget"))
    budget = replace(budget, reference=replace(budget.reference, snapshot_hash=budget_snapshot_hash(budget)))
    decision = _decision(replace(request, budget=budget))
    assert decision["profit"] == profit
    assert decision["action"] == "maintain"
    assert decision["new_budget"] == decision["current_budget"] == 100
    assert decision["execution_authorized"] is False
    assert decision["blockers"] == ["campaign_product_coverage_unverified"]
    assert decision["economics_scope_basis"] == "reviewed_product_period_campaign_linked_slice"


@pytest.mark.parametrize("mode", [
    "multiple_products", "wrong_product", "stale", "expired", "observed", "reused_budget_artifact",
    "reused_payment_artifact", "transferred_budget", "changed_roster_without_reseal",
])
def test_whole_campaign_coverage_requires_exact_independent_review(campaign_review_fixture, mode):
    request = campaign_review_fixture()
    budget = request.budget
    coverage = budget.coverage_reference
    if mode == "multiple_products":
        budget = replace(budget, campaign_products=(request.scope.product_name, "unmeasured-other-product"))
    elif mode == "wrong_product":
        budget = replace(budget, campaign_products=("unmeasured-other-product",))
    elif mode == "stale":
        budget = replace(budget, coverage_reference=replace(
            coverage, captured_at="2026-10-14T06:00:00Z"))
    elif mode == "expired":
        budget = replace(budget, coverage_reference=replace(
            coverage, valid_until="2026-10-15T11:59:00Z"))
    elif mode == "observed":
        budget = replace(budget, coverage_reference=replace(
            coverage, human_confirmed=False, evidence_state="observed"))
    elif mode == "reused_budget_artifact":
        budget = replace(budget, coverage_reference=replace(
            coverage, document_ref=budget.reference.document_ref))
    elif mode == "reused_payment_artifact":
        budget = replace(budget, coverage_reference=replace(
            coverage, evidence_id=request.source_reviews["payments"].review_reference.evidence_id))
    elif mode == "transferred_budget":
        budget = replace(budget, daily_budget=Money(105, request.scope.currency))
    elif mode == "changed_roster_without_reseal":
        budget = replace(budget, campaign_products=(request.scope.product_name, "hidden-product"))
    # Even an exactly rebound outer budget receipt cannot make stale,
    # incomplete, reused, or transferred coverage a valid independent review.
    budget = _seal_budget(budget, seal_coverage=mode not in {
        "transferred_budget", "changed_roster_without_reseal"})
    decision = _decision(replace(request, budget=budget))
    assert decision["profit"] == 300
    assert decision["action"] == "maintain"
    assert decision["blockers"] == ["campaign_product_coverage_unverified"]
    assert decision["economics_scope_basis"] == "reviewed_product_period_campaign_linked_slice"
    assert decision["new_budget"] == decision["current_budget"]
    assert decision["campaign_product_coverage"] == "unverified"
    assert decision["execution_authorized"] is False


@pytest.mark.parametrize("source_type", [
    "fixture_export", "synthetic_review", "FixtureExport", "SYNTHETIC-REVIEW",
    "fixtureexport", "syntheticdata", "partnerfixtureexport", "syntheticreview",
    "simulateddata", "simulationexport", "mockexport", "fakeexport", "demoexport",
    "testdata", "assumeddata", "modeleddata", "modelleddata", "estimateddata", "unknowndata",
    "simulated_export", "demo_export", "test_review", "assumed_export",
])
@pytest.mark.parametrize("reference_kind", ["budget", "coverage"])
def test_sealed_budget_and_coverage_reject_nonreviewable_sources(
    campaign_review_fixture, source_type, reference_kind,
):
    request = campaign_review_fixture()
    budget = request.budget
    if reference_kind == "budget":
        budget = replace(budget, reference=replace(budget.reference, source_type=source_type))
    else:
        budget = replace(budget, coverage_reference=replace(
            budget.coverage_reference, source_type=source_type))
    # Rebind both hashes so the source classification, not a broken seal,
    # is the only reason the otherwise valid evidence is rejected.
    decision = _decision(replace(request, budget=_seal_budget(budget)))
    assert decision["action"] == "maintain"
    assert decision["new_budget"] == decision["current_budget"]
    assert decision["execution_authorized"] is False
    assert decision["blockers"] == [
        "current_budget_unverified_stale_or_scope_mismatch" if reference_kind == "budget"
        else "campaign_product_coverage_unverified"
    ]


@pytest.mark.parametrize("role", ["payments", "spend", "claims", "refunds"])
def test_source_review_cannot_predate_source_capture(campaign_review_fixture, role):
    from services.ecommerce_operator.reviewed_events import source_review_hash

    request = campaign_review_fixture()
    reviews = dict(request.source_reviews)
    review = reviews[role]
    # Both instants are otherwise fresh and after period close; reseal the
    # manifest so that only chronological ordering is under test.
    review = replace(review, source_reference=replace(
        review.source_reference, captured_at="2026-10-15T07:00:00Z"))
    reviews[role] = replace(review, review_reference=replace(
        review.review_reference, snapshot_hash=source_review_hash(role, review)))
    result = _decision(replace(request, source_reviews=reviews))
    assert result["blockers"] == ["stale_or_unverified_campaign_source"]
    assert result["action"] == "maintain"
    assert result["execution_authorized"] is False


def test_source_review_accepts_equal_instants_with_different_offsets(campaign_review_fixture):
    from services.ecommerce_operator.reviewed_events import source_review_hash

    request = campaign_review_fixture()
    reviews = dict(request.source_reviews)
    review = reviews["payments"]
    review = replace(review, source_reference=replace(
        review.source_reference, captured_at="2026-10-15T08:00:00+02:00"))
    reviews["payments"] = replace(review, review_reference=replace(
        review.review_reference, snapshot_hash=source_review_hash("payments", review)))
    assert _decision(replace(request, source_reviews=reviews))["action"] == "scale_up"


@pytest.mark.parametrize("reference", ["source_reference", "review_reference"])
@pytest.mark.parametrize("source_type", ["fixtureexport", "syntheticdata"])
def test_event_manifests_reject_compound_non_evidence_labels(
    campaign_review_fixture, reference, source_type,
):
    from services.ecommerce_operator.reviewed_events import source_review_hash

    request = campaign_review_fixture()
    reviews = dict(request.source_reviews)
    review = reviews["payments"]
    review = replace(review, **{reference: replace(getattr(review, reference), source_type=source_type)})
    reviews["payments"] = replace(review, review_reference=replace(
        review.review_reference, snapshot_hash=source_review_hash("payments", review)))
    result = _decision(replace(request, source_reviews=reviews))
    assert result["blockers"] == ["stale_or_unverified_campaign_source"]
    assert result["execution_authorized"] is False


@pytest.mark.parametrize("source_type", ["fixtureexport", "syntheticdata"])
def test_row_evidence_rejects_compound_non_evidence_labels(campaign_review_fixture, source_type):
    from services.ecommerce_operator.reviewed_events import source_review_hash

    request = campaign_review_fixture()
    events = list(request.events)
    original = next(event for event in events if event.event_type == "PaymentCaptured")
    row_ref = dict(original.payload["evidence_ref"], source_type=source_type)
    changed = replace(original, payload=dict(original.payload, evidence_ref=row_ref))
    events[events.index(original)] = changed
    reviews = dict(request.source_reviews)
    review = reviews["payments"]
    review = replace(review, event_hashes=tuple(
        (event_id, changed.replay_hash() if event_id == original.event_id else digest)
        for event_id, digest in review.event_hashes))
    reviews["payments"] = replace(review, review_reference=replace(
        review.review_reference, snapshot_hash=source_review_hash("payments", review)))
    result = _decision(replace(request, events=tuple(events), source_reviews=reviews))
    assert result["action"] == "maintain"
    assert result["profit"] is None
    assert result["execution_authorized"] is False


def test_elapsed_maturation_without_reviewed_post_period_costs_cannot_move_budget(campaign_review_fixture):
    # Legacy independently reviewed manifests explicitly cover fixed-period
    # flow only, even if their source/review capture was days after close.
    request = campaign_review_fixture(cohort_cutoff=None)
    result = _decision(request)
    assert result["profit"] == 300
    assert result["action"] == "maintain"
    assert result["new_budget"] == result["current_budget"] == 100
    assert result["blockers"] == ["campaign_cohort_completeness_unverified"]
    assert result["cohort_coverage_complete_through_cutoff"] is False
    assert result["cohort_cutoff_at"] is None
    assert result["cohort_measurement_basis"] == "reviewed_historical_period_flow"
    assert result["execution_authorized"] is False



@pytest.mark.parametrize("cutoff,max_age", [
    ("2026-10-13T06:00:00+00:00", 72),  # complete but too soon after period close
    ("2026-10-14T06:00:00+00:00", 24),  # mature but stale
    ("2026-10-14T12:00:00+00:00", 24),  # exact freshness boundary has no receipt lifetime
])
def test_reviewed_cohort_must_satisfy_maturity_and_freshness(campaign_review_fixture, cutoff, max_age):
    request = campaign_review_fixture(cohort_cutoff=cutoff)
    request = replace(request, policy=replace(request.policy, max_cohort_age_hours=max_age))
    result = _decision(request)
    assert result["profit"] == 300
    assert result["cohort_coverage_complete_through_cutoff"] is True
    assert result["cohort_cutoff_at"] == cutoff
    assert result["cohort_cutoff_freshness"] == "policy_rejected"
    assert result["blockers"] == ["campaign_cohort_cutoff_outside_policy"]
    assert result["action"] == "maintain"
    assert result["new_budget"] == result["current_budget"] == 100
    assert result["execution_authorized"] is False


def test_reviewed_post_period_refund_reverses_budget_recommendation(campaign_review_fixture):
    first = _decision(campaign_review_fixture(supplier_cost=60))
    assert first["profit"] == 60 and first["action"] == "scale_up"
    result = _decision(campaign_review_fixture(supplier_cost=60, late_refund=90))
    assert result["profit"] == -30, result
    assert result["action"] == "scale_down" and result["new_budget"] == 80
    assert result["cohort_cutoff_at"] == COHORT_CUTOFF
    assert result["cohort_coverage_complete_through_cutoff"] is True
    assert result["execution_authorized"] is False


@pytest.mark.parametrize("mode", ["missing", "different", "future"])
def test_incomplete_or_future_cohort_review_fails_closed(campaign_review_fixture, mode):
    from services.ecommerce_operator.reviewed_events import source_review_hash

    request = campaign_review_fixture()
    reviews = dict(request.source_reviews)
    if mode == "future":
        for role in LINKED_COHORT_ROLES:
            review = replace(reviews[role], cohort_cutoff_at="2026-10-15T18:00:00+00:00")
            reviews[role] = replace(review, review_reference=replace(
                review.review_reference, snapshot_hash=source_review_hash(role, review)))
    else:
        role = "refunds"
        review = replace(reviews[role], cohort_cutoff_at=None if mode == "missing"
                         else "2026-10-15T05:00:00+00:00")
        reviews[role] = replace(review, review_reference=replace(
            review.review_reference, snapshot_hash=source_review_hash(role, review)))
    result = _decision(replace(request, source_reviews=reviews))
    assert result["profit"] is None
    assert result["action"] == "maintain"
    assert result["cohort_coverage_complete_through_cutoff"] is False
    assert result["execution_authorized"] is False


def test_campaign_cohort_freshness_policy_type_and_range_fail_closed():
    request = _request()
    for age in (True, 0, 169):
        decision = _decision(replace(request, policy=replace(request.policy, max_cohort_age_hours=age)))
        assert decision["blockers"] == ["invalid_policy_or_as_of"]


@pytest.mark.parametrize("field, value", [
    ("captured_at", ""), ("valid_until", ""),
    ("captured_at", "2026-10-15T06:00:00"),     # no offset: unreadable as an instant
    ("valid_until", "2026-10-15T11:00:00Z"),    # fresh at review, expired at decision time
])
def test_rows_without_current_capture_and_expiry_cannot_move_budget(
    campaign_review_fixture, field, value,
):
    from services.ecommerce_operator.reviewed_events import source_review_hash

    request = campaign_review_fixture()
    assert _decision(request)["action"] == "scale_up"
    events = list(request.events)
    original = next(event for event in events if event.event_type == "PaymentCaptured")
    changed = replace(original, payload=dict(
        original.payload, evidence_ref=dict(original.payload["evidence_ref"], **{field: value})))
    events[events.index(original)] = changed
    reviews = dict(request.source_reviews)
    review = reviews["payments"]
    review = replace(review, event_hashes=tuple(
        (event_id, changed.replay_hash() if event_id == original.event_id else digest)
        for event_id, digest in review.event_hashes))
    reviews["payments"] = replace(review, review_reference=replace(
        review.review_reference, snapshot_hash=source_review_hash("payments", review)))

    result = _decision(replace(request, events=tuple(events), source_reviews=reviews))
    assert result["action"] == "maintain"
    assert result["new_budget"] == result["current_budget"]
    assert result["blockers"] == ["reviewed_campaign_event_reconciliation_failed"]
