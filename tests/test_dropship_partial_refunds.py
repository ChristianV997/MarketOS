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


def test_a_full_refund_is_a_loss_behind_the_ad_cap(monkeypatch, tmp_path):
    from backend.commerce import catalog as catalog_module
    from backend.commerce.catalog import CatalogEntry, ProductCatalog
    from backend.data.repositories import order_repository as repo_module
    from backend.data.repositories.order_repository import CommerceOrder, OrderRepository
    from backend.risk import profit_budget

    monkeypatch.setattr("backend.core.persistence.STATE_DIR", str(tmp_path))
    repository = OrderRepository(str(tmp_path / "orders.db"))
    monkeypatch.setattr(repo_module, "order_repository", repository)
    catalog = ProductCatalog()
    catalog.register(CatalogEntry(product_id="mug", brand_id="b", title="Mug", retail_price=40.0, landed_cost=10.0))
    monkeypatch.setattr(catalog_module, "product_catalog", catalog)
    monkeypatch.setattr(profit_budget, "refunded_amounts", lambda: {})
    # A Stripe test order is no loss; another currency's amount adds no percentage fee.
    for order_id, supplier_order, currency in (("sent", "cj_1", "usd"), ("unsent", "", "usd"),
                                               ("cs_test_1", "cj_2", "usd"), ("abroad", "", "mxn")):
        repository.record_order(CommerceOrder(order_id=order_id, source="stripe", brand_id="b",
                                              product_id="mug", qty=1, amount=40.0, currency=currency,
                                              customer_id="c"))
        if supplier_order:
            repository.update_fulfillment(order_id, "PLACED", supplier_name="cj", supplier_order_id=supplier_order)
        repository.update_fulfillment(order_id, "REFUNDED")
    revenue, goods, fees, count = profit_budget._order_profit()
    assert (revenue, goods, count) == (0.0, 10.0, 0)
    assert round(fees, 2) == round(2 * (40.0 * 0.029 + 0.30) + 0.30, 2)
