"""A test-mode order is not a sale: it can't raise the ad cap or be bought for real."""
from backend.dropship import performance
from backend.validation.suppliers import build_cj_order_payload


def _order(order_id):
    return {"order_id": order_id, "qty": 1, "customer_name": "A", "shipping": {}}


def test_test_mode_orders_are_always_supplier_sandbox_orders(monkeypatch):
    monkeypatch.setenv("CJ_ORDER_SANDBOX", "false")
    for order_id, sandbox in (("test_1001", 1), ("cs_test_abc", 1), ("1001", 0)):
        payload, _ = build_cj_order_payload(_order(order_id), vid="v1", logistic_name="x",
                                            from_country="CN")
        assert payload["isSandbox"] == sandbox, order_id


def test_test_mode_orders_are_not_product_sales(monkeypatch, tmp_path):
    from backend.data.repositories import order_repository as repo_module

    repo = repo_module.OrderRepository(str(tmp_path / "orders.db"))
    monkeypatch.setattr(repo_module, "order_repository", repo)
    for order_id in ("test_1001", "cs_test_abc", "cs_live_1"):
        repo.record_order(repo_module.CommerceOrder(
            order_id=order_id, source="shopify", brand_id="b", product_id="p", qty=1,
            amount=40.0, currency="usd", customer_id="c"))
        repo.update_fulfillment(order_id, "PLACED")
    assert performance.product_sales("p", 0) == (1, 40.0)


def test_a_shopify_test_order_is_stored_as_one(monkeypatch):
    import base64, hashlib, hmac, json
    from fastapi.testclient import TestClient

    import backend.commerce.orders as orders
    from backend.api import app
    from backend.data.repositories import order_repository as repo_module

    monkeypatch.setenv("SHOPIFY_WEBHOOK_SECRET", "s3cret")
    seen = []
    monkeypatch.setattr(orders, "ingest_order", lambda source, payload: seen.append(payload) or {"status": "ok"})
    monkeypatch.setattr(repo_module.order_repository, "event_already_seen", lambda key: False)
    monkeypatch.setattr(repo_module.order_repository, "mark_event_seen", lambda key, source="": None)
    client = TestClient(app)
    for order in ({"id": 1, "test": True}, {"id": 2}):
        body = json.dumps({**order, "financial_status": "paid", "total_price": "10.00",
                           "line_items": [{"sku": "p"}]}).encode()
        signature = base64.b64encode(hmac.new(b"s3cret", body, hashlib.sha256).digest()).decode()
        response = client.post("/webhooks/shopify", content=body,
                               headers={"X-Shopify-Hmac-Sha256": signature, "X-Shopify-Topic": "orders/create"})
        assert response.status_code == 200
    assert [p["order_id"] for p in seen] == ["test_1", "2"]
