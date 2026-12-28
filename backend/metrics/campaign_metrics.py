"""backend.metrics.campaign_metrics — real campaign performance tracking.

An append-only event log of per-campaign spend / revenue / conversions.
Two write paths:

  * record_metric(...)          — called by the orchestrator metrics worker,
                                  which knows the campaign→product mapping
                                  (full attribution).
  * ingest_campaign_metrics()   — standalone pull from the ad platforms
                                  (spend only; used by the API endpoint).

Readers aggregate the log into per-campaign performance for profitability
and budget-scaling decisions.
"""
from __future__ import annotations

import json
import logging
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Optional

from backend.core.persistence import state_path
from backend.patterns.cache import AggregationCache

_log = logging.getLogger(__name__)

_METRICS_PATH = Path(state_path("campaign_metrics.jsonl"))

# campaign_performance() re-aggregates the whole log on every call; cache it
# for a short window since the orchestrator's metrics/scaling workers and
# dashboard endpoints often call it multiple times per tick. Invalidated on
# every write so a fresh record_metric() is visible on the very next read —
# the TTL is a ceiling on staleness between writes, not a source of it.
_perf_cache = AggregationCache(ttl_s=60.0)


@dataclass
class CampaignMetric:
    """One observation of a campaign's performance."""
    campaign_id: str
    platform: str
    product: str
    spend_usd: float
    revenue_usd: float = 0.0
    conversions: int = 0
    clicks: int = 0
    impressions: int = 0
    roas: float = 0.0            # revenue / spend at observation time
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict:
        return asdict(self)


def _append(metric: CampaignMetric) -> bool:
    """Append one metric row; never raises."""
    try:
        _METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
        with open(_METRICS_PATH, "a") as f:
            f.write(json.dumps(metric.to_dict()) + "\n")
        _perf_cache.invalidate()
        return True
    except Exception as exc:
        _log.error("campaign_metric_write_failed error=%s", exc)
        return False


def record_metric(
    campaign_id: str,
    platform: str,
    product: str,
    spend_usd: float,
    revenue_usd: float = 0.0,
    conversions: int = 0,
    clicks: int = 0,
    impressions: int = 0,
) -> bool:
    """Record one campaign observation with full product attribution."""
    if not campaign_id:
        return False
    roas = round(revenue_usd / spend_usd, 4) if spend_usd > 0 else 0.0
    return _append(CampaignMetric(
        campaign_id=campaign_id,
        platform=platform,
        product=product,
        spend_usd=round(float(spend_usd), 4),
        revenue_usd=round(float(revenue_usd), 4),
        conversions=int(conversions),
        clicks=int(clicks),
        impressions=int(impressions),
        roas=roas,
    ))


# ── lifetime totals → increments ─────────────────────────────────────────────
#
# Every row in the metric log is an INCREMENT (spend/revenue/sales since the
# previous row for that campaign), so readers can simply add rows up. Ad
# platforms report cumulative figures, though; writing those straight into
# the log (as ingestion used to, once per pull) counted the same spend again
# on every pull. record_lifetime_totals() keeps the last cumulative reading
# per campaign and logs only the increase.

_CURSORS_PATH = Path(state_path("campaign_metric_cursors.json"))
_CURSOR_FIELDS = ("spend", "revenue", "conversions", "clicks", "impressions")


