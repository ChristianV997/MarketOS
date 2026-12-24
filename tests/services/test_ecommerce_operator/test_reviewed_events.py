"""Synthetic-only controls emulating separately reviewed manual source documents.

No live service data or document verification occurs in these tests.
"""
from dataclasses import replace
from datetime import datetime, timezone

import pytest

from backend.contracts.events import Event
from backend.economics.kernel import EvidenceRef, Money
from services.ecommerce_operator.experiment import create_commerce_experiment
from services.ecommerce_operator.reviewed_events import (
    ReviewedEventSource, build_reviewed_event_statement, reconcile_reviewed_events, source_review_hash,
)
from services.ecommerce_operator.schemas import ContributionScope
from services.ecommerce_operator.scale_decision import make_kill_scale_decision

BASE_TIME = datetime(2026, 1, 10, tzinfo=timezone.utc).timestamp()
TYPES = {"payments":"PaymentCaptured", "refunds":"RefundIssued", "chargebacks":"ChargebackOpened",
         "payment_fees":"PaymentFeeObserved", "supplier_costs":"SupplierCostObserved",
         "other_variable_costs":"OtherVariableCostObserved", "spend":"AdSpendObserved",
         "claims":"AttributionClaimObserved", "leads":"LeadQualified"}
CONTROLS = {"payments":(3,200), "refunds":(2,40), "chargebacks":(1,5), "payment_fees":(3,5),
            "supplier_costs":(3,35), "other_variable_costs":(3,0), "spend":(2,35), "claims":(3,230),
            "leads":(1,None)}


def make_event(scope, role, eid, *, amount=None, offset=0, correlation_id=None, **payload):
    source = "backend.ecommerce.merchant_readonly" if role in {"payments","refunds","chargebacks","payment_fees"} else "reviewed-source-"+role
    ref = EvidenceRef(evidence_id=eid+"-row", source_type="manual_export", document_ref="doc-"+role,
                      evidence_state="observed", snapshot_hash="a"*64)
    base = {"product_name":scope.product_name, "evidence_class":"manual", "evidence_ref":ref.to_dict()}
    if amount is not None:
        base.update(amount=str(amount), currency=scope.currency, tax_basis="exclusive")
    return Event(event_id=eid, workspace_id=scope.workspace_id, aggregate_type="commerce",
                 aggregate_id=payload.get("order_id", eid), event_type=TYPES[role], schema_version=1,
                 occurred_at=BASE_TIME+offset, source=source, correlation_id=correlation_id,
                 payload={**base, **payload}, metadata={"read_only":True})


def create_manifest(scope, role, events, count, total, *, campaign_key=None):
    source = events[0].source if events else (
        "backend.ecommerce.merchant_readonly" if role in {"payments","refunds","chargebacks","payment_fees"} else "reviewed-source-"+role
    )
    source_ref = EvidenceRef(evidence_id="source-"+role, source_type="manual_export", document_ref=events[0].payload["evidence_ref"]["document_ref"] if events else "doc-"+role,
                             evidence_state="observed", snapshot_hash="b"*64)
    reviewer = EvidenceRef(evidence_id="review-"+role, source_type="independent_control",
                           document_ref="control-"+role, captured_at="2026-02-01T01:00:00Z",
                           human_confirmed=True, evidence_state="verified")
    manifest = ReviewedEventSource(scope, source, source_ref, reviewer,
                                   tuple(sorted((e.event_id,e.replay_hash()) for e in events)), count,
                                   Money(total,scope.currency,tax_inclusion_state="exclusive") if total is not None else None,
                                   campaign_key)
    return replace(manifest, review_reference=replace(reviewer,snapshot_hash=source_review_hash(role,manifest)))


