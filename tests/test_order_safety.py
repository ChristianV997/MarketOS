"""What would hurt a real first sale: lost addresses, wrong cancellations, double shipping, silent failures."""
from __future__ import annotations

import hashlib
import hmac
import json
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from backend.commerce import catalog as catalog_module
from backend.commerce.catalog import STATUS_LIVE, CatalogEntry, ProductCatalog
from backend.commerce.fulfillment import poll_placed_orders, process_new_orders
from backend.data.repositories import order_repository as repo_module
from backend.data.repositories.order_repository import CommerceOrder, CustomerRecord, OrderRepository
from backend.validation import suppliers

SECRET = "whsec_test_secret"
US = {"line1": "1 Main St", "city": "Austin", "state": "TX", "postal_code": "78701", "country": "US"}
OTHER = {**US, "line1": "9 Billing Rd"}


@pytest.fixture(autouse=True)
def state(monkeypatch, tmp_path):
    from backend.monitoring import alerting, alerts
    from backend.orchestration.event_store import event_store

    monkeypatch.setattr("backend.core.persistence.STATE_DIR", str(tmp_path))
    monkeypatch.setattr(event_store, "path", str(tmp_path / "events.jsonl"))
    monkeypatch.setattr(alerts, "_ALERTS_PATH", tmp_path / "alerts.jsonl")
    for name in ("send_slack", "send_telegram"):
        monkeypatch.setattr(alerting, name, lambda message: None)
    monkeypatch.setenv("STRIPE_WEBHOOK_SECRET", SECRET)
    return tmp_path


@pytest.fixture
def repo(monkeypatch, tmp_path):
    from backend.commerce import orders
    from backend.data.repositories.roas_repository import RoasRepository

    repository = OrderRepository(str(tmp_path / "orders.db"))
    monkeypatch.setattr(repo_module, "order_repository", repository)
    monkeypatch.setattr(orders, "_roas_repo", RoasRepository(db_path=str(tmp_path / "roas.db")))
    catalog = ProductCatalog()
    monkeypatch.setattr(catalog_module, "product_catalog", catalog)
    catalog.register(CatalogEntry(product_id="roller", brand_id="b", title="Roller", retail_price=40.0,
                                  supplier="cj_dropshipping", supplier_product_id="vid_1", status=STATUS_LIVE))
    return repository


@pytest.fixture
def alerts(state):
    def read():
        path = state / "alerts.jsonl"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
    return read


@pytest.fixture
def stripe():
    from backend.api import app
    client, sent = TestClient(app), iter(range(1000))

    def send(event_type, **obj):
        body = json.dumps({"id": f"evt_{next(sent)}", "object": "event", "type": event_type,
                           "data": {"object": obj}}).encode()
        stamp = int(time.time())
        signature = hmac.new(SECRET.encode(), f"{stamp}.".encode() + body, hashlib.sha256).hexdigest()
        response = client.post("/webhooks/stripe", content=body,
                               headers={"Stripe-Signature": f"t={stamp},v1={signature}"})
        assert response.status_code == 200, response.text
        return response.json()
    return send


def checkout(**changes):
    return {"id": "cs_1", "amount_total": 4000, "currency": "usd", "payment_status": "paid", "payment_intent": "pi_1",
            "metadata": {"brand_id": "b", "product_id": "roller", "qty": "1"},
            "customer_details": {"email": "a@example.com", "name": "Ana", "address": OTHER},
            "shipping_details": {"name": "Ana", "address": US}, **changes}


def revenue(tmp_path):
    with sqlite3.connect(tmp_path / "roas.db") as connection:
        return round(connection.execute("SELECT COALESCE(SUM(total_price), 0) FROM orders").fetchone()[0], 2)


@pytest.fixture
def cj(monkeypatch):
    """A fake CJ account behind ``requests``; nothing leaves the process."""
    class CJ:
        orders: list[dict] = []
        created: list[dict] = []
        down = False
        detail = {"orderStatus": "CREATED"}
        page_cap = 100

        def reply(self, data, result=True):
            class Response:
                raise_for_status = staticmethod(lambda: None)
                json = staticmethod(lambda: {"code": 200 if result else 1600500, "result": result, "data": data})
            return Response()

        def get(self, url, params=None, **_):
            if self.down:
                raise TimeoutError("read timed out")
            if url.endswith("getOrderDetail"):
                return self.reply(self.detail)
            if url.endswith("order/list"):  # CJ documents no orderNumber filter, so it is ignored
                size = min(int(params["pageSize"]), self.page_cap)
                start = (int(params.get("pageNum", 1)) - 1) * size
                return self.reply({"total": len(self.orders), "list": self.orders[start:start + size]})
            return self.reply(None)

        def post(self, url, json=None, **_):
            if "createOrder" in url:
                self.created.append(json)
                return self.reply({"orderId": "cj_new"})
            return self.reply(None)

    fake = CJ()
    fake.orders, fake.created = [], []
    monkeypatch.setattr("requests.get", fake.get)
    monkeypatch.setattr("requests.post", fake.post)
    monkeypatch.setattr(suppliers._cj_token_manager, "access_token", lambda: "fake")
    monkeypatch.setattr(suppliers.CJDropshippingClient, "is_configured", lambda self: True)
    monkeypatch.setattr(suppliers, "_ORDERS_DRY_RUN", False)
    monkeypatch.setattr(suppliers, "_CJ_PAGE_INTERVAL_S", 0)
    monkeypatch.setenv("FULFILLMENT_LIVE", "true")
    monkeypatch.setenv("CJ_DEFAULT_LOGISTIC_NAME", "CJPacket Ordinary")
    return fake


