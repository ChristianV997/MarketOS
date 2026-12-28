"""backend.risk.profit_budget — the daily ad-spend cap for real money.

Rule (set by the owner, Dec 2026):

* The cap starts at a fixed base of $10/day (DROPSHIP_BASE_DAILY_CAP).
* It only grows with realised profit: daily cap = max(base, 15% of
  realised net profit to date) (DROPSHIP_PROFIT_BUDGET_SHARE).

"Realised net profit" is deliberately conservative, so the cap can never
grow on numbers that are not real money:

  revenue      order amounts, less partial refunds, of orders that reached the supplier
               (PLACED, SHIPPED, DELIVERED); refunded, failed and
               not-yet-fulfilled orders count for nothing
  - refunds    a fully refunded order is a loss: its payment fees, and its
               goods if it had reached the supplier
  - goods      catalog landed cost x qty for those orders
  - fees       payment fees (MARGIN_PAYMENT_FEE_PCT / _FIXED)
  - ad spend   real (non-dry-run) ad spend: the sum of the campaign
               metric log, whose rows are increments (platform lifetime
               totals are turned into increments before they are logged)

Test orders and orders not known to be in USD count for nothing (no FX here).
Any error while computing profit, a damaged metric log included, yields 0,
so the cap falls back to the base, never above it. This module only reads;
the gate applies the cap.
"""
from __future__ import annotations

import logging
import math
import os
from typing import Any

_log = logging.getLogger(__name__)

_COUNTED_STATUSES = ("PLACED", "SHIPPED", "DELIVERED")

# The cap, ad spend and catalog costs are all in this currency.
_BASE_CURRENCY = "USD"
_NOT_REAL_ORDER_IDS = ("dry", "test", "cs_test_")  # cs_test_: Stripe test mode


def base_daily_cap() -> float:
    try:
        return max(0.0, float(os.getenv("DROPSHIP_BASE_DAILY_CAP", "10")))
    except ValueError:
        return 10.0


def profit_share() -> float:
    try:
        share = float(os.getenv("DROPSHIP_PROFIT_BUDGET_SHARE", "0.15"))
    except ValueError:
        share = 0.15
    return min(max(share, 0.0), 1.0)


def refunded_amounts() -> dict[str, float]:
    """order_id -> money already returned, from the refund entries in the revenue
    ledger. A partly refunded order keeps its full amount and stays open, so
    revenue has to take the refund off."""
    import contextlib
    import sqlite3

    from backend.commerce.orders import _get_roas_repo
    with contextlib.closing(sqlite3.connect(_get_roas_repo().db_path)) as conn:
        rows = conn.execute("SELECT id, total_price FROM orders "
                            "WHERE substr(id, 1, 7) = 'refund_' AND total_price < 0").fetchall()
    return {str(row[0])[7:]: -float(row[1]) for row in rows}


