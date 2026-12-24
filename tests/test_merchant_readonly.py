import json
from decimal import Decimal

import pytest

from backend.contracts.events import Event
from backend.ecommerce.merchant_readonly import (
    SOURCE,
    MerchantImportError,
    import_merchant_transactions_csv,
    normalize_merchant_transactions,
    parse_merchant_transactions_csv,
)
from backend.economics.kernel import EvidenceRef, Money
from backend.events.repository import InMemoryEventRepository


SCOPE = {
    "workspace_id": "workspace-1",
    "provider": "stripe",
    "merchant_account_ref": "opaque-acct-1",
    "source_document_ref": "approved-export-1",
    "mode": "manual",
}
CONVERSATION_ID = "ef715cde-2e90-4f2f-b230-301e89165ed9"


def _row(**overrides):
    return {
        "merchant_order_ref": "store-a:order-100",
        "transaction_ref": "capt-1",
        "kind": "capture",
        "status": "succeeded",
        "occurred_at": "2026-12-01T14:15:16-06:00",
        "currency": "MXN",
        "tax_basis": "exclusive",
        "amount": "1000.10",
        "product_name": "Digital Guide",
        "correlation_id": CONVERSATION_ID,
        **overrides,
    }


def _linked(kind="refund", **overrides):
    return _row(
        transaction_ref=f"{kind}-1",
        capture_transaction_ref="capt-1",
        kind=kind,
        amount="100.10",
        occurred_at="2026-12-02T14:15:16-06:00",
    ) | overrides


def test_canonical_capture_refund_fee_chargeback_and_replay_are_explicit():
    rows = [_row(), _linked(), _linked("fee", amount="0"), _linked("chargeback", amount="50")]
    batch = normalize_merchant_transactions(rows, **SCOPE)
    by_type = {event.event_type: event for event in batch.events}
    capture = by_type["PaymentCaptured"]
    refund = by_type["RefundIssued"]
    fee = by_type["PaymentFeeObserved"]
    chargeback = by_type["ChargebackOpened"]
    assert capture.source == SOURCE
    assert capture.aggregate_type == "merchant_order"
    assert capture.workspace_id == SCOPE["workspace_id"]
    assert capture.aggregate_id == capture.payload["order_id"]
    assert capture.occurred_at == 1796156116.0
    assert capture.correlation_id == CONVERSATION_ID
    assert capture.payload["tax_basis"] == "exclusive"
    assert Money(capture.payload["amount"], capture.payload["currency"]).amount == Decimal("1000.10")
    assert refund.payload["capture_transaction_id"] == capture.payload["transaction_id"]
    assert fee.payload["capture_transaction_id"] == capture.payload["transaction_id"]
    assert fee.payload["amount"] == "0"
    assert chargeback.payload["capture_transaction_id"] == capture.payload["transaction_id"]
    assert {event.payload["order_id"] for event in batch.events} == {capture.payload["order_id"]}
    evidence = EvidenceRef.from_dict(capture.payload["evidence_ref"])
    assert evidence.evidence_id == capture.event_id
    assert evidence.evidence_state == "observed"
    assert evidence.document_ref == batch.source_document_ref
    assert evidence.human_confirmed is False
    assert len(evidence.snapshot_hash) == 64
    assert batch.to_dict()["coverage"]["source_completeness_verified"] is False
    assert batch.to_dict()["coverage"]["unresolved_capture_links"] == []

    repository = InMemoryEventRepository()
    assert all(result.appended for result in repository.append_many(batch.events))
    again = normalize_merchant_transactions(list(reversed(rows)), **SCOPE)
    assert [event.replay_hash() for event in batch.events] == [event.replay_hash() for event in again.events]
    assert all(result.idempotent for result in repository.append_many(again.events))
    assert len(repository.replay()) == 4
    assert Event.from_dict(capture.to_dict()).replay_hash() == capture.replay_hash()


