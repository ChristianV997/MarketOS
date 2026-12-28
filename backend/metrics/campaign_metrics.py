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
    obs_id: str = ""             # set for lifetime-total increments (replay-safe)
    account: str = ""            # ad account / advertiser, when known
    workspace: str = ""          # owning workspace, when known

    def to_dict(self) -> dict:
        d = asdict(self)
        for key in ("obs_id", "account", "workspace"):
            if not d.get(key):
                d.pop(key, None)
        return d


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
    *,
    obs_id: str = "",
    account: str = "",
    workspace: str = "",
) -> bool:
    """Record one campaign observation with full product attribution.

    *obs_id* names an observation that may be written more than once (a
    replay after a crash); readers count each obs_id once."""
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
        obs_id=obs_id,
        account=account or "",
        workspace=workspace or "",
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


class SpendEvidenceUnavailable(RuntimeError):
    """Spend can't be proven: the metric log or cursor state is missing,
    unreadable or incomplete. Unknown spend is never zero spend."""


def platform_account(platform: str) -> str:
    """The ad account the platform client is configured for (Meta ad account,
    TikTok advertiser); part of a cursor's identity."""
    import os
    if platform == "meta":
        return os.getenv("META_AD_ACCOUNT_ID", "")
    if platform == "tiktok":
        return os.getenv("TIKTOK_ADVERTISER_ID", "")
    return ""


def cursor_key(campaign_id: str, platform: str, account: str = "", workspace: str = "") -> str:
    """One cumulative-reading cursor per workspace, platform, ad account and
    campaign: the same bare id on two platforms or accounts is two campaigns."""
    return "|".join((workspace or "-", platform or "-", account or "-", str(campaign_id)))


def _lock(f) -> None:
    try:
        import fcntl
    except ImportError:  # Windows
        import msvcrt
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_LOCK, 1)  # retries ~10 s, then OSError
        return
    fcntl.flock(f, fcntl.LOCK_EX)


def _unlock(f) -> None:
    try:
        import fcntl
    except ImportError:  # Windows
        import msvcrt
        f.seek(0)
        msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)
        return
    fcntl.flock(f, fcntl.LOCK_UN)


def _load_cursors() -> dict:
    """Cursor state; {} only when the file has never been written. A file
    that exists but can't be read raises, because starting over from {}
    would log every campaign's lifetime totals again."""
    if not _CURSORS_PATH.exists():
        return {}
    try:
        data = json.loads(_CURSORS_PATH.read_text())
    except (OSError, json.JSONDecodeError) as exc:
        raise SpendEvidenceUnavailable("cursor state unreadable") from exc
    if not isinstance(data, dict):
        raise SpendEvidenceUnavailable("cursor state malformed")
    return data


def _locked_cursors():
    """Context manager: (cursors dict, save fn) under an exclusive file lock,
    so the API and orchestrator processes never both log one increase
    (flock on POSIX, msvcrt byte lock on Windows)."""
    import contextlib

    @contextlib.contextmanager
    def _cm():
        _CURSORS_PATH.parent.mkdir(parents=True, exist_ok=True)
        lock_path = _CURSORS_PATH.with_suffix(".lock")
        with open(lock_path, "a+") as lock:
            _lock(lock)
            try:
                data = _load_cursors()

                def _save(d: dict) -> None:
                    tmp = _CURSORS_PATH.with_suffix(".tmp")
                    with open(tmp, "w") as f:
                        f.write(json.dumps(d))
                        f.flush()
                        import os
                        os.fsync(f.fileno())
                    tmp.replace(_CURSORS_PATH)

                yield data, _save
            finally:
                _unlock(lock)
    return _cm()


def _logged_obs_ids() -> set[str]:
    ids: set[str] = set()
    for row in _read_rows(0.0):
        if row.get("obs_id"):
            ids.add(row["obs_id"])
    return ids


