# ruff: noqa: F811 - pytest fixtures are imported and then named as parameters
"""Paid orders are not lost, and the profit that raises the ad cap is not overstated."""
import json
import sqlite3

import pytest

from tests.test_webhooks import (  # noqa: F401
    _isolated_state, _shopify_signature, _stripe_event, _stripe_signature, client, commerce,
)


def _shopify(client, order_id, topic="orders/paid", **extra):
    body = json.dumps({"id": order_id, "financial_status": "paid", "currency": "USD", "total_price": "100.00",
                       "line_items": [{"sku": "jade-roller", "quantity": 1}], **extra}).encode()
    return client.post("/webhooks/shopify", content=body, headers={
        "X-Shopify-Hmac-Sha256": _shopify_signature(body, "shpss_test_secret"), "X-Shopify-Topic": topic})


def _stripe(client, event):
    body = json.dumps(event).encode()
    return client.post("/webhooks/stripe", content=body,
                       headers={"Stripe-Signature": _stripe_signature(body, "whsec_test_secret")})


def _priced(monkeypatch):
    from backend.commerce.catalog import STATUS_LIVE, CatalogEntry, product_catalog
    product_catalog.register(CatalogEntry(product_id="jade-roller", brand_id="beauty", title="Jade Roller",
                                          retail_price=100.0, landed_cost=10.0, status=STATUS_LIVE))
    monkeypatch.setenv("MARGIN_PAYMENT_FEE_PCT", "0")
    monkeypatch.setenv("MARGIN_PAYMENT_FEE_FIXED", "0")


def test_a_partly_refunded_paid_order_is_held_for_a_person(commerce, client, monkeypatch):
    alerts = []
    monkeypatch.setattr("backend.monitoring.alerts.raise_alert", lambda key, message, **data: alerts.append(key))

    assert _shopify(client, 7001, financial_status="partially_refunded").status_code == 200

    assert commerce.get_order("7001").fulfillment_status == "FAILED"
    assert any("7001" in key for key in alerts)


def test_collected_tax_is_not_profit(commerce, client, monkeypatch):
    from backend.risk.profit_budget import _order_profit
    _priced(monkeypatch)
    assert _shopify(client, 7002, total_tax="20.00").status_code == 200
    commerce.update_fulfillment("7002", "PLACED", supplier_order_id="S1")

    revenue, goods, _fees, _count = _order_profit()

    assert (revenue, goods) == (80.0, 10.0)


def test_a_stripe_partial_refund_that_arrives_first_still_comes_off_revenue(commerce, client):
    from backend.risk.profit_budget import refunded_amounts
    _stripe(client, {"id": "evt_p", "object": "event", "type": "charge.refunded",
                     "data": {"object": {"payment_intent": "pi_123", "refunded": False, "amount_refunded": 300}}})

    paid = _stripe_event()
    paid["data"]["object"]["payment_intent"] = "pi_123"
    assert _stripe(client, paid).status_code == 200

    assert commerce.get_order("cs_test_1").fulfillment_status == "RECEIVED"
    assert refunded_amounts() == {"cs_test_1": 3.0}


def test_the_create_sent_upgrade_is_all_or_nothing(tmp_path):
    from backend.data.repositories.order_repository import OrderRepository
    path = str(tmp_path / "old.db")
    OrderRepository(db_path=path)
    conn = sqlite3.connect(path)
    conn.executescript("""
        ALTER TABLE commerce_orders DROP COLUMN create_sent;
        ALTER TABLE commerce_orders DROP COLUMN create_sent_at;
        INSERT INTO commerce_orders (order_id, fulfillment_status) VALUES ('o1', 'RECEIVED');
        CREATE TRIGGER stop BEFORE UPDATE ON commerce_orders BEGIN SELECT RAISE(ABORT, 'interrupted'); END;
    """)
    conn.close()
    with pytest.raises(sqlite3.DatabaseError):
        OrderRepository(db_path=path)
    conn = sqlite3.connect(path)
    conn.execute("DROP TRIGGER stop")
    conn.commit()
    conn.close()

    assert OrderRepository(db_path=path).get_order("o1").create_sent is True


@pytest.mark.parametrize("status, refunded_in", [("partially_refunded", None), ("paid", "MXN")])
def test_retrying_failed_orders_never_sends_a_held_one(commerce, client, monkeypatch, status, refunded_in):
    from backend.commerce import fulfillment
    from backend.dropship.performance import product_sales
    sent = []
    monkeypatch.setattr(fulfillment, "_place_one_order",
                        lambda order: sent.append(order.order_id) or {"status": "placed"})
    _priced(monkeypatch)
    assert _shopify(client, 7003, financial_status=status).status_code == 200
    if refunded_in:  # a refund whose size is unknown holds an order already waiting to be sent
        body = json.dumps({"id": 1, "order_id": 7003, "transactions": [
            {"id": 2, "kind": "refund", "status": "success", "amount": "900.00", "currency": refunded_in}]}).encode()
        assert client.post("/webhooks/shopify", content=body, headers={
            "X-Shopify-Hmac-Sha256": _shopify_signature(body, "shpss_test_secret"),
            "X-Shopify-Topic": "refunds/create"}).status_code == 200
    assert commerce.get_order("7003").fulfillment_status == "FAILED"

    fulfillment.retry_failed_orders(max_attempts=100)

    assert sent == []
    assert product_sales("jade-roller", 0.0) == (0, 0.0)
