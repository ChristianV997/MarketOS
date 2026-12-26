"""Normalize operator-prepared merchant transaction evidence without provider calls.

Unlike an order-list export, each input row identifies a specific processor
transaction and its occurred time. No order status, lead, or invoice is
promoted to a capture. The caller receives the existing canonical Event type
for read-only replay; this module neither persists events nor grants authority.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Mapping, Sequence
from uuid import UUID

from backend.contracts.events import Event
from backend.economics.kernel import EconomicsError, EvidenceRef, Money

SOURCE = "backend.ecommerce.merchant_readonly"
MAX_ROWS = 5_000
MAX_BYTES = 1_048_576
EVENT_TYPES = {
    "capture": "PaymentCaptured",
    "refund": "RefundIssued",
    "chargeback": "ChargebackOpened",
    "fee": "PaymentFeeObserved",
}
_REQUIRED_HEADERS = frozenset({
    "merchant_order_ref", "transaction_ref", "kind", "status", "occurred_at",
    "currency", "amount", "product_name",
})
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:#-]{0,159}$")
_DECIMAL = re.compile(r"^[0-9]+(?:\.[0-9]{1,8})?$")
_CONTACT = re.compile(r"@|\+?\d[\d ().-]{7,}\d|\bhttps?://", re.IGNORECASE)
_TAX_BASIS = frozenset({"exclusive", "inclusive", "unknown"})
_PROVIDERS = frozenset({"stripe", "shopify"})
_AD_PLATFORMS = frozenset({"meta", "google", "tiktok"})
_AD_ACCOUNT_ALIAS = re.compile(r"^ad-account:[0-9a-f]{32,64}$")
_CAMPAIGN_ALIAS = re.compile(r"^campaign:[0-9a-f]{32,64}$")
_MODES = frozenset({"manual", "fixture"})
_MAX_AMOUNT = Decimal("1e15")


class MerchantImportError(ValueError):
    """Non-reflective error; raw values/headers/paths are never included."""


def _digest(*parts: Any) -> str:
    serialized = json.dumps(parts, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
    return hashlib.sha256(serialized.encode("ascii")).hexdigest()


def _ref(value: Any, code: str) -> str:
    # Only allow opaque source references; output identifiers are always hashes.
    if not isinstance(value, str) or not _REF.fullmatch(value):
        raise MerchantImportError(code)
    return value


def _alias(prefix: str, *parts: str) -> str:
    return f"{prefix}:{_digest(*parts)}"


def _product(value: Any) -> str:
    # Explicit catalog label, never customer/lead name or free-form notes.
    if (not isinstance(value, str) or not 1 <= len(value) <= 128
            or not value.strip() or not value.isprintable() or _CONTACT.search(value)
            or any(not (c.isalnum() or c in " _-.,/&()+'") for c in value)):
        raise MerchantImportError("invalid_product_name")
    return value.strip()


def _occurred_at(value: Any) -> float:
    if not isinstance(value, str) or len(value) > 40:
        raise MerchantImportError("invalid_transaction_time")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None or parsed.year < 1970:
            raise ValueError
        return parsed.astimezone(timezone.utc).timestamp()
    except (ValueError, OverflowError, OSError):
        raise MerchantImportError("invalid_transaction_time") from None


def _money(value: Any, currency: Any, *, allow_zero: bool) -> Money:
    # CSV strings/Decimal and finite JSON numbers are allowed; missing is not zero.
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        raise MerchantImportError("missing_or_invalid_amount")
    text = str(value)
    if len(text) > 32 or not _DECIMAL.fullmatch(text):
        raise MerchantImportError("missing_or_invalid_amount")
    try:
        result = Money(text, currency)
    except EconomicsError:
        raise MerchantImportError("invalid_currency") from None
    if result.amount >= _MAX_AMOUNT or (result.amount == 0 and not allow_zero):
        raise MerchantImportError("missing_or_invalid_amount")
    return result


def _optional_correlation(value: Any) -> str | None:
    if value is None or value == "":
        return None
    # Only the explicit opaque reviewed conversation UUID, no contact identifiers.
    try:
        if not isinstance(value, str) or len(value) != 36:
            raise ValueError
        return str(UUID(value))
    except (ValueError, AttributeError):
        raise MerchantImportError("invalid_correlation_id") from None


@dataclass(frozen=True)
class MerchantTransactionBatch:
    workspace_id: str
    provider: str
    merchant_account_ref: str
    source_document_ref: str
    mode: str
    events: tuple[Event, ...]
    input_rows: int
    duplicate_rows: int
    rejection_counts: tuple[tuple[str, int], ...]
    unresolved_capture_links: tuple[str, ...]

    def to_dict(self) -> dict[str, Any]:
        """Sanitized evidence intake and coverage, not a completeness statement."""
        return {
            "workspace_id": self.workspace_id,
            "provider": self.provider,
            "merchant_account_ref": self.merchant_account_ref,
            "source_document_ref": self.source_document_ref,
            "mode": self.mode,
            "events": [event.to_dict() for event in self.events],
            "coverage": {
                "input_rows": self.input_rows,
                "accepted_events": len(self.events),
                "duplicate_rows": self.duplicate_rows,
                "event_counts": dict(sorted(Counter(e.event_type for e in self.events).items())),
                "rejection_counts": dict(self.rejection_counts),
                "unresolved_capture_links": list(self.unresolved_capture_links),
                "source_completeness_verified": False,
            },
            "safety": {"dry_run": True, "read_only": True, "provider_calls": False,
                       "no_mutation": True, "pii_redacted": True,
                       "no_payment_authority": True, "no_refund_authority": True},
        }


def _fact_signature(event: Event) -> str:
    fields = {k: v for k, v in event.payload.items() if k not in {"evidence_ref", "source_row_id"}}
    return _digest(event.event_type, event.occurred_at, event.correlation_id, fields)


def _normalize_row(
    row: Mapping[str, Any], *, workspace: str, provider: str, account: str,
    raw_account: str, document: str, mode: str, txn: str,
) -> Event:
    for key, expected in (("workspace_id", workspace), ("provider", provider), ("merchant_account_ref", raw_account)):
        if key in row and row[key] not in ("", None, expected):
            raise MerchantImportError("row_scope_mismatch")

    order_ref = _ref(row.get("merchant_order_ref"), "missing_or_invalid_order_ref")
    namespace, separator, local_ref = order_ref.partition(":")
    if not separator or not namespace or not local_ref or local_ref.startswith(":"):
        raise MerchantImportError("missing_order_namespace")
    # Require an explicit store namespace. Match across processors only when the
    # operator supplies the same unambiguous, namespaced business order mapping.
    order_id = _alias("merchant-order", workspace, order_ref)
    kind = row.get("kind")
    if not isinstance(kind, str) or kind not in EVENT_TYPES:
        raise MerchantImportError("unsupported_transaction_kind")
    if row.get("status") != "succeeded":
        raise MerchantImportError("transaction_not_succeeded")
    occurred_at = _occurred_at(row.get("occurred_at"))
    money = _money(row.get("amount"), row.get("currency"), allow_zero=kind == "fee")
    product = _product(row.get("product_name"))
    tax_basis = row.get("tax_basis")
    if tax_basis is None or tax_basis == "":
        tax_basis = "unknown"
    if not isinstance(tax_basis, str) or tax_basis not in _TAX_BASIS:
        raise MerchantImportError("invalid_tax_basis")
    correlation_id = _optional_correlation(row.get("correlation_id"))
    campaign_scope: dict[str, str] = {}
    platform, ad_account, campaign = (
        row.get("platform"), row.get("ad_account_ref"), row.get("campaign_id")
    )
    if any(value not in (None, "") for value in (platform, ad_account, campaign)):
        if (not isinstance(platform, str) or platform not in _AD_PLATFORMS
                or not isinstance(ad_account, str) or not _AD_ACCOUNT_ALIAS.fullmatch(ad_account)
                or not isinstance(campaign, str) or not _CAMPAIGN_ALIAS.fullmatch(campaign)):
            raise MerchantImportError("invalid_or_partial_campaign_scope")
        campaign_scope = {"platform": platform, "ad_account_ref": ad_account, "campaign_id": campaign}

    capture_ref = row.get("capture_transaction_ref")
    capture_id: str | None = None
    if kind != "capture":
        capture_id = _alias("merchant-transaction", workspace, provider, account,
                            _ref(capture_ref, "missing_or_invalid_capture_ref"))
        if capture_id == txn:
            raise MerchantImportError("self_referential_capture")
    elif capture_ref not in ("", None):
        raise MerchantImportError("unexpected_capture_reference")
    source_row = row.get("source_row_id")
    source_row_id = (
        _alias("merchant-source-row", document, _ref(source_row, "invalid_source_row_id"))
        if source_row not in ("", None) else None
    )
    # Transaction identity identifies money; document/mode identify an observation.
    # Keep the fact (and row aliases) out of the identity: a changed fact under
    # the same document/mode must conflict in the content-checking repository.
    event_id = _alias("merchant-event", workspace, provider, account, txn, document, mode)
    payload = {
        "order_id": order_id,
        "transaction_id": txn,
        "product_name": product,
        "amount": format(money.amount.normalize(), "f"),
        "currency": money.currency,
        "tax_basis": tax_basis,
        "evidence_class": mode,
        "transaction_kind": kind,
        "status": "succeeded",
        "provider": provider,
        "merchant_account_ref": account,
        "capture_transaction_id": capture_id,
        "source_row_id": source_row_id,
        **campaign_scope,
    }
    event_type = EVENT_TYPES[kind]
    # Snapshot describes the sanitized fact, not the source document location.
    # Different document observations remain separate evidence of the same
    # transaction, never independent money. Financial review must select one,
    # reject duplicate transaction identities and resolve disagreement explicitly.
    fact = {k: v for k, v in payload.items() if k != "source_row_id"}
    evidence = EvidenceRef(
        evidence_id=event_id,
        source_type="merchant_transaction_export",
        document_ref=document,
        extraction_method="manual_transaction_normalization",
        evidence_state="fixture" if mode == "fixture" else "observed",
        human_confirmed=False,
        snapshot_hash=_digest(event_type, occurred_at, correlation_id, fact),
    )
    return Event(
        event_id=event_id, workspace_id=workspace, aggregate_type="merchant_order",
        aggregate_id=order_id, event_type=event_type, schema_version=1,
        occurred_at=occurred_at, correlation_id=correlation_id, source=SOURCE,
        payload={**payload, "evidence_ref": evidence.to_dict()},
        metadata={
            "dry_run": True, "read_only": True, "advisory": True,
            "non_authoritative": True, "pii_redacted": True, "no_mutation": True,
            "no_payment_authority": True, "no_refund_authority": True,
            "source_document_ref": document, "import_mode": mode,
            "campaign_attribution_verified": False,
        },
    )


def normalize_merchant_transactions(
    rows: Sequence[Mapping[str, Any]], *, workspace_id: str, provider: str,
    merchant_account_ref: str, source_document_ref: str, mode: str = "fixture",
) -> MerchantTransactionBatch:
    """Build read-only canonical Events from bounded, explicit transaction rows.

    Use exclusively operator-authorized data. This is a normalized merchant
    file contract, not an API fetch or a claim that arbitrary provider exports
    contain unique transaction IDs. No native order-only rows are accepted.
    Reversals/fees may refer to captures outside the file; callers must resolve
    those links and review independent control totals before profit decisions.
    """
    workspace = _ref(workspace_id, "invalid_workspace")
    if not isinstance(provider, str) or provider not in _PROVIDERS:
        raise MerchantImportError("unsupported_provider")
    if not isinstance(mode, str) or mode not in _MODES:
        raise MerchantImportError("unsupported_import_mode")
    raw_account = _ref(merchant_account_ref, "invalid_merchant_account_ref")
    account = _alias("merchant-account", workspace, provider, raw_account)
    document = _alias("merchant-document", workspace, provider, account,
                      _ref(source_document_ref, "invalid_source_document_ref"))
    if not isinstance(rows, (tuple, list)) or len(rows) > MAX_ROWS:
        raise MerchantImportError("invalid_or_oversized_rows")

    groups: dict[str, list[Event | None]] = defaultdict(list)
    rejects: Counter[str] = Counter()
    for row in rows:
        if not isinstance(row, Mapping):
            rejects["invalid_row"] += 1
            continue
        try:
            txn = _alias("merchant-transaction", workspace, provider, account,
                         _ref(row.get("transaction_ref"), "missing_or_invalid_transaction_ref"))
        except MerchantImportError as exc:
            rejects[str(exc)] += 1
            continue
        try:
            event = _normalize_row(row, workspace=workspace, provider=provider, account=account,
                                   raw_account=raw_account, document=document, mode=mode, txn=txn)
        except MerchantImportError as exc:
            rejects[str(exc)] += 1
            groups[txn].append(None)
            continue
        groups[txn].append(event)

    accepted: dict[str, Event] = {}
    duplicates = 0
    for txn, group in sorted(groups.items()):
        candidates = [event for event in group if event is not None]
        if not candidates:
            continue
        if len(candidates) != len(group) or len({_fact_signature(event) for event in candidates}) != 1:
            rejects["conflicting_transaction_identity"] += 1
            continue
        accepted[txn] = min(candidates, key=lambda event: event.replay_hash())
        duplicates += len(candidates) - 1

    # Explicit reversal/fee links may point to a prior export. A missing capture
    # is never replaced by an inferred payment; flag unknown for the reviewer.
    unresolved: set[str] = set()
    invalid_links: set[str] = set()
    for txn, event in accepted.items():
        capture_id = event.payload["capture_transaction_id"]
        if capture_id is None:
            continue
        capture = accepted.get(capture_id)
        if capture is None:
            if capture_id in groups:  # same batch had invalid/conflicting evidence
                invalid_links.add(txn)
            else:
                unresolved.add(txn)
            continue
        if (capture.event_type != EVENT_TYPES["capture"]
                or any(event.payload[key] != capture.payload[key]
                       for key in ("order_id", "product_name", "currency"))
                or (event.payload["tax_basis"] != "unknown"
                    and capture.payload["tax_basis"] != "unknown"
                    and event.payload["tax_basis"] != capture.payload["tax_basis"])
                or any(event.payload.get(key) and capture.payload.get(key)
                       and event.payload[key] != capture.payload[key]
                       for key in ("platform", "ad_account_ref", "campaign_id"))
                or event.occurred_at < capture.occurred_at):
            invalid_links.add(txn)

    for txn in invalid_links:
        accepted.pop(txn)
    if invalid_links:
        rejects["capture_link_mismatch_or_invalid_capture"] += len(invalid_links)

    # An observed refund/settled dispute cannot exceed its mapped capture.
    # Reject all conflicting reversal facts, rather than arbitrarily select a
    # subset by input order. Fee amounts are independent of refund totals.
    reversal_groups: dict[str, list[tuple[str, Event]]] = defaultdict(list)
    for txn, event in accepted.items():
        if event.payload["transaction_kind"] in {"refund", "chargeback"}:
            reversal_groups[event.payload["capture_transaction_id"]].append((txn, event))
    for capture_id, reversals in reversal_groups.items():
        capture = accepted.get(capture_id)
        if capture is None:
            continue
        capture_money = Money(capture.payload["amount"], capture.payload["currency"])
        total = Money.zero(capture_money.currency)
        for _, event in reversals:
            total += Money(event.payload["amount"], event.payload["currency"])
        if total.amount > capture_money.amount:
            for txn, _ in reversals:
                accepted.pop(txn)
            rejects["reversals_exceed_capture"] += len(reversals)

    events = tuple(sorted(accepted.values(), key=lambda event: (event.occurred_at, event.event_id)))
    return MerchantTransactionBatch(
        workspace, provider, account, document, mode, events, len(rows), duplicates,
        tuple(sorted(rejects.items())), tuple(sorted(unresolved & accepted.keys())),
    )


def parse_merchant_transactions_csv(text: str, **scope: Any) -> MerchantTransactionBatch:
    """Parse the normalized merchant template, ignoring non-contract columns."""
    if not isinstance(text, str) or len(text.encode("utf-8", errors="replace")) > MAX_BYTES:
        raise MerchantImportError("invalid_or_oversized_csv")
    try:
        reader = csv.DictReader(io.StringIO(text.lstrip("\ufeff")), strict=True)
        fields = reader.fieldnames or []
        if len(fields) != len(set(fields)) or not _REQUIRED_HEADERS.issubset(fields):
            raise MerchantImportError("missing_or_duplicate_csv_headers")
        rows = []
        for row in reader:
            if len(rows) >= MAX_ROWS or None in row:
                raise MerchantImportError("invalid_or_oversized_csv_rows")
            rows.append(row)
    except csv.Error:
        raise MerchantImportError("invalid_csv") from None
    return normalize_merchant_transactions(rows, **scope)


def import_merchant_transactions_csv(path: str | Path, **scope: Any) -> MerchantTransactionBatch:
    """Read only the authorized local file; never retain its path or raw payload."""
    try:
        with Path(path).open("rb") as handle:
            data = handle.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise MerchantImportError("invalid_or_oversized_csv")
        text = data.decode("utf-8-sig")
    except (OSError, UnicodeError):
        raise MerchantImportError("unreadable_csv") from None
    return parse_merchant_transactions_csv(text, **scope)


__all__ = [
    "MerchantImportError", "MerchantTransactionBatch", "normalize_merchant_transactions",
    "parse_merchant_transactions_csv", "import_merchant_transactions_csv",
]