@pytest.fixture
def paid(repo):
    repo.upsert_customer(CustomerRecord(customer_id="c", email="a@example.com", name="Ana",
                                        shipping={**US, "name": "Ana"}))
    repo.record_order(CommerceOrder(order_id="cs_1", source="stripe", brand_id="b", product_id="roller", qty=1,
                                    amount=40.0, currency="usd", customer_id="c", payment_intent_id="pi_1"))
    return repo


# ── 1. shipping address ──────────────────────────────────────────────────

@pytest.mark.parametrize("session, line1", [
    ({"collected_information": {"shipping_details": {"name": "Ana", "address": US}}, "shipping_details": None},
     "1 Main St"),
    ({"collected_information": {"shipping_details": {"name": "Ana", "address": US}},
      "shipping_details": {"address": OTHER}}, "1 Main St"),
    ({"collected_information": None}, "1 Main St"),
    ({"collected_information": {"shipping_details": None}, "shipping_details": None}, "9 Billing Rd"),
])
def test_the_address_is_found_wherever_stripe_puts_it(repo, stripe, session, line1):
    stripe("checkout.session.completed", **checkout(**session))
    shipping = repo.get_customer(repo.get_order("cs_1").customer_id).shipping
    assert (shipping["line1"], shipping["city"], shipping["country"]) == (line1, "Austin", "US")


# ── 2. a declined card is not a refund ───────────────────────────────────

def test_a_late_card_decline_does_not_cancel_a_paid_order(repo, stripe, state):
    stripe("checkout.session.completed", **checkout())
    assert stripe("payment_intent.payment_failed", id="pi_1")["ignored"] == "payment_intent.payment_failed"
    assert repo.get_order("cs_1").fulfillment_status == "RECEIVED" and revenue(state) == 40.0


# ── 3. a failed status lookup is not a failed order ──────────────────────

def test_a_status_timeout_uses_the_failure_tolerance(paid, cj, alerts):
    process_new_orders()
    cj.down = True
    for _ in range(4):
        poll_placed_orders()
        assert paid.get_order("cs_1").fulfillment_status == "PLACED"
    cj.down = False
    poll_placed_orders()
    assert paid.get_order("cs_1").poll_failures == 0 and alerts() == []
    cj.down = True
    for _ in range(5):
        poll_placed_orders()
    assert paid.get_order("cs_1").fulfillment_status == "FAILED"
    assert [alert["key"] for alert in alerts()] == ["paid_order_failed:cs_1"]


def test_an_error_reply_to_a_status_lookup_counts_as_a_failure(paid, cj):
    process_new_orders()
    cj.detail = None
    poll_placed_orders()
    assert paid.get_order("cs_1").poll_failures == 1 and paid.get_order("cs_1").fulfillment_status == "PLACED"


# ── 5. never two shipments for one order ─────────────────────────────────

def test_another_customers_order_is_not_taken_for_this_one(paid, cj):
    cj.orders = [{"orderId": "cj_other", "orderNum": "cs_other"}]
    process_new_orders()
    assert [order["orderNumber"] for order in cj.created] == ["cs_1"]
    assert paid.get_order("cs_1").supplier_order_id == "cj_new"


@pytest.mark.parametrize("page_cap", [100, 10])
def test_the_existing_order_is_found_past_the_first_page(paid, cj, page_cap):
    cj.page_cap = page_cap
    cj.orders = [{"orderId": f"cj_{n}", "orderNum": f"cs_other_{n}"} for n in range(120)]
    cj.orders.append({"orderId": "cj_mine", "orderNum": "cs_1"})
    process_new_orders()
    assert cj.created == [] and paid.get_order("cs_1").supplier_order_id == "cj_mine"


def test_nothing_is_created_while_the_duplicate_check_fails_and_it_is_tried_again(paid, cj, alerts):
    cj.down = True
    for _ in range(4):
        assert process_new_orders()["results"][0]["status"] == "retry"
    assert cj.created == [] and paid.get_order("cs_1").fulfillment_status == "RECEIVED"
    assert [alert["key"] for alert in alerts()] == ["paid_order_waiting:cs_1"]  # once, after repeated failures
    cj.down = False
    process_new_orders()
    assert len(cj.created) == 1 and paid.get_order("cs_1").fulfillment_status == "PLACED"


@pytest.mark.parametrize("data", [None, {"total": 1, "list": [{"orderId": "cj_unnumbered"}]}])
def test_an_unreadable_order_list_is_not_an_empty_one(paid, cj, monkeypatch, data):
    monkeypatch.setattr("requests.get", lambda *a, **k: cj.reply(data, result=False))
    assert process_new_orders()["results"][0]["status"] == "retry" and cj.created == []


