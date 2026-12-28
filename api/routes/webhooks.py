"""api.routes.webhooks — signed order/payment webhook receivers.

Two sources funnel into backend.commerce.orders.ingest_order:
  POST /webhooks/stripe   — checkout.session.completed (Stripe Checkout)
  POST /webhooks/shopify  — orders/create and orders/paid (for brands bound to Shopify);
                            orders/cancelled and refunds/create reverse them

Security invariant, non-negotiable: fulfillment is triggered ONLY from a
verified webhook, NEVER from a checkout success redirect. A customer can
freely visit the success URL without having paid; only a signed
server-to-server event proves money moved. If the relevant secret isn't
configured, the endpoint refuses everything (503) rather than accepting
unsigned payloads.

Local testing (Stripe):
    stripe listen --forward-to localhost:8000/webhooks/stripe
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os

import stripe
from fastapi import APIRouter, Header, HTTPException, Request

_log = logging.getLogger(__name__)

router = APIRouter()

_STRIPE_TOLERANCE_S = 300


def _verify_stripe_signature(payload: bytes, sig_header: str, secret: str) -> bool:
    """Verify a Stripe webhook signature via the official stripe SDK.

    Delegates to ``stripe.Webhook.construct_event`` (constant-time
    comparison, timestamp-tolerance check, "t=<ts>,v1=<sig>[,v1=<sig>...]"
    header parsing) rather than hand-rolling the HMAC-SHA256 check — same
    tolerance window (300s) as before. Only the boolean result is used
    here; the parsed Event object is discarded since the caller already
    re-parses the raw body as a plain dict downstream.
    """
    try:
        stripe.Webhook.construct_event(payload, sig_header, secret, tolerance=_STRIPE_TOLERANCE_S)
        return True
    except (ValueError, stripe.error.SignatureVerificationError):
        return False


def _verify_shopify_signature(payload: bytes, hmac_header: str, secret: str) -> bool:
    digest = hmac.new(secret.encode(), payload, hashlib.sha256).digest()
    expected = base64.b64encode(digest).decode()
    return hmac.compare_digest(expected, hmac_header)


def _journal_signature_failure(source: str) -> None:
    """Feeds the webhook_signature_failures alert (backend.monitoring.alerts)
    — a burst of these is either a misconfigured webhook secret or an
    attacker probing the endpoint, and previously there was no signal
    anywhere that it was happening at all."""
    try:
        from backend.orchestration.event_store import event_store, new_workflow_id
        event_store.append(new_workflow_id("webhooksig"), "webhook_signature_failed",
                           workflow="webhook_security", step="verify",
                           data={"source": source})
    except Exception:
        _log.warning("webhook_signature_failure_journal_failed source=%s", source,
                    exc_info=True)


# Event types this route understands. Anything else falls through to the
# generic {"ignored": event_type} branch — that's fine (Stripe sends many
# event types we don't act on), but these are the ones with money-safety
# implications, so they get explicit handling rather than silent ignoring.
_ORDER_EVENT_TYPES = {"checkout.session.completed", "checkout.session.async_payment_succeeded"}
# payment_intent.payment_failed is one declined attempt, not money returned: the customer can still pay
# in the same session, and the event can arrive after the paid order.
_NO_OP_EVENT_TYPES = {"checkout.session.async_payment_failed", "checkout.session.expired",
                      "payment_intent.payment_failed"}
_REVERSAL_EVENT_TYPES = {"charge.refunded", "charge.dispute.created"}


@router.post("/webhooks/stripe")
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(default="", alias="Stripe-Signature"),
):
    secret = os.getenv("STRIPE_WEBHOOK_SECRET", "")
    if not secret:
        # Never accept unsigned payloads — refuse outright rather than
        # silently trust an unverifiable webhook.
        raise HTTPException(status_code=503, detail="stripe_webhook_not_configured")

    body = await request.body()
    if not stripe_signature or not _verify_stripe_signature(body, stripe_signature, secret):
        _journal_signature_failure("stripe")
        raise HTTPException(status_code=400, detail="invalid_signature")

    try:
        event = json.loads(body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="invalid_payload")

    event_id = str(event.get("id", ""))
    event_type = str(event.get("type", ""))

    from backend.data.repositories.order_repository import order_repository

    # Peek (read-only) rather than mark-then-process: marking the event seen
    # BEFORE processing means any transient failure during processing (a
    # locked sqlite write, a malformed metadata field) previously caused a
    # permanent silent order loss — Stripe retries the same event id, the
    # retry sees "already seen" and short-circuits, and ingest_order() never
    # runs a second time despite the customer having paid. Only mark seen
    # once processing actually succeeds, below.
    if event_id and order_repository.event_already_seen(event_id):
        return {"status": "ok", "duplicate": True}

    try:
        if event_type in _ORDER_EVENT_TYPES:
            result = _handle_stripe_order_event(event_type, event, event_id)
        elif event_type in _NO_OP_EVENT_TYPES:
            result = {"status": "ok", "ignored": event_type}
        elif event_type in _REVERSAL_EVENT_TYPES:
            result = _handle_stripe_reversal_event(event_type, event)
        else:
            result = {"status": "ok", "ignored": event_type}
    except Exception as exc:
        _log.error("stripe_webhook_processing_failed event_id=%s type=%s error=%s",
                  event_id, event_type, exc, exc_info=True)
        # 500, not a swallowed error: Stripe retries on any non-2xx, and the
        # event hasn't been marked seen, so the retry actually reprocesses.
        raise HTTPException(status_code=500, detail="processing_failed")

    if event_id:
        order_repository.mark_event_seen(event_id, source="stripe")
    return result


def _with_shipping_details(session: dict) -> dict:
    """The session with ``shipping_details`` filled in. Newer Stripe API versions send it under
    ``collected_information``. The payment (billing) address is never used to ship."""
    collected = (session.get("collected_information") or {}).get("shipping_details") or {}
    for details in (collected, session.get("shipping_details") or {}):
        if (details.get("address") or {}).get("line1"):
            return {**session, "shipping_details": details}
    return session


def _handle_stripe_order_event(event_type: str, event: dict, event_id: str) -> dict:
    session = _with_shipping_details(event.get("data", {}).get("object", {}))

    # checkout.session.completed fires once the *session* is done, which for
    # delayed payment methods (ACH debit, SEPA, ...) can be BEFORE the
    # *payment* actually settles — payment_status stays "unpaid" until the
    # async event below. Ingesting here would place a supplier order (real
    # spend) against payment that hasn't happened yet.
    if event_type == "checkout.session.completed":
        payment_status = session.get("payment_status", "paid")
        if payment_status == "unpaid":
            return {"status": "ok", "ignored": "payment_pending"}

    metadata = session.get("metadata", {}) or {}
    shipping_details = session.get("shipping_details") or {}
    shipping = shipping_details.get("address", {}) or {}
    customer_details = session.get("customer_details", {}) or {}

    payload = {
        "order_id": str(session.get("id", event_id)),
        "brand_id": str(metadata.get("brand_id", "")),
        "product_id": str(metadata.get("product_id", "")),
        "qty": int(metadata.get("qty", 1) or 1),
        "amount": float(session.get("amount_total", 0) or 0) / 100.0,
        "currency": str(session.get("currency") or ""),
        "customer": {
            "email": str(customer_details.get("email", "")),
            "name": str(customer_details.get("name", "")),
            "shipping": {
                # Recipient name/phone: the supplier needs who to ship to,
                # which can differ from the paying customer.
                "name": str(shipping_details.get("name") or customer_details.get("name") or ""),
                "phone": str(shipping_details.get("phone") or customer_details.get("phone") or ""),
                "line1": shipping.get("line1", ""),
                "line2": shipping.get("line2", ""),
                "city": shipping.get("city", ""),
                "state": shipping.get("state", ""),
                "postal_code": shipping.get("postal_code", ""),
                "country": shipping.get("country", ""),
            },
        },
        "utm": {k: v for k, v in metadata.items() if k.startswith("utm_")},
        "tax": float((session.get("total_details") or {}).get("amount_tax", 0) or 0) / 100.0,
        "payment_intent_id": str(session.get("payment_intent") or ""),
    }

    from backend.commerce.orders import ingest_order, reverse_order
    from backend.data.repositories.order_repository import order_repository
    reversal_key = _early_reversal_key(payload["payment_intent_id"])
    # Recorded as refunded from the start, so no batch can pick it up in between.
    payload["already_refunded"] = order_repository.event_already_seen(reversal_key)
    result = ingest_order("stripe", payload)
    if result.get("status") != "ok":
        raise RuntimeError(f"ingest_order_failed: {result.get('error')}")
    # Checked again: the refund may have arrived since. This also books it in the ledger.
    if order_repository.event_already_seen(reversal_key):
        reverse_order(payload["order_id"], reason="reversed_before_order")
        stored = order_repository.get_order(payload["order_id"])
        if stored is None or not stored.side_effects_done:
            # The refund alone would leave revenue negative: have the event sent again.
            raise RuntimeError("order_revenue_not_recorded")
    early = order_repository.early_stripe_partial_refund(payload["payment_intent_id"])
    stored = order_repository.get_order(payload["order_id"])
    if early and stored is not None and stored.fulfillment_status != "REFUNDED":
        from backend.commerce.orders import record_partial_refund
        record_partial_refund(payload["order_id"], early)
    return result


def _early_reversal_key(payment_intent_id: str) -> str:
    """Where a full refund or dispute that arrived before its order is remembered."""
    return f"stripe_reversed_{payment_intent_id}" if payment_intent_id else ""


def _handle_stripe_reversal_event(event_type: str, event: dict) -> dict:
    """charge.refunded / charge.dispute.created reference a PaymentIntent
    rather than our Checkout-Session-derived order_id — look the order up by
    that and reverse it. A partial refund leaves the order open and only
    corrects its revenue."""
    obj = event.get("data", {}).get("object", {})
    payment_intent_id = str(obj.get("payment_intent") or "")

    if not payment_intent_id:
        return {"status": "ok", "ignored": f"{event_type}_no_payment_intent"}

    from backend.data.repositories.order_repository import order_repository
    # Stripe sends charge.refunded for partial refunds too; only `refunded` tells them apart.
    partial = event_type == "charge.refunded" and obj.get("refunded") is False
    order = order_repository.get_order_by_payment_intent(payment_intent_id)
    if order is None:
        # The order's own event may still be on its way. A partial refund keeps its total in the key.
        key = (f"stripe_partial_{payment_intent_id}_{int(obj.get('amount_refunded', 0) or 0)}" if partial
               else _early_reversal_key(payment_intent_id))
        order_repository.mark_event_seen(key, source="stripe")
        # Looked up again in case the order was recorded just before the line above.
        order = order_repository.get_order_by_payment_intent(payment_intent_id)
    if order is None:
        # Nothing on our side to reverse — not an error.
        return {"status": "ok", "ignored": f"{event_type}_no_matching_order"}

    from backend.commerce.orders import record_partial_refund, reverse_order
    if partial:
        return record_partial_refund(
            order.order_id, float(obj.get("amount_refunded", 0) or 0) / 100.0)
    return reverse_order(order.order_id, reason=event_type)


def _apply_shopify_reversals(shopify_order_id: str) -> dict | None:
    """Bring the stored order in line with the cancellation and refunds received for it so far.
    None when there is no such order or nothing to apply. Safe to repeat; raises when it could
    not be applied, so that Shopify sends the event again."""
    from backend.commerce.orders import record_partial_refund, reverse_order
    from backend.data.repositories.order_repository import order_repository

    # A refund doesn't say whether its order was a test order.
    order = (order_repository.get_order(shopify_order_id)
             or order_repository.get_order(f"test_{shopify_order_id}"))
    if order is None or order.source != "shopify":
        return None
    refunded, unconverted = order_repository.shopify_refunds(shopify_order_id, order.currency)
    cancelled = order_repository.event_already_seen(f"shopify_cancelled_{shopify_order_id}")
    if cancelled or (refunded > 0 and refunded >= order.amount - 0.005):
        result = reverse_order(order.order_id, reason="orders/cancelled" if cancelled else "refunds/create")
        if order_repository.get_order(order.order_id).fulfillment_status != "REFUNDED":
            raise RuntimeError(f"order_not_reversed: {result.get('error')}")
        return result
    result = record_partial_refund(order.order_id, refunded) if refunded > 0 else None
    if unconverted and order.fulfillment_status != "REFUNDED":
        return _hold_for_refund_currency(order.order_id)
    return result


def _hold_for_refund_currency(order_id: str) -> dict:
    """A refund in the buyer's currency can't be measured against the order's total, so it
    may be all of it. Nothing more is sent to a supplier, and a person looks at it."""
    from backend.data.repositories.order_repository import order_repository
    from backend.monitoring.alerts import raise_alert

    if order_repository.get_order(order_id).fulfillment_status == "RECEIVED":
        order_repository.update_fulfillment(order_id, "FAILED")
    order_repository.hold(order_id)
    order = order_repository.get_order(order_id)
    if order.fulfillment_status == "RECEIVED":
        raise RuntimeError("order_not_held")
    if order.fulfillment_status != "FAILED":
        next_step = "It already went to the supplier: check the refund and cancel there if it is full."
    elif order.create_sent or order.supplier_order_id:
        next_step = "It may already be at the supplier: check there before ordering or cancelling anything."
    else:
        next_step = "Nothing was sent to a supplier: check the refund, then order by hand or refund the rest."
    raise_alert(f"refund_currency:{order_id}",
                f"Shopify order {order_id} has a refund in another currency, so its size is unknown. "
                + next_step,
                order_id=order_id, reason="refund_currency")
    return {"status": "ok", "order_id": order_id, "needs_review": "refund_currency"}


def _handle_shopify_reversal_event(topic: str, event: dict) -> dict:
    """orders/cancelled carries the order, refunds/create one refund of it. Each is remembered
    before the order is looked up, because it can arrive before the order does."""
    from backend.data.repositories.order_repository import order_repository

    event_id = str(event.get("id") or "")
    order_id = event_id if topic == "orders/cancelled" else str(event.get("order_id") or "")
    if not event_id or not order_id:
        return {"status": "ok", "ignored": f"{topic}_no_id"}
    if topic == "orders/cancelled":
        order_repository.mark_event_seen(f"shopify_cancelled_{order_id}", source="shopify")
    else:
        # A pending refund counts: no second event comes when it settles.
        amounts: dict[str, float] = {}  # by currency; "" is the shop's own
        for t in event.get("transactions") or []:
            if t.get("kind") != "refund" or t.get("status") in ("failure", "error"):
                continue
            shop_money = ((t.get("amount_set") or {}).get("shop_money") or {}).get("amount")
            currency = "" if shop_money else str(t.get("currency") or "").upper()
            amounts[currency] = amounts.get(currency, 0.0) + float(shop_money or t.get("amount") or 0)
        if not any(value > 0 for value in amounts.values()):
            return {"status": "ok", "ignored": "no_money_refunded"}
        for currency, value in amounts.items():
            order_repository.record_shopify_refund(f"{event_id}:{currency}", order_id, value, currency)
    return _apply_shopify_reversals(order_id) or {"status": "ok", "ignored": f"{topic}_no_matching_order"}


def _alert_multi_item_order(order_id: str, line_items: list[dict]) -> None:
    from backend.data.repositories.order_repository import order_repository
    from backend.monitoring.alerts import raise_alert

    stored = order_repository.get_order(order_id)
    if stored is None or stored.fulfillment_status != "FAILED":  # cancelled or refunded already
        return
    items = ", ".join(f"{i.get('quantity', 1)} x {i.get('sku') or i.get('title') or i.get('product_id')}"
                      for i in line_items)
    raise_alert(f"multi_item_order:{order_id}",
                f"Paid Shopify order {order_id} has {len(line_items)} line items ({items}). Nothing was "
                f"sent to a supplier: order every item by hand, or refund it.",
                order_id=order_id, reason="multiple_items")


def _alert_partly_refunded_order(order_id: str) -> None:
    from backend.data.repositories.order_repository import order_repository
    from backend.monitoring.alerts import raise_alert

    stored = order_repository.get_order(order_id)
    if stored is None or stored.fulfillment_status != "FAILED":  # cancelled or refunded already
        return
    raise_alert(f"partly_refunded_order:{order_id}",
                f"Shopify order {order_id} arrived already partly refunded. Nothing was sent to a supplier: "
                f"order what is still owed by hand, or refund the rest.",
                order_id=order_id, reason="partially_refunded")


@router.post("/webhooks/shopify")
async def shopify_webhook(
    request: Request,
    x_shopify_hmac_sha256: str = Header(default="", alias="X-Shopify-Hmac-Sha256"),
    x_shopify_topic: str = Header(default="", alias="X-Shopify-Topic"),
):
    secret = os.getenv("SHOPIFY_WEBHOOK_SECRET", "")
    if not secret:
        raise HTTPException(status_code=503, detail="shopify_webhook_not_configured")

    body = await request.body()
    if not x_shopify_hmac_sha256 or not _verify_shopify_signature(
        body, x_shopify_hmac_sha256, secret
    ):
        _journal_signature_failure("shopify")
        raise HTTPException(status_code=400, detail="invalid_signature")

    if x_shopify_topic and x_shopify_topic not in {
            "orders/create", "orders/paid", "orders/cancelled", "refunds/create"}:
        return {"status": "ok", "ignored": x_shopify_topic}

    try:
        order = json.loads(body)
    except json.JSONDecodeError:
        raise HTTPException(status_code=400, detail="invalid_payload")

    from backend.data.repositories.order_repository import order_repository
    if x_shopify_topic in {"orders/cancelled", "refunds/create"}:
        try:
            return _handle_shopify_reversal_event(x_shopify_topic, order)
        except Exception as exc:
            _log.error("shopify_webhook_processing_failed topic=%s id=%s error=%s",
                       x_shopify_topic, order.get("id"), exc, exc_info=True)
            raise HTTPException(status_code=500, detail="processing_failed")

    order_id = str(order.get("id", ""))
    dedupe_key = f"shopify_{order_id}"
    if order_id and order_repository.event_already_seen(dedupe_key):
        return {"status": "ok", "duplicate": True}

    # orders/create also fires for orders with no money yet (bank transfer, manual or
    # only authorized payment), and an ingested order is open for a supplier order.
    # Not marked as seen: orders/paid brings the same order once it is paid.
    status = str(order.get("financial_status") or "").lower()
    partly_refunded = status == "partially_refunded"  # paid, but what was given back is unknown
    blocked = "cancelled" if order.get("cancelled_at") else (
        "" if status == "paid" or partly_refunded else "not_paid")
    if blocked:
        _log.warning("shopify_order_not_ingested order_id=%s reason=%s", order_id, blocked)
        return {"status": "ok", "ignored": blocked}

    try:
        line_items = order.get("line_items") or [{}]
        first_item = line_items[0]
        # An order row holds one product. Ordering only the first would short the customer.
        multi_item = len(line_items) > 1
        customer = order.get("customer") or {}
        shipping = order.get("shipping_address") or {}
        note_attrs = {a.get("name", ""): a.get("value", "")
                      for a in (order.get("note_attributes") or [])}

        payload = {
            # A Shopify test order is marked so the profit cap and supplier skip it.
            "order_id": f"test_{order_id}" if order.get("test") else order_id,
            "brand_id": str(note_attrs.get("brand_id", "")),
            "product_id": ("multiple_items" if multi_item
                           else str(first_item.get("sku", first_item.get("product_id", "")))),
            "qty": sum(int(i.get("quantity", 1) or 1) for i in line_items),
            "amount": float(order.get("total_price", 0.0) or 0.0),
            "currency": str(order.get("currency") or ""),
            "customer": {
                "email": str(order.get("email", customer.get("email", ""))),
                "name": f"{customer.get('first_name', '')} {customer.get('last_name', '')}".strip(),
                "customer_id": str(customer.get("id", "")),
                "shipping": {
                    "name": str(shipping.get("name")
                                or f"{shipping.get('first_name', '')} {shipping.get('last_name', '')}".strip()
                                or f"{customer.get('first_name', '')} {customer.get('last_name', '')}".strip()),
                    "phone": str(shipping.get("phone", "") or ""),
                    "line1": shipping.get("address1", ""),
                    "line2": shipping.get("address2", ""),
                    "city": shipping.get("city", ""),
                    "state": shipping.get("province", ""),
                    "postal_code": shipping.get("zip", ""),
                    # Suppliers need the ISO code; Shopify's "country" is the
                    # full name ("United States"), country_code is "US".
                    "country": shipping.get("country_code") or shipping.get("country", ""),
                },
            },
            "utm": {k: v for k, v in note_attrs.items() if k.startswith("utm_")},
        }

        # Recorded as refunded from the start, so no batch can pick it up in between.
        refunded, unconverted = order_repository.shopify_refunds(order_id, payload["currency"])
        payload["hold"] = multi_item or unconverted or partly_refunded
        payload["tax"] = float(order.get("total_tax", 0.0) or 0.0)
        payload["already_refunded"] = (
            order_repository.event_already_seen(f"shopify_cancelled_{order_id}")
            or (refunded > 0 and refunded >= payload["amount"] - 0.005))

        from backend.commerce.orders import ingest_order
        result = ingest_order("shopify", payload)
        if result.get("status") != "ok":
            raise RuntimeError(f"ingest_order_failed: {result.get('error')}")
        # Checked again: one may have arrived since. This also books it in the ledger.
        if _apply_shopify_reversals(order_id) is not None:
            stored = order_repository.get_order(payload["order_id"])
            if stored is None or not stored.side_effects_done:
                # The refund alone would leave revenue negative: have the event sent again.
                raise RuntimeError("order_revenue_not_recorded")
        if multi_item:
            _alert_multi_item_order(payload["order_id"], line_items)
        elif partly_refunded:
            _alert_partly_refunded_order(payload["order_id"])
    except Exception as exc:
        _log.error("shopify_webhook_processing_failed order_id=%s error=%s",
                  order_id, exc, exc_info=True)
        raise HTTPException(status_code=500, detail="processing_failed")

    if order_id:
        order_repository.mark_event_seen(dedupe_key, source="shopify")
    return result
