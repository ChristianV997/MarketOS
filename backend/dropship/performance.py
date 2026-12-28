"""backend.dropship.performance — real results for dropship campaigns.

The campaign ranking (boost winners, kill losers) is only as good as the
numbers it reads. This module collects them from the two places that know
the truth, and writes them to the campaign metric log as increments:

* spend, clicks, impressions: the ad platform's own lifetime totals per
  campaign (Meta insights, TikTok reports). Lifetime figures are turned into
  increments by campaign_metrics.record_lifetime_totals, so a second pull
  never counts the same spend again.
* sales and revenue: paid orders for the product's store page since the
  launch, from the order database. Refunded orders don't count.

Nothing is invented: when a platform isn't live or its report fails, that
campaign's spend is simply not updated this round (no placeholder figures,
no budget-based estimates, no simulated ROAS).

When one product runs several live campaigns, its sales are shared out by
each campaign's share of the product's spend (there is no per-campaign
tracking on orders yet). One campaign per product, as in the first
supervised test, gives exact attribution.
"""
from __future__ import annotations

import logging
import time
from typing import Any

_log = logging.getLogger(__name__)

# Statuses of orders the customer paid for. REFUNDED is left out on purpose.
_SALE_STATUSES = ("RECEIVED", "PLACED", "SHIPPED", "DELIVERED", "FAILED")

# Killed campaigns older than this are no longer pulled. One still running is
# pulled at any age: without fresh figures the stop-loss would kill it.
_MAX_AGE_S = 45 * 86400


def _iso_ts(value: str) -> float:
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).timestamp()
    except Exception:
        return 0.0


def live_dropship_campaigns(now: float | None = None) -> list[dict[str, Any]]:
    """Every real (non-dry-run) campaign the dropship path launched recently,
    with its product, platform, launch time and store product id."""
    from backend.dropship.launch_policy import launch_history
    now = time.time() if now is None else now
    out: list[dict[str, Any]] = []
    for launch in launch_history():
        ts = float(launch.get("ts", 0) or 0)
        if launch.get("dry_run"):
            continue
        old = now - ts > _MAX_AGE_S
        for c in launch.get("campaigns", []) or []:
            cid = str(c.get("campaign_id", "") or "")
            if not cid or cid.startswith("dry") or (old and c.get("status") == "killed"):
                continue
            out.append({"campaign_id": cid, "platform": c.get("platform", ""),
                        "account": c.get("account"), "workspace": c.get("workspace", ""),
                        "product": launch.get("product", ""),
                        "catalog_product_id": launch.get("catalog_product_id", ""),
                        "launched_ts": ts})
    return out


def _platform_totals(campaigns: list[dict]) -> dict[str, dict]:
    """campaign_id → {spend, clicks, impressions} from each live platform."""
    totals: dict[str, dict] = {}
    meta_ids = [c["campaign_id"] for c in campaigns if c["platform"] == "meta"]
    tiktok = [c for c in campaigns if c["platform"] == "tiktok"]
    if meta_ids:
        try:
            from backend.integrations import meta_ads_client
            totals.update(meta_ads_client.get_campaign_lifetime_insights(meta_ids) or {})
        except Exception as exc:
            _log.warning("dropship_meta_totals_failed error=%s", exc)
    if tiktok:
        try:
            from backend.integrations import tiktok_ads
            start = time.strftime("%Y-%m-%d", time.gmtime(min(c["launched_ts"] for c in tiktok)))
            totals.update(tiktok_ads.get_campaign_lifetime_totals(
                [c["campaign_id"] for c in tiktok], start_date=start) or {})
        except Exception as exc:
            _log.warning("dropship_tiktok_totals_failed error=%s", exc)
    return totals