# ── 6. a paid order that failed is announced ─────────────────────────────

def test_every_failed_paid_order_raises_an_alert_and_is_not_retried(paid, cj, alerts, monkeypatch):
    monkeypatch.setattr(suppliers.CJDropshippingClient, "_live_place_order",
                        lambda self, order: {"status": "error", "error": "missing_required_fields:products.vid"})
    process_new_orders()
    process_new_orders()
    (alert,) = alerts()
    assert alert["level"] == "error" and alert["order_id"] == "cs_1" and "products.vid" in alert["message"]
    assert paid.get_order("cs_1").fulfillment_attempts == 1


def test_an_order_without_a_supplier_raises_an_alert(paid, cj, alerts, monkeypatch):
    monkeypatch.setattr("backend.commerce.fulfillment.route_order", lambda order: None)
    process_new_orders()
    assert [alert["key"] for alert in alerts()] == ["paid_order_failed:cs_1"]


def test_an_order_cancelled_by_the_supplier_raises_an_alert(paid, cj, alerts):
    process_new_orders()
    cj.detail = {"orderStatus": "CANCELLED"}
    poll_placed_orders()
    assert [alert["key"] for alert in alerts()] == ["paid_order_failed:cs_1"]


# ── 7. refunds ───────────────────────────────────────────────────────────

def refund(stripe, cents, **changes):
    return stripe("charge.refunded", **{"id": "ch_1", "payment_intent": "pi_1", "amount": 4000,
                                        "amount_refunded": cents, "refunded": cents == 4000, **changes})


def test_refunding_a_placed_order_asks_for_a_cancellation_by_hand(paid, stripe, cj, alerts):
    process_new_orders()
    calls = len(cj.created)
    refund(stripe, 4000)
    (alert,) = alerts()
    assert alert["key"] == "cancel_at_supplier:cs_1" and "cj_new" in alert["message"] and "by hand" in alert["message"]
    assert len(cj.created) == calls


def test_a_refund_while_the_order_is_being_placed_is_noticed(paid, stripe, cj, alerts, monkeypatch):
    place = suppliers.CJDropshippingClient._live_place_order

    def refunded_meanwhile(self, order):
        result = place(self, order)
        refund(stripe, 4000)
        return result

    monkeypatch.setattr(suppliers.CJDropshippingClient, "_live_place_order", refunded_meanwhile)
    process_new_orders()
    assert paid.get_order("cs_1").fulfillment_status == "REFUNDED"
    assert [alert["key"] for alert in alerts()] == ["cancel_at_supplier:cs_1"] and "cj_new" in alerts()[0]["message"]




def test_the_kill_switch_holds_supplier_orders_and_releases_them(paid, cj, monkeypatch):
    monkeypatch.setenv("MARKETOS_KILL_SWITCH", "1")
    summary = process_new_orders()
    assert [r["status"] for r in summary["results"]] == ["retry"]
    assert "kill_switch" in summary["results"][0]["error"]
    assert not cj.created
    order = paid.orders_by_status("RECEIVED")[0]

    monkeypatch.delenv("MARKETOS_KILL_SWITCH")
    process_new_orders()
    assert len(cj.created) == 1
    assert paid.get_order(order.order_id).fulfillment_status == "PLACED"


def test_a_real_supplier_order_is_recorded_even_if_fulfillment_is_not_marked_live(paid, cj, monkeypatch):
    monkeypatch.setenv("FULFILLMENT_LIVE", "false")
    process_new_orders()
    process_new_orders()
    assert len(cj.created) == 1
    assert paid.get_order("cs_1").fulfillment_status == "PLACED"


def test_a_failed_revenue_write_at_intake_is_repaired_by_the_next_run(paid, cj, state, monkeypatch):
    from backend.commerce import orders

    write = orders._mirror_to_attribution

    def broken(order, customer_id):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(orders, "_mirror_to_attribution", broken)
    orders.ingest_order("stripe", {"order_id": "cs_2", "product_id": "roller", "brand_id": "b", "amount": 40.0})
    assert not paid.get_order("cs_2").side_effects_done

    monkeypatch.setattr(orders, "_mirror_to_attribution", write)
    monkeypatch.setattr(orders, "_REPAIR_AFTER_S", 0)
    process_new_orders()
    assert paid.get_order("cs_2").side_effects_done
    with sqlite3.connect(orders._get_roas_repo().db_path) as ledger:
        assert ledger.execute("SELECT total_price FROM orders WHERE id = 'cs_2'").fetchall() == [(40.0,)]


def test_a_paid_order_placed_with_a_dry_run_id_raises_an_alert(paid, cj, alerts, monkeypatch):
    monkeypatch.setattr(suppliers, "_ORDERS_DRY_RUN", True)
    process_new_orders()
    assert not cj.created
    (alert,) = alerts()
    assert alert["key"] == "paid_order_not_sent:cs_1" and "Nothing was sent" in alert["message"]