def _locked_cursors():
    """Context manager: (cursors dict, save fn) under an exclusive file lock,
    so the API and orchestrator processes never both log one increase."""
    import contextlib
    import fcntl

    @contextlib.contextmanager
    def _cm():
        _CURSORS_PATH.parent.mkdir(parents=True, exist_ok=True)
        lock_path = _CURSORS_PATH.with_suffix(".lock")
        with open(lock_path, "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                try:
                    data = json.loads(_CURSORS_PATH.read_text()) if _CURSORS_PATH.exists() else {}
                except (OSError, json.JSONDecodeError):
                    data = {}
                data = data if isinstance(data, dict) else {}

                def _save(d: dict) -> None:
                    tmp = _CURSORS_PATH.with_suffix(".tmp")
                    tmp.write_text(json.dumps(d))
                    tmp.replace(_CURSORS_PATH)

                yield data, _save
            finally:
                fcntl.flock(lock, fcntl.LOCK_UN)
    return _cm()


def record_lifetime_totals(
    campaign_id: str,
    platform: str,
    product: str = "",
    *,
    spend: float | None = None,
    revenue: float | None = None,
    conversions: int | None = None,
    clicks: int | None = None,
    impressions: int | None = None,
) -> dict[str, float] | None:
    """Log the increase since the last cumulative reading of this campaign.

    Pass only the figures you actually read (None = not read this time; that
    figure's cursor is left alone). A figure that went down (a refund, a
    platform correction) logs a negative increment so the sum stays equal to
    the latest total. Returns the increments written, or None if nothing
    changed or the write failed. Never raises.
    """
    if not campaign_id:
        return None
    readings = {"spend": spend, "revenue": revenue, "conversions": conversions,
                "clicks": clicks, "impressions": impressions}
    try:
        with _locked_cursors() as (cursors, save):
            prev = dict(cursors.get(campaign_id) or {})
            delta: dict[str, float] = {}
            for name in _CURSOR_FIELDS:
                value = readings[name]
                if value is None:
                    continue
                value = float(value)
                delta[name] = value - float(prev.get(name, 0.0) or 0.0)
                prev[name] = value
            if not any(abs(v) > 1e-9 for v in delta.values()):
                return None
            ok = record_metric(
                campaign_id, platform=platform, product=product,
                spend_usd=delta.get("spend", 0.0),
                revenue_usd=delta.get("revenue", 0.0),
                conversions=int(round(delta.get("conversions", 0.0))),
                clicks=int(round(delta.get("clicks", 0.0))),
                impressions=int(round(delta.get("impressions", 0.0))),
            )
            if not ok:
                return None
            prev["ts"] = time.time()
            cursors[campaign_id] = prev
            save(cursors)
            return delta
    except Exception as exc:
        _log.error("campaign_lifetime_record_failed campaign=%s error=%s", campaign_id, exc)
        return None


def ingest_campaign_metrics() -> dict[str, Any]:
    """Pull lifetime spend per campaign from Meta and log the increase since
    the last pull (no product attribution).

    The orchestrator path is richer; this exists so the dashboard can
    trigger a pull without the orchestrator running. Pulling twice in a row
    logs nothing the second time. Nothing is logged unless Meta is live:
    the client's placeholder figures are never recorded as spend.
    """
    campaigns: list[dict] = []
    total_spend = 0.0
    status = "ok"

    try:
        from backend.integrations import meta_ads_client
        spend_data = meta_ads_client.get_ad_spend(last_n_minutes=1440)
        if spend_data.get("source") != "live":
            return {"status": "skipped", "reason": "meta_not_live", "campaigns": [],
                    "total_spend": 0.0, "num_campaigns": 0, "timestamp": time.time()}
        ids = [str(c.get("campaign_id", "")) for c in spend_data.get("campaigns", [])
               if c.get("campaign_id")]
        lifetime = meta_ads_client.get_campaign_lifetime_insights(ids) or {}
        for cid, totals in lifetime.items():
            record_lifetime_totals(cid, "meta", spend=totals.get("spend", 0.0),
                                   clicks=totals.get("clicks"),
                                   impressions=totals.get("impressions"))
            campaigns.append({"campaign_id": cid, "platform": "meta",
                              "lifetime_spend": totals.get("spend", 0.0)})
            total_spend += float(totals.get("spend", 0.0) or 0.0)
    except Exception as exc:
        status = "error"
        _log.warning("meta_metrics_ingest_failed error=%s", exc)

    return {
        "status": status,
        "campaigns": campaigns,
        "total_spend": round(total_spend, 2),
        "num_campaigns": len(campaigns),
        "timestamp": time.time(),
    }


def _read_rows(since_ts: float = 0.0, *, strict: bool = False) -> list[dict]:
    """Read raw metric rows newer than since_ts. Skips what it can't read,
    unless *strict*: then it raises. No log at all is no rows."""
    rows = []
    try:
        with open(_METRICS_PATH) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    if strict:
                        raise
                    continue
                if row.get("timestamp", 0) >= since_ts:
                    rows.append(row)
    except FileNotFoundError:
        return []
    except Exception as exc:
        if strict:
            raise
        _log.error("campaign_metrics_read_failed error=%s", exc)
    return rows


def campaign_performance(
    lookback_days: int = 7,
    platform: Optional[str] = None,
) -> list[dict]:
    """Aggregate the metric log into per-campaign performance.

    Returns [{campaign_id, platform, product, spend, revenue, roas,
              conversions, profit, roi_pct}], best ROAS first.

    Cached for _perf_cache.ttl_s seconds (invalidated immediately on any
    new record_metric() write) since this re-reads and re-aggregates the
    entire log on every call.
    """
    cache_key = f"perf_{lookback_days}_{platform or 'all'}"
    return _perf_cache.get_or_compute(
        cache_key, lambda: _campaign_performance_uncached(lookback_days, platform)
    )


def _campaign_performance_uncached(
    lookback_days: int,
    platform: Optional[str],
) -> list[dict]:
    since = time.time() - lookback_days * 86400
    agg: dict[str, dict] = {}

    for row in _read_rows(since):
        if platform and row.get("platform") != platform:
            continue
        cid = row.get("campaign_id", "")
        if not cid:
            continue
        c = agg.setdefault(cid, {
            "campaign_id": cid,
            "platform": row.get("platform", ""),
            "product": row.get("product", ""),
            "spend": 0.0, "revenue": 0.0, "conversions": 0, "data_points": 0,
        })
        c["spend"] += row.get("spend_usd", 0.0)
        c["revenue"] += row.get("revenue_usd", 0.0)
        c["conversions"] += row.get("conversions", 0)
        c["data_points"] += 1
        if not c["product"] and row.get("product"):
            c["product"] = row["product"]

    result = []
    for c in agg.values():
        spend, revenue = c["spend"], c["revenue"]
        roas = revenue / spend if spend > 0 else 0.0
        result.append({
            "campaign_id": c["campaign_id"],
            "platform": c["platform"],
            "product": c["product"],
            "spend": round(spend, 2),
            "revenue": round(revenue, 2),
            "roas": round(roas, 2),
            "conversions": c["conversions"],
            "profit": round(revenue - spend, 2),
            "roi_pct": round((revenue - spend) / spend * 100, 1) if spend > 0 else 0.0,
            "data_points": c["data_points"],
        })
    return sorted(result, key=lambda x: x["roas"], reverse=True)


def campaign_by_id(campaign_id: str) -> Optional[dict]:
    """Aggregate every observation for one campaign; None if unseen."""
    rows = [r for r in _read_rows() if r.get("campaign_id") == campaign_id]
    if not rows:
        return None
    spend = sum(r.get("spend_usd", 0) for r in rows)
    revenue = sum(r.get("revenue_usd", 0) for r in rows)
    return {
        "campaign_id": campaign_id,
        "platform": rows[0].get("platform", ""),
        "product": next((r["product"] for r in rows if r.get("product")), ""),
        "total_spend": round(spend, 2),
        "total_revenue": round(revenue, 2),
        "total_conversions": sum(r.get("conversions", 0) for r in rows),
        "roas": round(revenue / spend, 2) if spend > 0 else 0.0,
        "roi_pct": round((revenue - spend) / spend * 100, 1) if spend > 0 else 0.0,
        "data_points": len(rows),
        "first_seen": min(r["timestamp"] for r in rows),
        "last_seen": max(r["timestamp"] for r in rows),
    }


__all__ = [
    "CampaignMetric",
    "record_metric",
    "record_lifetime_totals",
    "ingest_campaign_metrics",
    "campaign_performance",
    "campaign_by_id",
]