def test_source_lineage_no_raw_ids_ignored_customer_data_and_fixture_not_verified():
    row = _row(
        merchant_order_ref="store-a:actual-order-raw-id",
        transaction_ref="actual-transaction-raw-id",
        source_row_id="source-line-raw",
    )
    row.update({"email": "private@example.invalid", "customer_name": "Private Person",
                "raw": {"payment": "private-raw-payload"}})
    batch = normalize_merchant_transactions([row], **(SCOPE | {"mode": "fixture"}))
    serialized = json.dumps(batch.to_dict(), allow_nan=False)
    for forbidden in ("actual-order-raw-id", "actual-transaction-raw-id", "source-line-raw",
                      SCOPE["merchant_account_ref"], SCOPE["source_document_ref"],
                      "private@example.invalid", "Private Person", "private-raw-payload"):
        assert forbidden not in serialized
    event = batch.events[0]
    assert event.payload["evidence_class"] == "fixture"
    assert event.payload["evidence_ref"]["evidence_state"] == "fixture"
    assert event.metadata["no_mutation"] is True
    assert batch.to_dict()["safety"]["provider_calls"] is False


@pytest.mark.parametrize(("overrides", "reason"), [
    ({"status": "authorized"}, "transaction_not_succeeded"),
    ({"status": "pending"}, "transaction_not_succeeded"),
    ({"status": "failed"}, "transaction_not_succeeded"),
    ({"kind": "order"}, "unsupported_transaction_kind"),
    ({"kind": "booking"}, "unsupported_transaction_kind"),
    ({"amount": None}, "missing_or_invalid_amount"),
    ({"amount": True}, "missing_or_invalid_amount"),
    ({"amount": "0"}, "missing_or_invalid_amount"),
    ({"amount": "-2"}, "missing_or_invalid_amount"),
    ({"amount": "NaN"}, "missing_or_invalid_amount"),
    ({"amount": float("inf")}, "missing_or_invalid_amount"),
    ({"amount": "1e20"}, "missing_or_invalid_amount"),
    ({"amount": "1.000000001"}, "missing_or_invalid_amount"),
    ({"currency": ""}, "invalid_currency"),
    ({"currency": "XYZ"}, "invalid_currency"),
    ({"occurred_at": "2026-12-01"}, "invalid_transaction_time"),
    ({"occurred_at": "2026-12-01T00:00:00"}, "invalid_transaction_time"),
    ({"occurred_at": "not-a-timestamp"}, "invalid_transaction_time"),
    ({"merchant_order_ref": "private@example.invalid"}, "missing_or_invalid_order_ref"),
    ({"merchant_order_ref": "order-100"}, "missing_order_namespace"),
    ({"transaction_ref": ""}, "missing_or_invalid_transaction_ref"),
    ({"product_name": "private@example.invalid"}, "invalid_product_name"),
    ({"correlation_id": "private@example.invalid"}, "invalid_correlation_id"),
    ({"workspace_id": "other-workspace"}, "row_scope_mismatch"),
    ({"provider": "shopify"}, "row_scope_mismatch"),
    ({"merchant_account_ref": "other-account"}, "row_scope_mismatch"),
    ({"tax_basis": "assume-exclusive"}, "invalid_tax_basis"),
    ({"tax_basis": False}, "invalid_tax_basis"),
    ({"platform": "meta"}, "invalid_or_partial_campaign_scope"),
    ({"platform": "meta", "ad_account_ref": "act_123", "campaign_id": "campaign:" + "a"*32},
     "invalid_or_partial_campaign_scope"),
])
def test_invalid_or_nonsettled_rows_never_emit_money_events(overrides, reason):
    batch = normalize_merchant_transactions([_row(**overrides)], **SCOPE)
    assert batch.events == ()
    assert batch.to_dict()["coverage"]["rejection_counts"] == {reason: 1}
    assert "private@example.invalid" not in json.dumps(batch.to_dict())


