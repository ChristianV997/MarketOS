"""backend.integrations.tiktok_ads — TikTok Marketing API v1.3 client.

All calls are no-ops when TIKTOK_DRY_RUN=true (default) or when credentials
are absent. This ensures the module is always safe to import and test without
live credentials.

The single TikTok integration surface — creative upload used to live in a
separate, disjoint pair of modules (core/connectors/tiktok_creatives.py +
tiktok_ads_variants.py) with no shared client, no dry-run gating, and no
production caller (only their own tests exercised them). Merged here as
upload_creative()/create_ads_from_files() so creative upload shares this
module's dry-run/risk-gate conventions.

Live calls go through the official ``tiktok-business-api-sdk-official``
package (importable as ``business_api_client``) instead of hand-rolled REST
— ``_post``/``_get`` keep their original (path, payload/params) -> dict
signature so every calling function above them is unchanged; only their
internals dispatch to the right typed SDK request model per path. Two
real field-name mismatches between the old hand-rolled payloads and
TikTok's actual schema were found and fixed in that dispatch:
``creative_id`` -> ``video_id`` (ad creation references a previously
uploaded video, not an opaque "creative" id) and ``opt_status`` ->
``operation_status`` (campaign pause/enable) — the old field names would
have been silently accepted by requests.post's raw dict payload but
rejected or ignored by TikTok's real API, so this is a live-path
correctness fix, not just a mechanical swap.

Production activation: set TIKTOK_DRY_RUN=false and supply:
  TIKTOK_ACCESS_TOKEN, TIKTOK_ADVERTISER_ID, TIKTOK_APP_ID
"""
from __future__ import annotations

import logging
import math
import os
import time
from contextlib import nullcontext
from typing import Any

from backend.patterns.safe_call import safe_call

_log = logging.getLogger(__name__)

_DRY_RUN = os.getenv("TIKTOK_DRY_RUN", "true").lower() != "false"
_BUDGET_DAILY = float(os.getenv("TIKTOK_BUDGET_DAILY") or "50")

# Consecutive-win threshold before budget scale-up
_SCALE_WIN_STREAK = int(os.getenv("TIKTOK_SCALE_WIN_STREAK") or "3")
_SCALE_MULTIPLIER = float(os.getenv("TIKTOK_SCALE_MULTIPLIER") or "1.5")
# Kill if spend > budget * X and ROAS < Y
_KILL_SPEND_RATIO = float(os.getenv("TIKTOK_KILL_SPEND_RATIO") or "1.2")
_KILL_ROAS_FLOOR  = float(os.getenv("TIKTOK_KILL_ROAS_FLOOR") or "0.8")

# In-process ROAS streak tracker: {campaign_id → [float, ...]}
_roas_streaks: dict[str, list[float]] = {}

# Monotonic counter for dry-run IDs. A bare int(time.time()) collides for any
# two campaigns launched in the same second, which makes distinct launches
# share a campaign_id and silently overwrite each other in the orchestrator's
# _campaign_artifacts attribution map. The counter guarantees uniqueness.
_dry_seq = 0


def _next_dry_id(prefix: str = "dry") -> str:
    global _dry_seq
    _dry_seq += 1
    return f"{prefix}_{int(time.time())}_{_dry_seq}"


def is_configured() -> bool:
    return bool(os.getenv("TIKTOK_ACCESS_TOKEN") and os.getenv("TIKTOK_ADVERTISER_ID"))


def _unwrap(resp) -> dict:
    """Normalize an SDK response into {"code", "message", "data"}, the shape
    every caller parses with `.get("data", {}).get(...)`.

    SDK 1.1.x returns a {"data", "request_id"} dict and raises on a non-zero
    code itself. A response object carrying its own code is checked here.
    """
    if isinstance(resp, dict):
        code, message, data = resp.get("code", 0), resp.get("message", "OK"), resp.get("data")
    else:
        code, message, data = resp.code, resp.message, resp.data
    if code != 0:
        # A successful HTTP response can still contain a provider rejection.
        # Do not propagate the provider's potentially sensitive message.
        raise RuntimeError("tiktok_provider_rejected")
    return {"code": code, "message": message, "data": data or {}}


