"""Tests for api.routes.webhooks — signed Stripe/Shopify order intake.

Fulfillment must trigger ONLY from a verified signature, never from an
unsigned or malformed payload, and never twice for the same event
(webhook retries are idempotent).
"""
import base64
import hashlib
import hmac
import json
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def _isolated_state(monkeypatch, tmp_path):
    import backend.core.persistence as pers
    monkeypatch.setattr(pers, "STATE_DIR", str(tmp_path))
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", "whsec_test_secret")
    monkeypatch.setenv("SHOPIFY_WEBHOOK_SECRET", "shpss_test_secret")
    yield


@pytest.fixture
def commerce(monkeypatch, tmp_path):
    from backend.commerce.brands import Brand, BrandRegistry
    from backend.commerce.catalog import STATUS_LIVE, CatalogEntry, ProductCatalog
    import backend.commerce.brands as brands_mod
    import backend.commerce.catalog as cat_mod
    from backend.data.repositories.order_repository import OrderRepository
    import backend.commerce.orders as orders_mod
    import api.routes.webhooks as webhooks_mod

    registry = BrandRegistry()
    catalog = ProductCatalog()
    monkeypatch.setattr(brands_mod, "brand_registry", registry)
    monkeypatch.setattr(cat_mod, "product_catalog", catalog)

    repo = OrderRepository(db_path=str(tmp_path / "orders.db"))
    monkeypatch.setattr(orders_mod, "order_repository", repo, raising=False)
    monkeypatch.setattr(webhooks_mod, "order_repository", repo, raising=False)
    import backend.data.repositories.order_repository as repo_mod
    monkeypatch.setattr(repo_mod, "order_repository", repo)

    from backend.data.repositories.roas_repository import RoasRepository
    monkeypatch.setattr(orders_mod, "_roas_repo",
                        RoasRepository(db_path=str(tmp_path / "roas.db")))

    registry.upsert(Brand(brand_id="beauty", name="Beauty Co", category="beauty"))
    catalog.register(CatalogEntry(
        product_id="jade-roller", brand_id="beauty", title="Jade Roller",
        retail_price=19.99, status=STATUS_LIVE,
    ))
    return repo


@pytest.fixture
def client():
    from backend.api import app
    return TestClient(app)


def _stripe_signature(body: bytes, secret: str, ts: int | None = None) -> str:
    ts = ts or int(time.time())
    signed_payload = f"{ts}.".encode() + body
    sig = hmac.new(secret.encode(), signed_payload, hashlib.sha256).hexdigest()
    return f"t={ts},v1={sig}"


def _shopify_signature(body: bytes, secret: str) -> str:
    digest = hmac.new(secret.encode(), body, hashlib.sha256).digest()
    return base64.b64encode(digest).decode()


def _stripe_event(event_id="evt_1", session_id="cs_test_1", brand_id="beauty",
                   product_id="jade-roller", amount_cents=1999, event_type="checkout.session.completed"):
    return {
        "id": event_id,
        "object": "event",
        "type": event_type,
        "data": {"object": {
            "id": session_id,
            "amount_total": amount_cents,
            "currency": "usd",
            "metadata": {"brand_id": brand_id, "product_id": product_id,
                        "qty": "1", "utm_source": "tiktok"},
            "customer_details": {"email": "buyer@example.com", "name": "Buyer One"},
            "shipping_details": {"address": {
                "line1": "123 Main St", "city": "Austin", "state": "TX",
                "postal_code": "78701", "country": "US",
            }},
        }},
    }


