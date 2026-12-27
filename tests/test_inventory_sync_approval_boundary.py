"""Offline regression coverage for inventory proposals and the dispatch boundary."""
from datetime import datetime, timezone
from types import SimpleNamespace

import pytest

from backend.commerce import catalog, inventory_sync, storefront


@pytest.fixture
def listing(monkeypatch):
    entry = SimpleNamespace(
        product_id="listing-1", title="Item", supplier="supplier-a",
        supplier_product_id="sku-1", landed_cost=6.0, retail_price=19.99,
        status=catalog.STATUS_LIVE, stock_ok=True,
    )
    monkeypatch.setattr(
        catalog, "product_catalog",
        SimpleNamespace(for_brand=lambda *args, **kwargs: [entry]),
    )
    monkeypatch.setattr(storefront, "get_storefront", lambda *args: pytest.fail("storefront dispatch"))
    monkeypatch.setattr(
        "backend.validation.suppliers.quote_all",
        lambda *args: pytest.fail("provider fetch"),
    )
    monkeypatch.delenv("INVENTORY_SYNC_QUOTES_LIVE", raising=False)
    monkeypatch.delenv("INVENTORY_SYNC_LIVE", raising=False)
    journal = []
    monkeypatch.setattr(inventory_sync, "_journal", lambda *args: journal.append(args))
    return SimpleNamespace(brand_id="brand-1"), entry, journal


def offer(**overrides):
    return {
        "supplier_id": "supplier-a", "product_id": "sku-1", "title": "Item",
        "inventory_units": 10, "unit_cost": 5, "shipping_cost": 3,
        "currency": "USD", **overrides,
    }


@pytest.mark.parametrize("live_requested", [False, True])
def test_exact_stockout_remains_a_shadow_proposal(listing, monkeypatch, live_requested):
    brand, entry, journal = listing
    monkeypatch.setenv("INVENTORY_SYNC_LIVE", str(live_requested).lower())
    monkeypatch.setenv("STORE_DRY_RUN", "false")
    result = inventory_sync.reconcile_brand(brand, offers=[offer(inventory_units=0)])
    action = result["actions"][0]
    assert action["action"] == "pause_stockout"
    assert action["reason"] == "zero_inventory_units"
    assert action["provenance"]["supplier_product_id"] == "sku-1"
    assert result["live_requested"] is live_requested
    assert result["live"] is False
    assert action.get("applied", False) is False
    if live_requested:
        assert action["apply_blocked_reason"] == "live_approval_unavailable"
    assert (entry.status, entry.stock_ok) == (catalog.STATUS_LIVE, True)
    assert journal == [("brand-1", result["actions"], False)]


@pytest.mark.parametrize("failure", [False, True])
def test_missing_or_failed_quote_is_not_stockout(listing, monkeypatch, failure):
    brand, entry, _ = listing
    monkeypatch.setenv("INVENTORY_SYNC_LIVE", "true")
    monkeypatch.setenv("INVENTORY_SYNC_QUOTES_LIVE", "true")

    def requote(*args, **kwargs):
        if failure:
            raise RuntimeError("fixture unavailable")
        return None

    monkeypatch.setattr(inventory_sync, "_requote", requote)
    result = inventory_sync.reconcile_brand(brand)
    assert result["actions"] == [{
        "action": "skip_unavailable", "product_id": "listing-1",
        "reason": "no_supplier_quote", "applied": False,
    }]
    assert result["live"] is False
    assert entry.status == catalog.STATUS_LIVE


@pytest.mark.parametrize("overrides", [
    {"product_id": "sku-2", "inventory_units": 0},
    {"product_id": "sku-2", "unit_cost": 9},
    {"supplier_id": "supplier-b", "inventory_units": 0},
    {"supplier_product_id": "sku-2", "inventory_units": 0},
])
def test_other_or_ambiguous_sku_cannot_propose(listing, monkeypatch, overrides):
    brand, entry, _ = listing
    monkeypatch.setenv("INVENTORY_SYNC_LIVE", "true")
    result = inventory_sync.reconcile_brand(brand, offers=[offer(**overrides)])
    assert result["actions"][0]["action"] == "skip_unavailable"
    assert result["live"] is False
    assert entry.retail_price == 19.99


def test_unbound_listing_cannot_use_title_as_sku(listing, monkeypatch):
    brand, entry, _ = listing
    entry.supplier_product_id = ""
    monkeypatch.setenv("INVENTORY_SYNC_LIVE", "true")
    result = inventory_sync.reconcile_brand(brand, offers=[offer(inventory_units=0)])
    assert result["actions"][0]["action"] == "skip_unavailable"
    assert result["live"] is False


@pytest.mark.parametrize("verified", [False, True])
def test_exact_reprice_remains_a_proposal(listing, monkeypatch, verified):
    brand, entry, _ = listing
    monkeypatch.setenv("INVENTORY_SYNC_LIVE", "true")
    quote = offer()
    if verified:
        quote["quality"] = {
            "provenance": "live", "attribution": "attributed",
            "completeness": "complete", "source_ref": "fixture-source",
            "observed_at": datetime.now(timezone.utc),
        }
    result = inventory_sync.reconcile_brand(brand, offers=[quote])
    action = result["actions"][0]
    assert action["action"] == "reprice"
    assert action["applied"] is False
    assert action["apply_blocked_reason"] == (
        "approval_and_workspace_required" if verified else "unverified_supplier_observation"
    )
    assert result["live"] is False
    assert entry.retail_price == 19.99