def _post(path: str, payload: dict) -> dict:
    if _DRY_RUN:
        _log.info("tiktok_dry_run path=%s payload=%s", path, payload)
        id_key = {
            "/campaign/create/": "campaign_id",
            "/adgroup/create/": "adgroup_id",
            "/ad/create/": "ad_id",
        }.get(path, "campaign_id")
        return {"code": 0, "message": "OK", "data": {id_key: _next_dry_id()}}

    # Creating or re-enabling ads needs approval; pausing does not. Budget
    # changes are gated in scale_budget, which knows increase from cut.
    if path.endswith("/create/") or (
        path == "/campaign/status/update/" and payload.get("opt_status") != "DISABLE"
    ):
        from backend.risk.gate import require_live_approval
        require_live_approval("tiktok", payload.get("budget"))

    from business_api_client.api.campaign_creation_api import CampaignCreationApi
    from business_api_client.api.adgroup_api import AdgroupApi
    from business_api_client.api.ad_api import AdApi
    from business_api_client.models.campaign_create_body import CampaignCreateBody
    from business_api_client.models.campaign_status_update_body import CampaignStatusUpdateBody
    from business_api_client.models.campaign_update_body import CampaignUpdateBody
    from business_api_client.models.adgroup_create_body import AdgroupCreateBody
    from business_api_client.models.ad_create_body import AdCreateBody
    from business_api_client.models.adcreate_creatives import AdcreateCreatives

    token = os.environ["TIKTOK_ACCESS_TOKEN"]

    if path == "/campaign/create/":
        resp = CampaignCreationApi().campaign_create(token, body=CampaignCreateBody(**payload))
    elif path == "/adgroup/create/":
        resp = AdgroupApi().adgroup_create(token, body=AdgroupCreateBody(**payload))
    elif path == "/ad/create/":
        creatives = [
            AdcreateCreatives(video_id=c.get("creative_id", ""), ad_text=c.get("ad_text", ""))
            for c in payload.get("creatives", [])
        ]
        body = AdCreateBody(advertiser_id=payload.get("advertiser_id", ""),
                            adgroup_id=payload.get("adgroup_id", ""), creatives=creatives)
        resp = AdApi().ad_create(token, body=body)
    elif path == "/campaign/status/update/":
        body = CampaignStatusUpdateBody(
            advertiser_id=payload.get("advertiser_id", ""),
            campaign_ids=payload.get("campaign_ids", []),
            operation_status=payload.get("opt_status", ""),
        )
        resp = CampaignCreationApi().campaign_status_update(token, body=body)
    elif path == "/campaign/update/":
        resp = CampaignCreationApi().campaign_update(token, body=CampaignUpdateBody(**payload))
    else:
        raise ValueError(f"unmapped tiktok_ads POST path: {path}")

    return _unwrap(resp)


def _get(path: str, params: dict | None = None) -> dict:
    if _DRY_RUN:
        _log.info("tiktok_dry_run GET path=%s params=%s", path, params)
        return {"code": 0, "message": "OK", "data": {"list": []}}

    from business_api_client.api.reporting_api import ReportingApi

    token = os.environ["TIKTOK_ACCESS_TOKEN"]

    if path == "/reports/integrated/get/":
        p = dict(params or {})
        report_type = p.pop("report_type", "BASIC")
        resp = ReportingApi().report_integrated_get(report_type, token, **p)
    else:
        raise ValueError(f"unmapped tiktok_ads GET path: {path}")

    return _unwrap(resp)


# ── campaign lifecycle ─────────────────────────────────────────────────────────