def _append_observation(row: dict) -> bool:
    return record_metric(
        row["campaign_id"], platform=row["platform"], product=row.get("product", ""),
        spend_usd=row["spend_usd"], revenue_usd=row["revenue_usd"],
        conversions=row["conversions"], clicks=row["clicks"],
        impressions=row["impressions"], obs_id=row["obs_id"],
        account=row.get("account", ""), workspace=row.get("workspace", ""),
    )


def _replay_pending(cursors: dict, save) -> bool:
    """Finish observations a crash left between the cursor save and the log
    append: append each one that isn't in the log yet, then clear it.
    Returns False if one could not be written (it stays pending)."""
    pending = [k for k, c in cursors.items() if isinstance(c, dict) and c.get("pending")]
    if not pending:
        return True
    logged = _logged_obs_ids()
    ok = True
    for key in pending:
        row = cursors[key]["pending"]
        if row.get("obs_id") not in logged and not _append_observation(row):
            ok = False
            continue
        cursors[key].pop("pending", None)
    save(cursors)
    return ok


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
    account: str | None = None,
    workspace: str = "",
) -> dict[str, float] | None:
    """Log the increase since the last cumulative reading of this campaign.

    Pass only the figures you actually read (None = not read this time; that
    figure's cursor is left alone). A figure that went down (a refund, a
    platform correction) logs a negative increment so the sum stays equal to
    the latest total. Returns the increments written, or None if nothing
    changed or the write failed. Never raises.

    Crash-safe: the new cursor and the observation are saved together first
    (as "pending"), then the observation is appended under its obs_id, then
    the pending mark is cleared. A crash at any point is finished by the next
    call (see _replay_pending), and readers count an obs_id once, so an
    increase is never logged twice or lost.
    """
    if not campaign_id:
        return None
    import hashlib
    account = platform_account(platform) if account is None else account
    key = cursor_key(campaign_id, platform, account, workspace)
    readings = {"spend": spend, "revenue": revenue, "conversions": conversions,
                "clicks": clicks, "impressions": impressions}
    try:
        with _locked_cursors() as (cursors, save):
            if not _replay_pending(cursors, save):
                return None
            prev = dict(cursors.get(key) or {})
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
            now = time.time()
            obs_id = hashlib.sha256(json.dumps(
                [key, prev.get("seq", 0), {n: prev.get(n) for n in _CURSOR_FIELDS}],
                sort_keys=True).encode()).hexdigest()[:32]
            row = {"campaign_id": str(campaign_id), "platform": platform, "product": product,
                   "spend_usd": delta.get("spend", 0.0),
                   "revenue_usd": delta.get("revenue", 0.0),
                   "conversions": int(round(delta.get("conversions", 0.0))),
                   "clicks": int(round(delta.get("clicks", 0.0))),
                   "impressions": int(round(delta.get("impressions", 0.0))),
                   "obs_id": obs_id, "account": account, "workspace": workspace}
            prev.update({"campaign_id": str(campaign_id), "platform": platform,
                         "account": account, "workspace": workspace,
                         "seq": int(prev.get("seq", 0)) + 1, "ts": now, "pending": row})
            cursors[key] = prev
            save(cursors)                      # 1. intent + new cursor, durably
            if not _append_observation(row):   # 2. the observation
                return None                    #    stays pending; next call replays it
            prev.pop("pending", None)
            save(cursors)                      # 3. done
            return delta
    except Exception as exc:
        _log.error("campaign_lifetime_record_failed campaign=%s error_type=%s",
                   campaign_id, type(exc).__name__)
        return None