class TestStripeWebhook:
    def test_missing_secret_returns_503(self, commerce, client, monkeypatch):
        monkeypatch.delenv("STRIPE_WEBHOOK_SECRET", raising=False)
        resp = client.post("/webhooks/stripe", content=b"{}",
                           headers={"Stripe-Signature": "t=1,v1=x"})
        assert resp.status_code == 503

    def test_missing_signature_rejected(self, commerce, client):
        body = json.dumps(_stripe_event()).encode()
        resp = client.post("/webhooks/stripe", content=body)
        assert resp.status_code == 400

    def test_invalid_signature_rejected(self, commerce, client):
        body = json.dumps(_stripe_event()).encode()
        resp = client.post("/webhooks/stripe", content=body,
                           headers={"Stripe-Signature": "t=1,v1=deadbeef"})
        assert resp.status_code == 400

    def test_stale_timestamp_rejected(self, commerce, client):
        body = json.dumps(_stripe_event()).encode()
        old_sig = _stripe_signature(body, "whsec_test_secret", ts=int(time.time()) - 10_000)
        resp = client.post("/webhooks/stripe", content=body,
                           headers={"Stripe-Signature": old_sig})
        assert resp.status_code == 400

    def test_valid_signature_ingests_order(self, commerce, client):
        event = _stripe_event()
        body = json.dumps(event).encode()
        sig = _stripe_signature(body, "whsec_test_secret")
        resp = client.post("/webhooks/stripe", content=body,
                           headers={"Stripe-Signature": sig})
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["is_new"] is True

        order = commerce.get_order("cs_test_1")
        assert order is not None
        assert order.amount == 19.99
        assert order.brand_id == "beauty"
        assert order.fulfillment_status == "RECEIVED"

        customer = commerce.get_customer(order.customer_id)
        assert customer.email == "buyer@example.com"
        assert customer.shipping["city"] == "Austin"

    def test_replayed_event_is_deduped(self, commerce, client):
        event = _stripe_event()
        body = json.dumps(event).encode()
        sig = _stripe_signature(body, "whsec_test_secret")
        client.post("/webhooks/stripe", content=body, headers={"Stripe-Signature": sig})
        resp2 = client.post("/webhooks/stripe", content=body, headers={"Stripe-Signature": sig})
        assert resp2.json().get("duplicate") is True

    def test_non_checkout_event_ignored(self, commerce, client):
        event = _stripe_event(event_id="evt_2", event_type="payment_intent.created")
        body = json.dumps(event).encode()
        sig = _stripe_signature(body, "whsec_test_secret")
        resp = client.post("/webhooks/stripe", content=body, headers={"Stripe-Signature": sig})
        assert resp.status_code == 200
        assert resp.json().get("ignored") == "payment_intent.created"
        assert commerce.get_order("cs_test_1") is None

    def test_unpaid_session_not_ingested_pending_async_payment(self, commerce, client):
        """A delayed payment method (ACH, SEPA) completes the *session*
        before the *payment* — ingesting here would place a supplier order
        against money that hasn't actually moved yet."""
        event = _stripe_event()
        event["data"]["object"]["payment_status"] = "unpaid"
        body = json.dumps(event).encode()
        sig = _stripe_signature(body, "whsec_test_secret")
        resp = client.post("/webhooks/stripe", content=body, headers={"Stripe-Signature": sig})
        assert resp.status_code == 200
        assert resp.json().get("ignored") == "payment_pending"
        assert commerce.get_order("cs_test_1") is None

    def test_async_payment_succeeded_ingests_order(self, commerce, client):
        event = _stripe_event(event_type="checkout.session.async_payment_succeeded")
        body = json.dumps(event).encode()
        sig = _stripe_signature(body, "whsec_test_secret")
        resp = client.post("/webhooks/stripe", content=body, headers={"Stripe-Signature": sig})
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
        assert commerce.get_order("cs_test_1") is not None

    def test_async_payment_failed_is_a_noop(self, commerce, client):
        event = _stripe_event(event_type="checkout.session.async_payment_failed")
        body = json.dumps(event).encode()
        sig = _stripe_signature(body, "whsec_test_secret")
        resp = client.post("/webhooks/stripe", content=body, headers={"Stripe-Signature": sig})
        assert resp.status_code == 200
        assert commerce.get_order("cs_test_1") is None

    def test_session_expired_is_a_noop(self, commerce, client):
        event = _stripe_event(event_type="checkout.session.expired")
        body = json.dumps(event).encode()
        sig = _stripe_signature(body, "whsec_test_secret")
        resp = client.post("/webhooks/stripe", content=body, headers={"Stripe-Signature": sig})
        assert resp.status_code == 200
        assert commerce.get_order("cs_test_1") is None

    def test_refund_reverses_the_order(self, commerce, client):
        event = _stripe_event()
        event["data"]["object"]["payment_intent"] = "pi_123"
        body = json.dumps(event).encode()
        sig = _stripe_signature(body, "whsec_test_secret")
        client.post("/webhooks/stripe", content=body, headers={"Stripe-Signature": sig})
        assert commerce.get_order("cs_test_1").fulfillment_status == "RECEIVED"

        refund_event = {
            "id": "evt_refund_1", "object": "event", "type": "charge.refunded",
            "data": {"object": {"id": "ch_1", "payment_intent": "pi_123"}},
        }
        refund_body = json.dumps(refund_event).encode()
        refund_sig = _stripe_signature(refund_body, "whsec_test_secret")
        resp = client.post("/webhooks/stripe", content=refund_body,
                           headers={"Stripe-Signature": refund_sig})
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"
        assert commerce.get_order("cs_test_1").fulfillment_status == "REFUNDED"

    def _send(self, client, event):
        body = json.dumps(event).encode()
        resp = client.post("/webhooks/stripe", content=body,
                           headers={"Stripe-Signature": _stripe_signature(body, "whsec_test_secret")})
        assert resp.status_code == 200
        return resp.json()

    def _paid_order(self, client):
        event = _stripe_event()
        event["data"]["object"]["payment_intent"] = "pi_123"
        self._send(client, event)

    def _refund(self, client, event_id, cents, refunded):
        return self._send(client, {
            "id": event_id, "object": "event", "type": "charge.refunded",
            "data": {"object": {"id": "ch_1", "payment_intent": "pi_123",
                                "amount_refunded": cents, "refunded": refunded}},
        })

    def _ledger(self):
        from backend.commerce.orders import _get_roas_repo
        with sqlite3.connect(_get_roas_repo().db_path) as conn:
            return dict(conn.execute("SELECT id, total_price FROM orders"))

    def test_partial_refund_keeps_the_order_and_records_only_what_was_returned(self, commerce, client):
        self._paid_order(client)
        result = self._refund(client, "evt_p1", 300, False)
        assert (result["status"], result["refunded_amount"]) == ("ok", 3.0)
        assert commerce.get_order("cs_test_1").fulfillment_status == "RECEIVED"
        assert self._ledger()["refund_cs_test_1"] == -3.0

    def test_partial_refunds_do_not_add_up_twice_or_go_backwards(self, commerce, client):
        self._paid_order(client)
        self._refund(client, "evt_p2", 500, False)  # Stripe sends the running total, in any order
        self._refund(client, "evt_p1", 300, False)
        assert self._ledger()["refund_cs_test_1"] == -5.0

    def test_partial_then_full_refund_reverses_the_whole_order_once(self, commerce, client):
        self._paid_order(client)
        amount = commerce.get_order("cs_test_1").amount
        self._refund(client, "evt_p1", 300, False)
        self._refund(client, "evt_full", round(amount * 100), True)
        self._refund(client, "evt_p2", 500, False)  # delivered late
        assert commerce.get_order("cs_test_1").fulfillment_status == "REFUNDED"
        assert self._ledger()["refund_cs_test_1"] == -amount

    @pytest.mark.parametrize("event_type", ["charge.refunded", "charge.dispute.created"])
    def test_a_refund_that_arrives_before_its_order_still_stops_it(self, commerce, client, event_type):
        """Stripe doesn't promise an order: the order's own event may have failed once and come back later."""
        result = self._send(client, {
            "id": "evt_early", "object": "event", "type": event_type,
            "data": {"object": {"id": "x_1", "payment_intent": "pi_123"}},
        })
        assert result["ignored"] == f"{event_type}_no_matching_order"
        self._paid_order(client)
        order = commerce.get_order("cs_test_1")
        assert order.fulfillment_status == "REFUNDED"
        assert self._ledger()["refund_cs_test_1"] == -order.amount

    def test_an_order_refunded_early_is_never_open_to_a_batch(self, commerce, client, monkeypatch):
        import backend.commerce.orders as orders_mod
        self._refund(client, "evt_full", 1999, True)
        with monkeypatch.context() as broken:  # the refund can't be booked yet: the event fails and is sent again
            broken.setattr(orders_mod, "reverse_order", lambda *a, **k: (_ for _ in ()).throw(OSError("locked")))
            with pytest.raises(AssertionError):
                self._paid_order(client)
        assert commerce.orders_by_status("RECEIVED") == []
        self._paid_order(client)
        assert sum(self._ledger().values()) == 0

    def test_an_early_refund_is_not_booked_against_missing_revenue(self, commerce, client, monkeypatch):
        import backend.commerce.orders as orders_mod
        self._refund(client, "evt_full", 1999, True)
        with monkeypatch.context() as broken:
            broken.setattr(orders_mod, "_mirror_to_attribution",
                           lambda *a: (_ for _ in ()).throw(OSError("locked")))
            with pytest.raises(AssertionError):
                self._paid_order(client)
        self._paid_order(client)
        assert len(self._ledger()) == 2 and sum(self._ledger().values()) == 0

    def test_a_refund_during_the_save_stops_the_order_even_if_revenue_fails(self, commerce, client, monkeypatch):
        import backend.commerce.orders as orders_mod
        save = commerce.record_order

        def refunded_just_before_saving(order):
            self._refund(client, "evt_full", 1999, True)
            return save(order)

        with monkeypatch.context() as broken:
            broken.setattr(commerce, "record_order", refunded_just_before_saving)
            broken.setattr(orders_mod, "_mirror_to_attribution",
                           lambda *a: (_ for _ in ()).throw(OSError("locked")))
            with pytest.raises(AssertionError):
                self._paid_order(client)
        assert commerce.orders_by_status("RECEIVED") == []
        self._paid_order(client)
        assert len(self._ledger()) == 2 and sum(self._ledger().values()) == 0

    def test_an_order_recorded_while_its_refund_is_handled_is_still_stopped(self, commerce, client, monkeypatch):
        find, looked = commerce.get_order_by_payment_intent, []

        def slow_find(payment_intent_id):
            found = find(payment_intent_id)
            if not looked:
                looked.append(1)
                self._paid_order(client)
            return found

        monkeypatch.setattr(commerce, "get_order_by_payment_intent", slow_find)
        self._refund(client, "evt_full", 1999, True)
        assert commerce.get_order("cs_test_1").fulfillment_status == "REFUNDED"

    def test_an_early_decline_or_partial_refund_does_not_stop_the_order(self, commerce, client):
        self._send(client, {  # the first card was declined, the second one paid
            "id": "evt_declined", "object": "event", "type": "payment_intent.payment_failed",
            "data": {"object": {"id": "pi_123"}},
        })
        self._refund(client, "evt_p1", 300, False)
        self._paid_order(client)
        assert commerce.get_order("cs_test_1").fulfillment_status == "RECEIVED"

    def test_a_refund_without_a_payment_intent_touches_no_order(self, commerce, client):
        event = _stripe_event()
        event["data"]["object"]["payment_intent"] = None
        self._send(client, event)
        result = self._send(client, {
            "id": "evt_null", "object": "event", "type": "charge.refunded",
            "data": {"object": {"id": "ch_9", "payment_intent": None, "refunded": True}},
        })
        assert result["ignored"] == "charge.refunded_no_payment_intent"
        assert commerce.get_order("cs_test_1").fulfillment_status == "RECEIVED"

    def test_a_failed_ledger_write_is_retried(self, commerce, client, monkeypatch):
        import backend.commerce.orders as orders_mod
        self._paid_order(client)
        with monkeypatch.context() as broken:
            broken.setattr(orders_mod, "_get_roas_repo", lambda: (_ for _ in ()).throw(OSError("locked")))
            with pytest.raises(AssertionError):
                self._refund(client, "evt_p1", 300, False)
        self._refund(client, "evt_p1", 300, False)
        assert self._ledger()["refund_cs_test_1"] == -3.0

    def test_refund_with_no_matching_order_is_a_noop(self, commerce, client):
        refund_event = {
            "id": "evt_refund_2", "object": "event", "type": "charge.refunded",
            "data": {"object": {"id": "ch_2", "payment_intent": "pi_unknown"}},
        }
        body = json.dumps(refund_event).encode()
        sig = _stripe_signature(body, "whsec_test_secret")
        resp = client.post("/webhooks/stripe", content=body, headers={"Stripe-Signature": sig})
        assert resp.status_code == 200
        assert resp.json().get("ignored") == "charge.refunded_no_matching_order"

    def test_processing_failure_returns_500_and_event_not_marked_seen(
        self, commerce, client, monkeypatch
    ):
        """The Tier 1 fix: a transient failure during processing must
        surface as a 500 (so Stripe retries) and must NOT mark the event
        seen — the pre-fix behavior marked it seen first, so a retry after
        a transient failure short-circuited on 'duplicate' and the order
        was silently lost forever despite the customer having paid."""
        import backend.commerce.orders as orders_mod

        monkeypatch.setattr(
            orders_mod, "ingest_order",
            lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("db locked")),
        )
        event = _stripe_event(event_id="evt_crash_1")
        body = json.dumps(event).encode()
        sig = _stripe_signature(body, "whsec_test_secret")
        resp = client.post("/webhooks/stripe", content=body, headers={"Stripe-Signature": sig})
        assert resp.status_code == 500
        assert not commerce.event_already_seen("evt_crash_1")