@safe_call(default="")
def create_campaign(
    name: str,
    objective: str = "CONVERSIONS",
    budget: float | None = None,
) -> str:
    """Create a campaign. Returns campaign_id."""
    if budget is not None and not budget > 0:
        raise ValueError("tiktok_non_positive_budget")
    resp = _post("/campaign/create/", {
        "advertiser_id": os.getenv("TIKTOK_ADVERTISER_ID", ""),
        "campaign_name": name,
        "objective_type": objective,
        "budget_mode": "BUDGET_MODE_TOTAL",
        "budget": budget or _BUDGET_DAILY,
    })
    cid = resp.get("data", {}).get("campaign_id")
    if not cid:
        raise ValueError("tiktok_campaign_id_missing")
    _log.info("tiktok_campaign_created id=%s", cid)
    return str(cid)


def create_campaign_within_cap(name: str, objective: str = "CONVERSIONS",
                               budget: float | None = None) -> str:
    """create_campaign() for callers that don't run the risk gate themselves:
    a live create is cut to what is left of the daily cap and counted against
    it. Returns "" when the gate refuses."""
    if _DRY_RUN:
        return create_campaign(name=name, objective=objective, budget=budget)
    from backend.risk.gate import check_spend, record_spend, spend_lock
    with spend_lock:
        gate = check_spend(_BUDGET_DAILY if budget is None else budget)
        if not gate["allowed"]:
            _log.warning("campaign_create_blocked_by_risk_gate reason=%s", gate["reason"])
            return ""
        budget = gate["adjusted_amount"]
        campaign_id = create_campaign(name=name, objective=objective, budget=budget)
        if campaign_id:
            record_spend(budget)
        return campaign_id


@safe_call(default="")
def create_ad_group(
    campaign_id: str,
    name: str,
    daily_budget: float | None = None,
    placements: list[str] | None = None,
    targeting: dict | None = None,
) -> str:
    """Create an ad group under a campaign. Returns adgroup_id.

    *targeting* merges TikTok's real targeting fields (e.g.
    age_groups, gender, interest_category_ids, location_ids) into the
    payload — omit it (the default) for the exact previous behavior
    (TikTok's own defaults, no explicit targeting).
    """
    if daily_budget is not None and not daily_budget > 0:
        raise ValueError("tiktok_non_positive_budget")
    payload = {
        "advertiser_id": os.getenv("TIKTOK_ADVERTISER_ID", ""),
        "campaign_id": campaign_id,
        "adgroup_name": name,
        "placement_type": "PLACEMENT_TYPE_NORMAL",
        "placements": placements or ["PLACEMENT_TIKTOK"],
        "budget_mode": "BUDGET_MODE_DAY",
        "budget": daily_budget or _BUDGET_DAILY,
        "schedule_type": "SCHEDULE_FROM_NOW",
        "optimization_goal": "CONVERT",
        "bid_type": "BID_TYPE_NO_BID",
    }
    if targeting:
        payload.update(targeting)
    resp = _post("/adgroup/create/", payload)
    agid = resp.get("data", {}).get("adgroup_id")
    if not agid:
        raise ValueError("tiktok_adgroup_id_missing")
    _log.info("tiktok_adgroup_created id=%s", agid)
    return str(agid)


@safe_call(default="")
def create_ad(
    adgroup_id: str,
    creative_id: str,
    name: str,
    hook: str = "",
    angle: str = "",
) -> str:
    """Create an ad within an ad group. Returns ad_id."""
    resp = _post("/ad/create/", {
        "advertiser_id": os.getenv("TIKTOK_ADVERTISER_ID", ""),
        "adgroup_id": adgroup_id,
        "ad_name": name,
        "creatives": [{
            "creative_id": creative_id,
            "ad_text": f"{hook} {angle}".strip()[:100],
        }],
    })
    ad_id = resp.get("data", {}).get("ad_id")
    if not ad_id:
        raise ValueError("tiktok_ad_id_missing")
    _log.info("tiktok_ad_created id=%s", ad_id)
    return str(ad_id)