def spend_coverage(campaigns: list[dict], *, max_age_s: float, now: float | None = None) -> None:
    """Raise SpendEvidenceUnavailable unless every listed real campaign has a
    committed spend reading (no pending write), and every active one a
    reading newer than *max_age_s*. Each campaign: campaign_id, platform,
    optional account/workspace, optional active flag."""
    now = time.time() if now is None else now
    cursors = _load_cursors()
    for c in campaigns:
        key = cursor_key(c["campaign_id"], c.get("platform", ""),
                         c.get("account") if c.get("account") is not None
                         else platform_account(c.get("platform", "")),
                         c.get("workspace", ""))
        cur = cursors.get(key)
        if not isinstance(cur, dict) or "spend" not in cur:
            raise SpendEvidenceUnavailable("campaign spend never read")
        if cur.get("pending"):
            raise SpendEvidenceUnavailable("campaign spend write pending")
        if c.get("active", True) and now - float(cur.get("ts", 0) or 0) > max_age_s:
            raise SpendEvidenceUnavailable("campaign spend reading stale")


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
    """Read raw metric rows newer than since_ts, each obs_id once. Skips what
    it can't read, unless *strict*: then it raises, also when there is no log
    at all (strict callers need proven spend). Otherwise no log is no rows."""
    rows = []
    seen: set[str] = set()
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
                obs = row.get("obs_id")
                if obs:
                    if obs in seen:   # a replayed observation counts once
                        continue
                    seen.add(obs)
                if row.get("timestamp", 0) >= since_ts:
                    rows.append(row)
    except FileNotFoundError:
        if strict:
            # No log is not proof of zero spend: it may never have been
            # written, or may have been lost.
            raise SpendEvidenceUnavailable("metric log missing")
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


def row_scope(row: dict) -> str:
    """The scope a metric row belongs to (workspace, platform, account,
    campaign): the same bare campaign id on two platforms or ad accounts is
    two campaigns. Rows written without an account share "-"."""
    return cursor_key(row.get("campaign_id", ""), row.get("platform", ""),
                      row.get("account", ""), row.get("workspace", ""))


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
        scope = row_scope(row)
        c = agg.setdefault(scope, {
            "campaign_id": cid,
            "platform": row.get("platform", ""),
            "account": row.get("account", ""),
            "workspace": row.get("workspace", ""),
            "product": row.get("product", ""),
            "spend": 0.0, "revenue": 0.0, "conversions": 0, "data_points": 0,
        })
        c["spend"] += row.get("spend_usd", 0.0)
        c["revenue"] += row.get("revenue_usd", 0.0)
        c["conversions"] += row.get("conversions", 0)
        c["data_points"] += 1
        if not c["product"] and row.get("product"):
            c["product"] = row["product"]

    scopes_per_id: dict[str, int] = {}
    for c in agg.values():
        scopes_per_id[c["campaign_id"]] = scopes_per_id.get(c["campaign_id"], 0) + 1

    result = []
    for scope, c in agg.items():
        spend, revenue = c["spend"], c["revenue"]
        roas = revenue / spend if spend > 0 else 0.0
        result.append({
            "campaign_id": c["campaign_id"],
            "platform": c["platform"],
            "account": c["account"],
            "workspace": c["workspace"],
            "scope": scope,
            # More than one campaign shares this bare id: anything that looks
            # a campaign up by id alone can't tell which one it is.
            "ambiguous_id": scopes_per_id[c["campaign_id"]] > 1,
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


def campaign_by_id(campaign_id: str, platform: str | None = None) -> Optional[dict]:
    """Aggregate every observation for one campaign; None if unseen. When the
    bare id belongs to more than one campaign (platform or ad account) and
    *platform* doesn't single one out, returns {"campaign_id", "ambiguous_id":
    True, "platforms"} with no totals rather than adding them together."""
    rows = [r for r in _read_rows() if r.get("campaign_id") == campaign_id
            and (platform is None or r.get("platform") == platform)]
    if not rows:
        return None
    scopes = sorted({row_scope(r) for r in rows})
    if len(scopes) > 1:
        return {"campaign_id": campaign_id, "ambiguous_id": True,
                "platforms": sorted({r.get("platform", "") for r in rows})}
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
    "SpendEvidenceUnavailable",
    "spend_coverage",
    "cursor_key",
    "platform_account",
    "row_scope",
    "ingest_campaign_metrics",
    "campaign_performance",
    "campaign_by_id",
]
