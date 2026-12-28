"""backend.commerce.catalog — per-brand product catalog.

The catalog is the single source of truth for what each brand currently
sells: retail price, supplier binding, landed cost, live/paused status and
stock health. The storefront layer renders from it; the inventory
reconciler updates it; order ingestion joins against it.

Persistence: state/catalog.json, shared with other processes (shared_registry).
"""
from __future__ import annotations

import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone

from backend.commerce.shared_registry import SharedRegistry

_log = logging.getLogger(__name__)

_CATALOG_FILE = "catalog.json"

STATUS_DRAFT = "draft"
STATUS_LIVE = "live"
STATUS_PAUSED = "paused"
_VALID_STATUSES = {STATUS_DRAFT, STATUS_LIVE, STATUS_PAUSED}


def product_slug(name: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug[:60] or "product"


@dataclass
class CatalogEntry:
    product_id: str            # slug, unique within the catalog
    brand_id: str
    title: str
    retail_price: float
    supplier: str = ""         # supplier name (matches SupplierQuote.supplier)
    supplier_product_id: str = ""
    landed_cost: float = 0.0
    status: str = STATUS_DRAFT
    stock_ok: bool = True
    page_url: str = ""
    description_html: str = ""
    bullets: list = field(default_factory=list)
    external_id: str = ""      # storefront backend's own product id (e.g. the
                               # numeric Shopify product id) when it differs
                               # from our slug — empty for the landing binding.
    created_at: str = ""
    updated_at: str = ""

    def __post_init__(self):
        now = datetime.now(timezone.utc).isoformat()
        if not self.created_at:
            self.created_at = now
        if not self.updated_at:
            self.updated_at = now


class ProductCatalog(SharedRegistry):
    """Thread-safe catalog keyed by product_id, persisted across restarts and shared across processes."""

    _FILE = _CATALOG_FILE
    _ROW_IDS = {"entries": "product_id"}

    def __init__(self) -> None:
        super().__init__()
        self._entries: dict[str, CatalogEntry] = {}

    def register(self, entry: CatalogEntry) -> CatalogEntry:
        def change() -> CatalogEntry:
            self._entries[entry.product_id] = entry
            return entry

        return self._change(change)

    def get(self, product_id: str) -> CatalogEntry | None:
        self._refresh()
        with self._lock:
            return self._entries.get(product_id)

    def find_sold(self, product_id: str, brand_id: str = "") -> CatalogEntry | None:
        """The entry a sold product id belongs to, for reporting. Products MarketOS creates in
        Shopify carry the supplier's product id as their SKU, so that is tried too. None when
        several entries share it and *brand_id* doesn't settle which.

        Fulfilment uses get() on purpose: a match there would send supplier orders."""
        entry = self.get(product_id)
        if entry or not product_id:
            return entry
        with self._lock:
            matches = [e for e in self._entries.values() if e.supplier_product_id == product_id]
        if len(matches) > 1:
            matches = [e for e in matches if e.brand_id == brand_id]
        return matches[0] if len(matches) == 1 else None

    def update(self, product_id: str, **fields) -> CatalogEntry | None:
        """Update mutable fields; returns the updated entry or None."""
        def change() -> CatalogEntry | None:
            entry = self._entries.get(product_id)
            if entry is None:
                return None
            for key, value in fields.items():
                if key == "status" and value not in _VALID_STATUSES:
                    continue
                if hasattr(entry, key) and key not in ("product_id", "created_at"):
                    setattr(entry, key, value)
            entry.updated_at = datetime.now(timezone.utc).isoformat()
            return entry

        return self._change(change)

    def for_brand(self, brand_id: str, status: str | None = None) -> list[CatalogEntry]:
        self._refresh()
        with self._lock:
            entries = [e for e in self._entries.values() if e.brand_id == brand_id]
        if status:
            entries = [e for e in entries if e.status == status]
        return sorted(entries, key=lambda e: e.created_at)

    def all(self) -> list[CatalogEntry]:
        self._refresh()
        with self._lock:
            return list(self._entries.values())

    # ── persistence ─────────────────────────────────────────────────────

    def snapshot(self) -> dict:
        with self._lock:
            return {"entries": [asdict(e) for e in self._entries.values()]}

    def restore(self, data: dict) -> None:
        with self._lock:
            self._entries = {
                row["product_id"]: CatalogEntry(**row)
                for row in data.get("entries", [])
                if row.get("product_id")
            }

    def reset(self) -> None:
        """Test helper — clear the catalog."""
        with self._lock:
            self._entries.clear()


product_catalog = ProductCatalog()


_log.info("product_catalog_loaded entries=%d", len(product_catalog.all()))