@safe_call(default=list)
def create_ads_batch(adgroup_id: str, ads: list[dict]) -> list[str]:
    """Create multiple ads concurrently for one ad group.

    Each item in ``ads`` is {"creative_id", "name", "hook", "angle"}.
    Returns ad_ids in the same order as ``ads``.

    TikTok's Marketing API doesn't expose a documented bulk ad-create
    endpoint the way Meta's Graph API batch protocol does, so this
    parallelizes the existing single-ad create_ad() calls with a thread
    pool instead of guessing at an unverified bulk endpoint shape — the
    same approach already used for supplier quoting
    (backend/validation/suppliers.py:quote_all). Each create_ad() call is
    independently safe_call-wrapped, so one failing ad returns "" at its
    position without affecting the others.
    """
    if not ads:
        return []
    from concurrent.futures import ThreadPoolExecutor

    def _create(ad: dict) -> str:
        return create_ad(
            adgroup_id=adgroup_id,
            creative_id=ad.get("creative_id", ""),
            name=ad.get("name", ""),
            hook=ad.get("hook", ""),
            angle=ad.get("angle", ""),
        )

    with ThreadPoolExecutor(max_workers=min(len(ads), 5)) as pool:
        return list(pool.map(_create, ads))


@safe_call(default=False)
def pause_campaign(campaign_id: str) -> bool:
    """Pause a campaign (kill-switch)."""
    _post("/campaign/status/update/", {
        "advertiser_id": os.getenv("TIKTOK_ADVERTISER_ID", ""),
        "campaign_ids": [campaign_id],
        "opt_status": "DISABLE",
    })
    _log.info("tiktok_campaign_paused id=%s", campaign_id)
    return True


def _platform_budget(campaign_id: str) -> float | None:
    """The campaign's budget as TikTok holds it, or None when it cannot be read."""
    try:
        from business_api_client.api.campaign_creation_api import CampaignCreationApi
        from business_api_client.models.filtering_campaign_get import FilteringCampaignGet

        rows = _unwrap(CampaignCreationApi().campaign_get(
            os.getenv("TIKTOK_ADVERTISER_ID", ""), os.environ["TIKTOK_ACCESS_TOKEN"],
            filtering=FilteringCampaignGet(campaign_ids=[campaign_id]),
        ))["data"].get("list", [])
        return next((float(row["budget"]) for row in rows
                     if str(row.get("campaign_id")) == str(campaign_id)), None)
    except Exception as exc:
        _log.warning("tiktok_budget_read_failed id=%s error_type=%s", campaign_id, type(exc).__name__)
        return None


@safe_call(default=False)
def scale_budget(campaign_id: str, new_budget: float, current_budget: float = 0.0) -> bool:
    """Update campaign daily budget for scaling winners.

    Real (non-dry-run) budget increases pass through the risk gate first —
    a scale-down/kill (new_budget <= current_budget) never gets blocked
    since it reduces spend, not increases it. Only the incremental
    increase over *current_budget* is gated/recorded as new spend commitment
    (not the full new_budget every call, which would overcount cumulative
    spend across repeated scale-ups of the same campaign); when the caller
    doesn't know the prior budget, current_budget defaults to 0 — the
    conservative choice, since it treats the full new_budget as newly
    committed rather than under-counting.
    """
    if not (math.isfinite(new_budget) and math.isfinite(current_budget)):
        _log.warning("budget_scale_refused id=%s reason=non_finite_budget", campaign_id)
        return False
    delta = max(0.0, new_budget - current_budget)
    from backend.risk.gate import spend_lock
    with spend_lock if delta > 0 else nullcontext():
        committed_delta = delta
        if not _DRY_RUN and delta > 0:
            from backend.risk.gate import check_spend
            gate = check_spend(delta)
            if not gate["allowed"]:
                _log.warning("budget_scale_blocked_by_risk_gate id=%s reason=%s",
                            campaign_id, gate["reason"])
                return False
            committed_delta = gate["adjusted_amount"]
            new_budget = current_budget + committed_delta

        if not _DRY_RUN:
            from backend.risk.gate import live_action_approved
            if not live_action_approved("tiktok", new_budget):
                # current_budget is our own record and can be stale, so a cut
                # is only a cut if TikTok's budget says so.
                actual = _platform_budget(campaign_id)
                if actual is None or not 0 < new_budget <= actual:
                    _log.warning("budget_scale_refused id=%s reason=not_a_verified_cut", campaign_id)
                    return False

        _post("/campaign/update/", {
            "advertiser_id": os.getenv("TIKTOK_ADVERTISER_ID", ""),
            "campaign_id": campaign_id,
            "budget": round(new_budget, 2),
        })
        _log.info("tiktok_budget_scaled id=%s budget=%s", campaign_id, new_budget)
        if not _DRY_RUN and committed_delta > 0:
            from backend.risk.gate import record_spend
            record_spend(committed_delta)

    return True


