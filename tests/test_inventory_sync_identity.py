"""Offline identity and dispatch regressions for inventory reconciliation."""

from types import SimpleNamespace

import pytest

from backend.commerce import catalog, inventory_sync, storefront


@pytest.fixture
def setup_sync(monkeypatch):
    entry = catalog.CatalogEntry(
        product_id="catalog-slug", brand_id="brand", title="Lamp", retail_price=30,
        supplier="supplier-a", supplier_product_id="sku-1", landed_cost=10,
        status=catalog.STATUS_LIVE,
    )
    monkeypatch.setattr(catalog.product_catalog, "for_brand", lambda *args, **kwargs: [entry])
    monkeypatch.setattr(inventory_sync, "_journal", lambda *args: None)
    monkeypatch.setattr(storefront, "get_storefront", lambda *args: pytest.fail("unexpected storefront access"))
    monkeypatch.setenv("INVENTORY_SYNC_LIVE", "true")
    monkeypatch.delenv("INVENTORY_SYNC_QUOTES_LIVE", raising=False)
    return entry, SimpleNamespace(brand_id="brand")


def quote(**fields):
    return {"supplier": "supplier-a", "product_id": "sku-1", **fields}


@pytest.mark.parametrize("offers", [
    [quote(product_id="sku-2", stock_ok=False, title="Lamp")],
    [quote(supplier="supplier-b", stock_ok=False)],
    [{"supplier": "supplier-a", "stock_ok": False, "title": "Lamp"}],
    {"catalog-slug": {"stock_ok": False}},
    [quote(supplier_product_id="sku-2", stock_ok=False)],
    [None],
    [quote(product_id=1, stock_ok=False)],
])
def test_missing_or_mismatched_identity_never_pauses(setup_sync, offers):
    entry, brand = setup_sync
    assert inventory_sync._requote(entry, offers) is None
    result = inventory_sync.reconcile_brand(brand, offers)
    assert result["actions"] == [{"action": "skip_unavailable", "product_id": "catalog-slug",
                                  "reason": "no_supplier_quote", "applied": False}]
    assert not result["live"]


@pytest.mark.parametrize("supplier,sku", [("", "sku-1"), ("supplier-a", ""), (" ", "sku-1")])
def test_unbound_entry_never_pauses(setup_sync, supplier, sku):
    entry, brand = setup_sync
    entry.supplier, entry.supplier_product_id = supplier, sku
    assert inventory_sync._requote(entry, [quote(stock_ok=False)]) is None
    assert inventory_sync.reconcile_brand(brand, [quote(stock_ok=False)])["actions"][0]["action"] == "skip_unavailable"


@pytest.mark.parametrize("fields", [
    {}, {"inventory_units": None}, {"inventory_units": -1},
    {"inventory_units": 0.5}, {"inventory_units": False},
    {"inventory_units": float("nan")}, {"stock_ok": "false"},
    {"stock_ok": False, "in_stock": True}, {"stock_ok": True, "inventory_units": 0},
    {"stock_ok": False, "inventory_units": 3},
])
def test_unknown_invalid_or_conflicting_stock_never_pauses(setup_sync, fields):
    _, brand = setup_sync
    observed = quote(**fields)
    assert not inventory_sync._is_out_of_stock(observed)[0]
    action = inventory_sync.reconcile_brand(brand, [observed])["actions"][0]
    assert action["action"].startswith("skip_")
    assert not action["applied"]


@pytest.mark.parametrize("fields,reason", [
    ({"stock_ok": False}, "supplier_out_of_stock"),
    ({"in_stock": False}, "supplier_out_of_stock"),
    ({"inventory_units": 0}, "zero_inventory_units"),
])
def test_exact_stockout_is_proposed_but_live_dispatch_requires_approval(setup_sync, fields, reason):
    entry, brand = setup_sync
    offers = {"catalog-slug": [quote(product_id="sku-2", stock_ok=False), quote(**fields)]}
    assert inventory_sync._requote(entry, offers) == quote(**fields)
    result = inventory_sync.reconcile_brand(brand, offers)
    action = result["actions"][0]
    assert action["action"] == "pause_stockout"
    assert action["reason"] == reason
    assert action["apply_blocked_reason"] == "live_approval_unavailable"
    assert not action["applied"] and not result["live"]


def test_missing_and_disagreeing_observations_never_pause(setup_sync, monkeypatch):
    _, brand = setup_sync
    assert inventory_sync._is_out_of_stock(None) == (False, "")
    assert inventory_sync.reconcile_brand(brand)["actions"][0]["reason"] == "supplier_quote_fetch_disabled"
    for offers in ([quote(stock_ok=False), quote(stock_ok=True)],
                   [quote(stock_ok=True), quote(stock_ok=False)]):
        action = inventory_sync.reconcile_brand(brand, offers)["actions"][0]
        assert action["action"] == "skip_unavailable"
        assert action["reason"] == "conflicting_observations"
    monkeypatch.setattr(inventory_sync, "_requote", lambda *args, **kwargs: quote(product_id="sku-2", stock_ok=False))
    assert inventory_sync.reconcile_brand(brand, [quote()])["actions"][0]["action"] == "skip_unavailable"


def test_exact_available_quote_remains_a_reprice_proposal(setup_sync):
    _, brand = setup_sync
    observed = {"supplier_id": "supplier-a", "supplier_product_id": "sku-1",
                "inventory_units": 5, "landed_cost": 15, "currency": "USD"}
    result = inventory_sync.reconcile_brand(brand, [observed])
    action = result["actions"][0]
    assert action["action"] == "reprice"
    assert action["apply_blocked_reason"] == "unverified_supplier_observation"
    assert not action["applied"] and not result["live"]


@pytest.mark.parametrize("observed_at", ["2000-01-01T00:00:00+00:00", "invalid", "2999-01-01T00:00:00+00:00"])
def test_untrusted_stockout_time_skips(setup_sync, observed_at):
    _, brand = setup_sync
    action = inventory_sync.reconcile_brand(
        brand, [quote(stock_ok=False, quality={"observed_at": observed_at})]
    )["actions"][0]
    assert action["action"] == "skip_stale"
    assert not action["applied"]
