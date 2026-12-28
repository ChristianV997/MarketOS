"""A partial refund comes off the revenue the ad cap and campaign results are built on."""
from __future__ import annotations

from datetime import datetime, timezone

from backend.commerce import orders as orders_module
from backend.commerce.catalog import product_catalog
from backend.data.repositories import order_repository as repo_module
from backend.data.repositories.order_repository import CommerceOrder, OrderRepository
from backend.data.repositories.roas_repository import Order as RoasOrder, RoasRepository
from backend.dropship.performance import product_sales
from backend.risk.profit_budget import _order_profit


def test_a_partial_refund_reduces_profit_revenue_and_campaign_sales(monkeypatch, tmp_path):
    repository = OrderRepository(str(tmp_path / "orders.db"))
    ledger = RoasRepository(db_path=str(tmp_path / "roas.db"))
    monkeypatch.setattr(repo_module, "order_repository", repository)
    monkeypatch.setattr(orders_module, "_roas_repo", ledger)
    monkeypatch.setattr(product_catalog, "get",
                        lambda pid: type("Entry", (), {"landed_cost": 10.0})())
    repository.record_order(CommerceOrder(order_id="cs_1", source="stripe", brand_id="b", product_id="p",
                                          qty=1, amount=40.0, currency="usd", customer_id="c"))
    repository.update_fulfillment("cs_1", "PLACED")
    ledger.ingest_orders([RoasOrder(id="refund_cs_1", customer_id="c", product_id="p",
                                    created_at=datetime.now(timezone.utc), total_price=-15.0,
                                    source="stripe", platform="organic")])

    assert _order_profit()[0] == 25.0
    assert product_sales("p", 0.0) == (1, 25.0)