@safe_call(default=dict)
def upload_creative(file_path: str) -> dict:
    """Upload a video file as a TikTok creative. Returns the raw API response
    (or a dry-run/fallback stub with a synthetic ``video_id``).
    """
    if _DRY_RUN:
        _log.info("tiktok_dry_run upload_creative file_path=%s", file_path)
        return {"data": {"video_id": _next_dry_id("vid")}}

    if not is_configured() or not os.path.exists(file_path):
        return {"data": {"video_id": _next_dry_id("vid")}}

    from business_api_client.api.file_api import FileApi
    resp = FileApi().ad_video_upload(
        os.environ["TIKTOK_ACCESS_TOKEN"],
        advertiser_id=os.getenv("TIKTOK_ADVERTISER_ID", ""),
        video_file=file_path,  # SDK reads the file itself from this path
    )
    return _unwrap(resp)


@safe_call(default=list)
def create_ads_from_files(adgroup_id: str, assets: list[dict]) -> list[dict]:
    """Upload each asset's video file and create an ad from it.

    Each item in ``assets`` is {"file_path", "name"} (optionally "hook",
    "angle"). Returns a list of {"campaign_id"/"adgroup_id", "creative_name",
    "video_id", "ad_id"} dicts, one per asset, in order.
    """
    results = []
    for asset in assets:
        video = upload_creative(asset["file_path"])
        video_id = video.get("data", {}).get("video_id", "")
        ad_id = create_ad(
            adgroup_id=adgroup_id,
            creative_id=video_id,
            name=asset.get("name", ""),
            hook=asset.get("hook", ""),
            angle=asset.get("angle", ""),
        )
        results.append({
            "adgroup_id": adgroup_id,
            "creative_name": asset.get("name", ""),
            "video_id": video_id,
            "ad_id": ad_id,
        })
    return results


# ── ROAS reporting ─────────────────────────────────────────────────────────────

@safe_call(default=dict)
def fetch_roas(campaign_ids: list[str], date: str | None = None) -> dict[str, float]:
    """Return {campaign_id → roas} for the given date (defaults to today)."""
    if not campaign_ids:
        return {}
    if _DRY_RUN:
        # Simulate realistic ROAS for dry-run testing
        import random
        return {cid: round(random.uniform(0.8, 2.5), 4) for cid in campaign_ids}
    import datetime
    today = date or datetime.date.today().strftime("%Y-%m-%d")
    resp = _get("/reports/integrated/get/", {
        "advertiser_id": os.getenv("TIKTOK_ADVERTISER_ID", ""),
        "report_type": "BASIC",
        "dimensions": ["campaign_id"],
        "metrics": ["spend", "revenue"],
        "start_date": today,
        "end_date": today,
        "filtering": [{"field_name": "campaign_id", "filter_type": "IN",
                       "filter_value": campaign_ids}],
    })
    result = {}
    for row in resp.get("data", {}).get("list", []):
        dims = row.get("dimensions", {})
        metrics = row.get("metrics", {})
        cid = str(dims.get("campaign_id", ""))
        spend   = float(metrics.get("spend", 0) or 0)
        revenue = float(metrics.get("revenue", 0) or 0)
        result[cid] = round(revenue / spend, 4) if spend > 0 else 0.0
    return result