def test_missing_fee_or_payment_remains_unknown_not_a_synthetic_zero():
    empty = normalize_merchant_transactions([], **SCOPE)
    capture_only = normalize_merchant_transactions([_row(tax_basis=None)], **SCOPE)
    assert empty.events == ()
    assert len(capture_only.events) == 1
    assert capture_only.events[0].payload["tax_basis"] == "unknown"
    assert "PaymentFeeObserved" not in capture_only.to_dict()["coverage"]["event_counts"]
    assert not capture_only.to_dict()["coverage"]["source_completeness_verified"]


def test_duplicate_identical_amounts_dedup_but_conflicts_exclude_entire_identity():
    a = _row(source_row_id="row-1")
    b = _row(source_row_id="row-2", amount="1000.1000")
    duplicate = normalize_merchant_transactions([a, b], **SCOPE)
    reordered = normalize_merchant_transactions([b, a], **SCOPE)
    assert duplicate.to_dict() == reordered.to_dict()
    assert len(duplicate.events) == 1
    assert duplicate.duplicate_rows == 1

    conflict = normalize_merchant_transactions([a, _row(amount="1000.11"), _linked()], **SCOPE)
    assert conflict.events == ()
    assert dict(conflict.rejection_counts) == {
        "capture_link_mismatch_or_invalid_capture": 1,
        "conflicting_transaction_identity": 1,
    }
    invalid_twin = normalize_merchant_transactions([a, _row(amount=None)], **SCOPE)
    assert invalid_twin.events == ()
    assert dict(invalid_twin.rejection_counts)["conflicting_transaction_identity"] == 1


def test_reversal_requires_reference_and_link_must_match_currency_order_and_time():
    missing = normalize_merchant_transactions([_linked(capture_transaction_ref="")], **SCOPE)
    assert missing.events == ()
    assert dict(missing.rejection_counts)["missing_or_invalid_capture_ref"] == 1
    old = normalize_merchant_transactions([_linked()], **SCOPE)
    assert len(old.events) == 1
    assert old.events[0].event_type == "RefundIssued"
    assert old.unresolved_capture_links == (old.events[0].payload["transaction_id"],)
    assert old.to_dict()["coverage"]["source_completeness_verified"] is False

    bad = normalize_merchant_transactions(
        [_row(), _linked(currency="USD"), _linked("fee", merchant_order_ref="store-b:other-order"),
         _linked("chargeback", occurred_at="2026-11-30T12:00:00Z")], **SCOPE,
    )
    assert [event.event_type for event in bad.events] == ["PaymentCaptured"]
    assert dict(bad.rejection_counts)["capture_link_mismatch_or_invalid_capture"] == 3


def test_refunds_and_settled_chargebacks_over_capture_are_rejected_deterministically():
    rows = [_row(), _linked(amount="700"), _linked("chargeback", amount="350")]
    batch = normalize_merchant_transactions(rows, **SCOPE)
    reversed_batch = normalize_merchant_transactions(list(reversed(rows)), **SCOPE)
    assert batch.to_dict() == reversed_batch.to_dict()
    assert [event.event_type for event in batch.events] == ["PaymentCaptured"]
    assert dict(batch.rejection_counts) == {"reversals_exceed_capture": 2}


def test_transaction_identity_distinguishes_provider_account_workspace_not_documents():
    a = normalize_merchant_transactions([_row()], **SCOPE).events[0]
    b = normalize_merchant_transactions([_row()], **(SCOPE | {"source_document_ref": "next-export"})).events[0]
    c = normalize_merchant_transactions([_row()], **(SCOPE | {"provider": "shopify"})).events[0]
    d = normalize_merchant_transactions([_row()], **(SCOPE | {"merchant_account_ref": "second-acct"})).events[0]
    e = normalize_merchant_transactions([_row()], **(SCOPE | {"workspace_id": "workspace-2"})).events[0]
    assert a.event_id != b.event_id
    assert a.payload["transaction_id"] == b.payload["transaction_id"]
    assert a.payload["evidence_ref"]["snapshot_hash"] == b.payload["evidence_ref"]["snapshot_hash"]
    assert a.payload["evidence_ref"]["document_ref"] != b.payload["evidence_ref"]["document_ref"]
    assert len({event.event_id for event in (a, c, d, e)}) == 4
    assert a.aggregate_id == c.aggregate_id == d.aggregate_id
    assert a.aggregate_id != e.aggregate_id