def product_sales(catalog_product_id: str, since_ts: float) -> tuple[int, float]:
    """(units sold, revenue) for one store product since *since_ts*."""
    if not catalog_product_id:
        return 0, 0.0
    from backend.commerce.catalog import product_catalog
    from backend.data.repositories.order_repository import HELD_ATTEMPTS, order_repository
    from backend.risk.profit_budget import refunded_amounts
    refunded = refunded_amounts()
    sold_as: dict[tuple[str, str], str] = {}  # an order can carry the supplier's product id instead

    def catalog_id(order: Any) -> str:
        if order.product_id == catalog_product_id:
            return catalog_product_id
        key = (order.product_id, order.brand_id)
        if key not in sold_as:
            entry = product_catalog.find_sold(*key)
            sold_as[key] = entry.product_id if entry else order.product_id
        return sold_as[key]

    units, revenue = 0, 0.0
    for status in _SALE_STATUSES:
        for order in order_repository.orders_by_status(status, limit=100_000):
            if catalog_id(order) != catalog_product_id:
                continue
            if str(order.order_id).startswith(("dry", "test", "cs_test_")):
                continue
            if order.fulfillment_attempts >= HELD_ATTEMPTS:  # not sent, and maybe refunded
                continue
            if _iso_ts(order.created_at) < since_ts:
                continue
            units += int(order.qty or 1)
            revenue += max(0.0, float(order.amount or 0.0) - refunded.get(str(order.order_id), 0.0))
    return units, revenue


def _share_out(total: int, weights: list[float]) -> list[int]:
    """Split *total* whole units by *weights* (largest remainder)."""
    if not weights:
        return []
    s = sum(weights)
    if s <= 0:
        weights = [1.0] * len(weights)
        s = float(len(weights))
    raw = [total * w / s for w in weights]
    base = [int(r) for r in raw]
    left = total - sum(base)
    order = sorted(range(len(raw)), key=lambda i: raw[i] - base[i], reverse=True)
    for i in order[:left]:
        base[i] += 1
    return base


def collect_dropship_metrics(now: float | None = None) -> dict[str, Any]:
    """Pull real spend and sales for every live dropship campaign and log the
    increase since the last pull. Never raises."""
    try:
        from backend.metrics.campaign_metrics import record_lifetime_totals
        campaigns = live_dropship_campaigns(now)
        if not campaigns:
            return {"status": "skipped", "reason": "no_live_dropship_campaigns"}
        totals = _platform_totals(campaigns)

        by_product: dict[str, list[dict]] = {}
        for c in campaigns:
            by_product.setdefault(c["product"], []).append(c)

        recorded = 0
        for product, rows in by_product.items():
            since = min(r["launched_ts"] for r in rows)
            units, revenue = product_sales(rows[0].get("catalog_product_id", ""), since)
            spends = [float((totals.get(r["campaign_id"]) or {}).get("spend", 0.0) or 0.0)
                      for r in rows]
            unit_split = _share_out(units, spends)
            spend_sum = sum(spends)
            for r, spend, r_units in zip(rows, spends, unit_split):
                share = (spend / spend_sum) if spend_sum > 0 else 1.0 / len(rows)
                t = totals.get(r["campaign_id"])
                delta = record_lifetime_totals(
                    r["campaign_id"], r["platform"], product,
                    spend=t.get("spend") if t else None,
                    clicks=t.get("clicks") if t else None,
                    impressions=t.get("impressions") if t else None,
                    revenue=round(revenue * share, 2),
                    conversions=r_units,
                    account=r.get("account"),
                    workspace=r.get("workspace", ""),
                )
                if delta:
                    recorded += 1
        return {"status": "ok", "campaigns": len(campaigns), "recorded": recorded,
                "spend_read": sum(1 for c in campaigns if c["campaign_id"] in totals)}
    except Exception as exc:
        _log.warning("dropship_metrics_collect_failed error=%s", exc)
        return {"status": "error", "error": str(exc)}


__all__ = ["live_dropship_campaigns", "product_sales", "collect_dropship_metrics"]