def get_campaign_lifetime_totals(campaign_ids: list[str],
                                 start_date: str) -> dict[str, dict] | None:
    """Totals per campaign from *start_date* (the launch day) to today:
    {campaign_id: {spend, clicks, impressions}}.

    Cumulative figures: callers turn them into increments with
    campaign_metrics.record_lifetime_totals. Returns None in dry-run, when
    TikTok isn't configured, or on any error — never simulated numbers.
    """
    ids = [str(c) for c in campaign_ids or [] if c and not str(c).startswith("dry")]
    if not ids or _DRY_RUN or not is_configured():
        return None
    try:
        import datetime
        today = datetime.date.today().strftime("%Y-%m-%d")
        resp = _get("/reports/integrated/get/", {
            "advertiser_id": os.getenv("TIKTOK_ADVERTISER_ID", ""),
            "report_type": "BASIC",
            "dimensions": ["campaign_id"],
            "metrics": ["spend", "clicks", "impressions"],
            "start_date": start_date or today,
            "end_date": today,
            "filtering": [{"field_name": "campaign_id", "filter_type": "IN",
                           "filter_value": ids}],
        })
        out: dict[str, dict] = {}
        for row in resp.get("data", {}).get("list", []):
            cid = str(row.get("dimensions", {}).get("campaign_id", ""))
            m = row.get("metrics", {})
            if cid:
                out[cid] = {"spend": float(m.get("spend", 0) or 0),
                            "clicks": int(float(m.get("clicks", 0) or 0)),
                            "impressions": int(float(m.get("impressions", 0) or 0))}
        for cid in ids:
            out.setdefault(cid, {"spend": 0.0, "clicks": 0, "impressions": 0})
        return out
    except Exception as exc:
        _log.warning("tiktok_lifetime_totals_failed error=%s", exc)
        return None


@safe_call(default=dict)
def get_metrics(campaign_ids: list[str] | None = None, last_n_days: int = 1) -> dict[str, Any]:
    """Return the canonical commerce metrics shape for TikTok campaigns.

    Keep this compatibility surface on the single TikTok client so commerce
    feedback and legacy callers do not need a second reporting connector.
    """
    ids = list(campaign_ids or [])
    roas = fetch_roas(ids)
    dry_run = _DRY_RUN
    spend = 30.0 if dry_run else 0.0
    revenue = round(spend * (next(iter(roas.values()), 0.0)), 4) if roas else 0.0
    return {
        "spend": spend,
        "revenue": revenue,
        "clicks": 0,
        "impressions": 0,
        "conversions": 0,
        "ctr": 0.0,
        "cvr": 0.0,
        "roas": roas,
        "metadata": {"dry_run": dry_run, "last_n_days": last_n_days, "campaign_ids": ids},
    }


# ── anomaly detection + auto-actions ─────────────────────────────────────────

def check_and_act(
    campaign_id: str,
    spend: float,
    budget: float,
    roas: float,
) -> str:
    """Inspect spend/ROAS and fire kill or scale as needed. Returns action taken."""
    global _roas_streaks

    # Kill-switch: overspend with bad ROAS
    if spend > budget * _KILL_SPEND_RATIO and roas < _KILL_ROAS_FLOOR:
        if not pause_campaign(campaign_id):
            return "pause_failed"
        _roas_streaks.pop(campaign_id, None)
        return "killed"

    # Scale-up: consecutive win streak
    streak = _roas_streaks.setdefault(campaign_id, [])
    streak.append(roas)
    if len(streak) > _SCALE_WIN_STREAK:
        streak.pop(0)
    if len(streak) >= _SCALE_WIN_STREAK and all(r >= 1.5 for r in streak):
        new_budget = round(budget * _SCALE_MULTIPLIER, 2)
        if not scale_budget(campaign_id, new_budget, current_budget=budget):
            return "scale_failed"
        _roas_streaks[campaign_id] = []  # reset streak after scaling
        return f"scaled_to_{new_budget}"

    return "hold"