class TestShopifyWebhook:
    def _order_payload(self):
        return {
            "id": 555,
            "email": "shop@example.com",
            "total_price": "24.50",
            "currency": "USD",
            "customer": {"id": 999, "first_name": "Sam", "last_name": "Buyer"},
            "shipping_address": {"address1": "1 Elm St", "city": "Dallas",
                                 "province": "TX", "zip": "75001", "country": "US"},
            "line_items": [{"sku": "jade-roller", "quantity": 1}],
            "note_attributes": [{"name": "brand_id", "value": "beauty"},
                                {"name": "utm_source", "value": "organic"}],
            "financial_status": "paid",
            "cancelled_at": None,
        }

    def _send(self, client, payload, topic):
        body = json.dumps(payload).encode()
        return client.post("/webhooks/shopify", content=body,
                           headers={"X-Shopify-Hmac-Sha256": _shopify_signature(body, "shpss_test_secret"),
                                    "X-Shopify-Topic": topic})

    def test_missing_secret_returns_503(self, commerce, client, monkeypatch):
        monkeypatch.delenv("SHOPIFY_WEBHOOK_SECRET", raising=False)
        resp = client.post("/webhooks/shopify", content=b"{}",
                           headers={"X-Shopify-Hmac-Sha256": "x"})
        assert resp.status_code == 503

    def test_invalid_signature_rejected(self, commerce, client):
        body = json.dumps(self._order_payload()).encode()
        resp = client.post("/webhooks/shopify", content=body,
                           headers={"X-Shopify-Hmac-Sha256": "bogus=="})
        assert resp.status_code == 400

    def test_valid_signature_ingests_order(self, commerce, client):
        body = json.dumps(self._order_payload()).encode()
        sig = _shopify_signature(body, "shpss_test_secret")
        resp = client.post("/webhooks/shopify", content=body,
                           headers={"X-Shopify-Hmac-Sha256": sig,
                                   "X-Shopify-Topic": "orders/create"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "ok"

        order = commerce.get_order("555")
        assert order is not None
        assert order.amount == 24.50
        assert order.brand_id == "beauty"

    def test_ignored_topic(self, commerce, client):
        body = json.dumps(self._order_payload()).encode()
        sig = _shopify_signature(body, "shpss_test_secret")
        resp = client.post("/webhooks/shopify", content=body,
                           headers={"X-Shopify-Hmac-Sha256": sig,
                                   "X-Shopify-Topic": "orders/updated"})
        assert resp.json().get("ignored") == "orders/updated"
        assert commerce.get_order("555") is None

    @pytest.mark.parametrize("status", ["pending", "authorized", "partially_paid", "voided", "refunded", "", None])
    def test_an_order_that_is_not_paid_is_never_open_for_the_supplier(self, commerce, client, status):
        resp = self._send(client, {**self._order_payload(), "financial_status": status}, "orders/create")
        assert resp.status_code == 200
        assert resp.json()["ignored"] == "not_paid"
        assert commerce.get_order("555") is None

    def test_a_cancelled_order_is_not_ingested(self, commerce, client):
        payload = {**self._order_payload(), "cancelled_at": "2026-12-28T00:00:00Z"}
        assert self._send(client, payload, "orders/create").json()["ignored"] == "cancelled"
        assert commerce.get_order("555") is None

    def test_an_order_paid_later_is_ingested_once(self, commerce, client):
        self._send(client, {**self._order_payload(), "financial_status": "pending"}, "orders/create")
        assert self._send(client, self._order_payload(), "orders/paid").json()["is_new"] is True
        assert commerce.get_order("555").amount == 24.50
        assert self._send(client, self._order_payload(), "orders/paid").json()["duplicate"] is True
        assert self._send(client, self._order_payload(), "orders/create").json()["duplicate"] is True