def _order_profit() -> tuple[float, float, float, int]:
    """(revenue, goods_cost, fees, order_count) for counted orders."""
    from backend.data.repositories.order_repository import order_repository
    from backend.commerce.catalog import product_catalog
    fee_pct = float(os.getenv("MARGIN_PAYMENT_FEE_PCT", "0.029"))
    fee_fixed = float(os.getenv("MARGIN_PAYMENT_FEE_FIXED", "0.30"))
    revenue = goods = fees = 0.0
    count = 0
    refunded = refunded_amounts()
    for status in _COUNTED_STATUSES:
        for order in order_repository.orders_by_status(status, limit=100_000):
            if (str(order.order_id).lower().startswith(_NOT_REAL_ORDER_IDS)
                    or str(order.currency or "").strip().upper() != _BASE_CURRENCY):
                continue
            entry = product_catalog.get(order.product_id)
            landed = float(getattr(entry, "landed_cost", 0.0) or 0.0) if entry else 0.0
            if landed <= 0:
                # Unknown cost: count the order as zero profit, never as pure profit.
                continue
            paid = float(order.amount or 0.0)
            amount = max(0.0, paid - float(order.tax or 0.0) - refunded.get(str(order.order_id), 0.0))
            # A refund of unknown size may be all of it: no revenue, but the goods and fee stay.
            if order.source == "shopify" and order_repository.shopify_refunds(
                    str(order.order_id), order.currency)[1]:
                amount = 0.0
            revenue += amount
            goods += landed * int(order.qty or 1)
            fees += paid * fee_pct + fee_fixed
            count += 1
    # The processor keeps its fee on a refund, and goods already ordered were paid for.
    for order in order_repository.orders_by_status("REFUNDED", limit=100_000):
        if str(order.order_id).lower().startswith(_NOT_REAL_ORDER_IDS):
            continue
        # A percentage of another currency's amount can't be added to USD.
        usd = str(order.currency or "").strip().upper() == _BASE_CURRENCY
        fees += (float(order.amount or 0.0) * fee_pct if usd else 0.0) + fee_fixed
        supplier_order = str(order.supplier_order_id or "")
        if supplier_order and not supplier_order.startswith("dry"):
            entry = product_catalog.get(order.product_id)
            goods += float(getattr(entry, "landed_cost", 0.0) or 0.0) * int(order.qty or 1)
    return revenue, goods, fees, count


def _real_ad_spend() -> float:
    """Real ad spend to date: every row of the metric log is an increment,
    so the total is their sum (dry-run campaigns left out).

    Raises SpendEvidenceUnavailable when spend can't be proven: no log or an
    unreadable one, cursor state that can't be read, a real dropship campaign
    whose spend was never read or still has a write pending, or a running one
    whose latest reading is older than DROPSHIP_SPEND_MAX_AGE_S (default 3h).
    Unknown spend is not zero spend, so the cap then stays at its base."""
    from backend.metrics.campaign_metrics import _read_rows, spend_coverage
    from backend.dropship.launch_policy import real_campaigns
    max_age = float(os.getenv("DROPSHIP_SPEND_MAX_AGE_S", "10800"))
    spend_coverage(real_campaigns(), max_age_s=max_age)
    total = 0.0
    for row in _read_rows(0.0, strict=True):
        cid = str(row.get("campaign_id", "") or "")
        if cid.startswith("dry"):
            continue
        spend = float(row["spend_usd"])
        if not math.isfinite(spend):
            raise ValueError("metric_log_spend_not_finite")
        total += spend
    return max(0.0, total)


def realized_profit() -> dict[str, Any]:
    """Breakdown of realised net profit to date. Never raises."""
    try:
        revenue, goods, fees, count = _order_profit()
        ad_spend = _real_ad_spend()
        profit = revenue - goods - fees - ad_spend
        return {"revenue": round(revenue, 2), "goods_cost": round(goods, 2),
                "fees": round(fees, 2), "ad_spend": round(ad_spend, 2),
                "orders": count, "net_profit": round(profit, 2), "error": ""}
    except Exception as exc:
        # Only the exception's type leaves this function: its message can
        # carry paths or connection details and this reaches API responses.
        _log.warning("profit_budget_profit_unavailable error_type=%s", type(exc).__name__)
        return {"revenue": 0.0, "goods_cost": 0.0, "fees": 0.0, "ad_spend": 0.0,
                "orders": 0, "net_profit": 0.0, "error": "profit_unavailable",
                "error_type": type(exc).__name__}


def daily_cap(net_profit: float | None = None) -> float:
    """Today's ad-spend cap in USD: max(base, share x realised net profit)."""
    if net_profit is None:
        net_profit = realized_profit()["net_profit"]
    return round(max(base_daily_cap(), profit_share() * max(0.0, float(net_profit))), 2)


def budget_status() -> dict[str, Any]:
    profit = realized_profit()
    return {
        "base_daily_cap": base_daily_cap(),
        "profit_share": profit_share(),
        "daily_cap": daily_cap(profit["net_profit"]),
        "profit": profit,
    }


__all__ = ["base_daily_cap", "profit_share", "realized_profit", "daily_cap", "budget_status"]