def fixture_rows(scope):
    groups = {role:[] for role in TYPES}
    def add(role, eid, **kwargs):
        groups[role].append(make_event(scope,role,eid, **kwargs))
    merchant = {"provider":"stripe","merchant_account_ref":"merchant-a","status":"succeeded"}
    for order, value, fee, cost in (("o1",100,2,20),("o2",70,2,10),("o3",30,1,5)):
        add("payments","p-"+order,order_id=order,transaction_id="capture-"+order,amount=value,
            correlation_id="conversation-1" if order=="o1" else None, **merchant)
        add("payment_fees","f-"+order,order_id=order,transaction_id="fee-"+order,capture_transaction_id="capture-"+order,amount=fee,offset=1,**merchant)
        add("supplier_costs","c-"+order,order_id=order,cost_id="supplier-"+order,amount=cost)
        add("other_variable_costs","v-"+order,order_id=order,cost_id="other-"+order,amount=0)
    for order,val in (("o1",10),("o3",30)):
        add("refunds","r-"+order,order_id=order,transaction_id="refund-"+order,capture_transaction_id="capture-"+order,amount=val,offset=2,**merchant)
    add("chargebacks","b-o2",order_id="o2",transaction_id="chargeback-o2",capture_transaction_id="capture-o2",amount=5,offset=3,**merchant)
    for campaign,amount in (("a",20),("b",15)):
        add("spend","s-"+campaign,platform="meta",ad_account_ref="ad-acct",campaign_id=campaign,spend_id="spend-"+campaign,amount=amount)
    for order,campaign,amount in (("o1","a",100),("o1","b",100),("o2","a",30)):
        add("claims","q-"+order+campaign,order_id=order,platform="meta",ad_account_ref="ad-acct",
            campaign_id=campaign,claim_id="claim-"+order+campaign,amount=amount,offset=4)
    add("leads","lead-1",lead_id="lead-a",conversation_id="conversation-1",offset=-5)
    return groups


def reviews_for(scope, groups, controls=CONTROLS):
    return {role:create_manifest(scope,role,events,*controls[role]) for role,events in groups.items()}


def flatten(groups):
    return [event for rows in groups.values() for event in rows]


@pytest.fixture
def case(monkeypatch,tmp_path):
    import backend.core.persistence as pers
    monkeypatch.setattr(pers,"STATE_DIR",str(tmp_path))
    envelope=create_commerce_experiment("Widget")
    scope=ContributionScope(envelope.workspace_id,"Widget","USD","2026-01-01","2026-02-01","UTC")
    return envelope,scope,fixture_rows(scope)


def test_fixture_reviewed_captures_refunds_controls_and_noncausal_claim_caps(case):
    env,scope,groups=case
    reviews=reviews_for(scope,groups)
    result=reconcile_reviewed_events(env,scope=scope,events=flatten(groups),source_reviews=reviews)
    assert result.measurement_verified, result.evidence_blockers
    assert result.gross_captured_revenue==200
    assert result.net_receipts==155
    assert result.contribution_profit==80
    assert result.actual_orders==2
    assert result.actual_revenue_reconciled==130
    assert result.unattributed_gross_revenue==70
    d=result.reconciliation["reviewed_event_aggregation"]
    assert d["gross_platform_claims_before_order_cap"]=="230"
    assert d["orders_with_multiple_campaign_claims"]==1
    assert d["retained_paid_orders_with_reviewed_lead_correlation"]==1
    assert "not_independent_campaign_receipts_or_causal" in d["attribution_basis"]
    assert make_kill_scale_decision(env,result,roas=999).decision=="continue_test"


def test_exact_retry_and_reordered_rows_are_idempotent(case):
    _,scope,groups=case
    reviews=reviews_for(scope,groups)
    events=flatten(groups)
    first=build_reviewed_event_statement(scope,events,reviews)
    repeated=build_reviewed_event_statement(scope,list(reversed(events))+[events[0]],reviews)
    assert first.statement is not None and first==repeated


def test_missing_fee_coverage_holds_but_spend_remains_observed(case):
    env,scope,groups=case
    reviews=reviews_for(scope,groups)
    reviews.pop("payment_fees")
    groups.pop("payment_fees")
    result=reconcile_reviewed_events(env,scope=scope,events=flatten(groups),source_reviews=reviews)
    assert result.contribution_profit is None and not result.measurement_verified
    assert result.actual_spend==35
    assert env.actual_spend==0
    assert make_kill_scale_decision(env,result,roas=99).decision=="blocked"