def test_real_input_csv_entrypoint_requires_transaction_identity_and_drops_customer_columns(tmp_path):
    text = (
        "merchant_order_ref,transaction_ref,kind,status,occurred_at,currency,amount,product_name,"
        "tax_basis,customer_email\n"
        "store-a:order-100,capt-1,capture,succeeded,2026-12-01T20:15:16Z,MXN,1000.10,Digital Guide,"
        "exclusive,private@example.invalid\n"
    )
    path = tmp_path / "private-export-name.csv"
    path.write_text(text, encoding="utf-8")
    batch = import_merchant_transactions_csv(path, **SCOPE)
    assert batch.events[0].event_type == "PaymentCaptured"
    assert "private-export-name" not in json.dumps(batch.to_dict())
    assert "private@example.invalid" not in json.dumps(batch.to_dict())
    assert batch.to_dict() == parse_merchant_transactions_csv(text, **SCOPE).to_dict()
    with pytest.raises(MerchantImportError, match="missing_or_duplicate_csv_headers"):
        parse_merchant_transactions_csv("Order,Kind,Status,Amount\n100,sale,success,5\n", **SCOPE)
    with pytest.raises(MerchantImportError, match="missing_or_duplicate_csv_headers"):
        parse_merchant_transactions_csv(text.replace("currency,amount", "currency,currency,amount"), **SCOPE)


def test_explicit_namespace_disambiguates_disconnected_store_order_numbers():
    batch = normalize_merchant_transactions([
        _row(merchant_order_ref="store-a:100"), _row(merchant_order_ref="store-b:100", transaction_ref="capt-2"),
    ], **SCOPE)
    assert len({event.aggregate_id for event in batch.events}) == 2


def test_operator_pseudonymous_campaign_aliases_are_exact_but_not_verified():
    campaign = {"platform": "meta", "ad_account_ref": "ad-account:" + "a"*32,
                "campaign_id": "campaign:" + "b"*32}
    batch = normalize_merchant_transactions([_row(**campaign), _linked(**campaign)], **SCOPE)
    assert len(batch.events) == 2
    for event in batch.events:
        assert all(event.payload[key] == value for key, value in campaign.items())
        assert event.metadata["campaign_attribution_verified"] is False
    mismatch = normalize_merchant_transactions([
        _row(**campaign), _linked(**(campaign | {"campaign_id": "campaign:" + "c"*32})),
    ], **SCOPE)
    assert [event.event_type for event in mismatch.events] == ["PaymentCaptured"]
    assert dict(mismatch.rejection_counts) == {"capture_link_mismatch_or_invalid_capture": 1}


def test_observation_identity_preserves_same_document_conflicts_and_ignores_raw_metadata():
    first = normalize_merchant_transactions([_row(source_row_id="row-1")], **SCOPE).events[0]
    changed = normalize_merchant_transactions([_row(source_row_id="row-2", amount="1001")], **SCOPE).events[0]
    changed_row = normalize_merchant_transactions([_row(source_row_id="row-2")], **SCOPE).events[0]
    same = normalize_merchant_transactions([_row(source_row_id="row-1", discarded="ignore")], **SCOPE).events[0]
    fixture = normalize_merchant_transactions([_row(source_row_id="row-1")], **(SCOPE | {"mode": "fixture"})).events[0]
    assert first.event_id == changed.event_id == changed_row.event_id == same.event_id
    assert first.replay_hash() != changed.replay_hash()
    assert first.replay_hash() != changed_row.replay_hash()
    assert first.replay_hash() == same.replay_hash()
    assert fixture.event_id != first.event_id
    assert fixture.payload["transaction_id"] == first.payload["transaction_id"]
    assert fixture.payload["evidence_ref"]["evidence_state"] == "fixture"
    assert first.payload["evidence_ref"]["human_confirmed"] is False