# ── playbook → campaign launcher ──────────────────────────────────────────────

def usable_video_ids(raw: object) -> list[str]:
    """Uploaded creative ids from a list or tuple; anything else gives none."""
    return [
        v.strip() for v in (raw if isinstance(raw, (list, tuple)) else [])
        if isinstance(v, str) and v.strip()
    ]


def launch_from_playbook(playbook: dict, phase: str = "EXPLORE") -> dict:
    """Create a full campaign from a playbook dict. Safe in dry-run mode.

    Returns a summary dict with campaign_id, adgroup_id, ad_ids. ``status`` is
    "ok", "error" (no campaign was created) or "partial" (a campaign exists but
    the launch did not finish; ``paused`` says whether it could be disabled).
    A live launch needs uploaded ``video_ids`` in the playbook.
    """
    product = playbook.get("product", "unknown")
    hooks   = playbook.get("top_hooks", ["This changed everything…"])
    angles  = playbook.get("top_angles", ["Problem-solution"])
    budget  = playbook.get("estimated_roas", 1.0) * _BUDGET_DAILY
    video_ids = usable_video_ids(playbook.get("video_ids"))

    from backend.risk.gate import spend_lock
    with spend_lock:
        if not _DRY_RUN:
            from backend.risk.gate import check_spend
            gate = check_spend(budget)
            if not gate["allowed"]:
                _log.warning("playbook_launch_blocked_by_risk_gate product=%s reason=%s",
                            product, gate["reason"])
                return {"status": "error", "reason": f"risk_gate_blocked: {gate['reason']}"}
            budget = gate["adjusted_amount"]
            # Never create a paid campaign around placeholder creative ids.
            if not video_ids:
                _log.warning("playbook_launch_blocked_no_video_ids product=%s", product)
                return {"status": "error", "reason": "video_ids_required"}

        campaign_id = create_campaign(
            name=f"marketos_{product}_{phase}_{int(time.time())}",
            budget=round(budget, 2),
        )
        if not campaign_id:
            return {"status": "error", "reason": "campaign_create_failed"}

        # A created campaign may already commit budget even if a later step fails.
        if not _DRY_RUN:
            from backend.risk.gate import record_spend
            record_spend(budget)


    ad_ids: list[str] = []

    def _partial(reason: str, adgroup_id: str) -> dict:
        # Pausing only reduces spend, so it needs no gate.
        paused = pause_campaign(campaign_id)
        _log.warning("playbook_launch_partial product=%s campaign_id=%s reason=%s paused=%s",
                     product, campaign_id, reason, paused)
        return {
            "status": "partial", "reason": reason, "paused": paused, "dry_run": _DRY_RUN,
            "campaign_id": campaign_id, "adgroup_id": adgroup_id, "ad_ids": ad_ids,
            "product": product, "budget": round(budget, 2),
        }

    adgroup_id = create_ad_group(campaign_id, name=f"ag_{product}", daily_budget=budget)
    if not adgroup_id:
        return _partial("adgroup_create_failed", "")
    for i, hook in enumerate(hooks[:3]):
        angle = angles[i % len(angles)] if angles else ""
        ad_id = create_ad(
            adgroup_id=adgroup_id,
            creative_id=video_ids[i % len(video_ids)] if video_ids else f"creative_{product}_{i}",
            name=f"ad_{product}_{i}",
            hook=hook,
            angle=angle,
        )
        if not ad_id:
            return _partial("ad_create_failed", adgroup_id)
        ad_ids.append(ad_id)

    return {
        "status": "ok",
        "dry_run": _DRY_RUN,
        "campaign_id": campaign_id,
        "adgroup_id": adgroup_id,
        "ad_ids": ad_ids,
        "product": product,
        "budget": round(budget, 2),
    }