def test_manifest_changed_event_hash_blocks(case):
    _,scope,groups=case
    reviews=reviews_for(scope,groups)
    event=groups["payments"][0]
    groups["payments"][0]=replace(event,payload={**event.payload,"amount":"99"})
    assert "payments:reviewed_row_hash_set_mismatch" in build_reviewed_event_statement(scope,flatten(groups),reviews).blockers


@pytest.mark.parametrize("role,value", [("refunds","0"),("supplier_costs","999"),("spend","0")])
def test_source_count_and_independent_total_mismatch(case,role,value):
    _,scope,groups=case
    controls={**CONTROLS,role:(CONTROLS[role][0],value)}
    result=build_reviewed_event_statement(scope,flatten(groups),reviews_for(scope,groups,controls))
    assert result.statement is None
    assert f"{role}:control_amount_mismatch" in result.blockers


def test_distinct_event_ids_duplicate_transaction_identity_rejected(case):
    _,scope,groups=case
    event=groups["payments"][0]
    groups["payments"].append(replace(event,event_id="retry",payload={**event.payload,"evidence_ref":{
        **event.payload["evidence_ref"],"evidence_id":"retry-row"}}))
    controls={**CONTROLS,"payments":(4,300)}
    assert "payments:duplicate_transaction_identity" in build_reviewed_event_statement(scope,flatten(groups),reviews_for(scope,groups,controls)).blockers


@pytest.mark.parametrize("role,change,code", [
    ("refunds",{"capture_transaction_id":"missing"},"orphan_or_mismatched_capture_link"),
    ("refunds",{"order_id":"o2"},"orphan_or_mismatched_capture_link"),
    ("claims",{"campaign_id":"unreviewed"},"duplicate_or_orphan_platform_claim"),
    ("payments",{"currency":"MXN"},"payments:event_scope_mismatch"),
    ("payments",{"tax_basis":"unknown"},"payments:event_scope_mismatch"),
    ("payments",{"product_name":"Other"},"payments:event_scope_mismatch"),
    ("payments",{"evidence_class":"fixture"},"payments:unreviewable_row_evidence"),
])
def test_semantic_blockers_even_when_manifest_matches(case,role,change,code):
    _,scope,groups=case
    event=groups[role][0]
    groups[role][0]=replace(event,payload={**event.payload,**change})
    assert code in build_reviewed_event_statement(scope,flatten(groups),reviews_for(scope,groups)).blockers


def test_unallocated_cost_or_fees_fail_even_with_correct_control(case):
    _,scope,groups=case
    groups["payment_fees"].pop()
    controls={**CONTROLS,"payment_fees":(2,4)}
    assert "per_capture_fee_coverage_missing" in build_reviewed_event_statement(scope,flatten(groups),reviews_for(scope,groups,controls)).blockers
    groups["payment_fees"]=fixture_rows(scope)["payment_fees"]
    groups["other_variable_costs"].pop()
    controls={**CONTROLS,"other_variable_costs":(2,0)}
    assert "per_order_cost_coverage_missing" in build_reviewed_event_statement(scope,flatten(groups),reviews_for(scope,groups,controls)).blockers


def test_explicit_zero_refund_and_chargeback_coverage_is_valid(case):
    _,scope,groups=case
    groups["refunds"]=[]
    groups["chargebacks"]=[]
    controls={**CONTROLS,"refunds":(0,0),"chargebacks":(0,0)}
    result=build_reviewed_event_statement(scope,flatten(groups),reviews_for(scope,groups,controls))
    assert result.statement is not None
    assert result.statement["refunds"]==0 and result.statement["chargebacks"]==0
    assert result.statement["actual_orders"]==3


def test_campaign_bound_builder_refuses_product_manifest(case):
    _,scope,groups=case
    result=build_reviewed_event_statement(scope,flatten(groups),reviews_for(scope,groups),campaign_key=("meta","ad-acct","a"))
    assert result.statement is None
    assert "payments:review_scope_mismatch" in result.blockers


def test_review_flag_alone_cannot_certify_fixture_source(case):
    _,scope,groups=case
    reviews=reviews_for(scope,groups)
    payment=reviews["payments"]
    unreviewed=replace(payment,source_reference=replace(payment.source_reference,evidence_state="fixture"))
    reviews["payments"]=replace(unreviewed,review_reference=replace(unreviewed.review_reference,snapshot_hash=source_review_hash("payments",unreviewed)))
    assert "payments:independent_review_missing" in build_reviewed_event_statement(scope,flatten(groups),reviews).blockers


def test_out_of_period_or_cross_workspace_row_blocks_hashed_review(case):
    _,scope,groups=case
    event=groups["payments"][0]
    groups["payments"][0]=replace(event,occurred_at=datetime(2026,2,1,tzinfo=timezone.utc).timestamp())
    assert "payments:event_scope_mismatch" in build_reviewed_event_statement(scope,flatten(groups),reviews_for(scope,groups)).blockers
    groups["payments"][0]=replace(event,workspace_id="foreign")
    assert "payments:event_scope_mismatch" in build_reviewed_event_statement(scope,flatten(groups),reviews_for(scope,groups)).blockers


def test_campaign_bound_review_requires_all_rows_scope_and_independent_receipts(case):
    _,scope,groups=case
    key=("meta","ad-acct","a")
    # Create a distinct campaign-scoped reviewed fixture, not a projection of
    # product claims. Merchant receipts and every independently reviewed row
    # explicitly carry the same independently reviewed campaign linkage.
    groups["spend"]=[groups["spend"][0]]
    groups["claims"]=[groups["claims"][0],groups["claims"][2]]
    for role, rows in groups.items():
        groups[role]=[replace(e,payload={**e.payload, "platform":key[0],"ad_account_ref":key[1],"campaign_id":key[2]})
                      for e in rows]
    controls={**CONTROLS,"spend":(1,20),"claims":(2,130)}
    reviews={role:create_manifest(scope,role,rows,*controls[role],campaign_key=key)
             for role,rows in groups.items()}
    result=build_reviewed_event_statement(scope,flatten(groups),reviews,campaign_key=key)
    assert result.statement is not None and result.statement["actual_orders"]==2
    assert result.diagnostics["scope_basis"]=="explicit_campaign_linked_reviewed_evidence"
    assert result.statement["campaign_scope"]==list(key)
    from services.ecommerce_operator.contribution_profit import reconcile_reviewed_statement
    env=case[0]
    assert not reconcile_reviewed_statement(env,result.statement).measurement_verified
    groups["payments"][0]=replace(groups["payments"][0],payload={**groups["payments"][0].payload,"campaign_id":"other"})
    reviews["payments"]=create_manifest(scope,"payments",groups["payments"],3,200,campaign_key=key)
    assert "payments:event_campaign_scope_mismatch" in build_reviewed_event_statement(scope,flatten(groups),reviews,campaign_key=key).blockers


def test_malformed_review_hash_and_duplicate_spend_cannot_certify(case):
    _,scope,groups=case
    reviews=reviews_for(scope,groups)
    spend=reviews["spend"]
    reviews["spend"]=replace(spend,review_reference=replace(spend.review_reference,snapshot_hash="c"*64))
    assert "spend:review_manifest_hash_mismatch" in build_reviewed_event_statement(scope,flatten(groups),reviews).blockers
    event=groups["spend"][0]
    groups["spend"].append(replace(event,event_id="retry-spend",payload={**event.payload,"evidence_ref":{
        **event.payload["evidence_ref"],"evidence_id":"retry-spend-row"}}))
    controls={**CONTROLS,"spend":(3,55)}
    failed=build_reviewed_event_statement(scope,flatten(groups),reviews_for(scope,groups,controls))
    assert "spend:duplicate_business_identity" in failed.blockers
    assert "reviewed_spend_observation" not in failed.diagnostics
