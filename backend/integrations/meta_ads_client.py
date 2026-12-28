"""backend.integrations.meta_ads_client — Meta Marketing API client.

Uses the official ``facebook-business`` SDK for every live-path call
instead of hand-rolled REST against the Graph API. Dry-run behavior,
`backend.risk.gate` wiring, and the retry/rate-limiter/cost-tracking guard
chain around each live call are all unchanged — only the "make the actual
API call" leaf inside each function was swapped.
"""
import logging
import math
import os
import time
from contextlib import nullcontext
import datetime

from backend.core.persistence import load_json, save_json_atomic, state_path
from backend.patterns.safe_call import safe_call
from backend.risk.gate import require_live_approval

try:
    from facebook_business.api import FacebookAdsApi
    from facebook_business.adobjects.campaign import Campaign
    from facebook_business.adobjects.adset import AdSet
    from facebook_business.adobjects.adaccount import AdAccount
except ImportError:  # pragma: no cover
    FacebookAdsApi = Campaign = AdSet = AdAccount = None

_log = logging.getLogger(__name__)

def _cfg(key: str) -> str | None:
    """Credential lookup: env var first, then the local config store."""
    try:
        from backend.config import get_credential
        return get_credential(key)
    except Exception:
        return os.getenv(key)


# Resolved once at import (tests monkeypatch these module attributes
# directly; credential changes via the setup API need a process restart).
ACCESS_TOKEN = _cfg("META_ACCESS_TOKEN")
AD_ACCOUNT_ID = _cfg("META_AD_ACCOUNT_ID")
GRAPH_API_VERSION = os.getenv("META_GRAPH_API_VERSION", "v20.0")

# Without one the SDK waits forever, and a hung pause would never report back.
_TIMEOUT_S = 30.0

# campaign_id -> when Meta last answered with its spend (0 spent counts too).
_SPEND_READS = "meta_spend_reads.json"


def _is_dry_run() -> bool:
    """Dry-run unless META_DRY_RUN=false AND credentials are present."""
    if os.getenv("META_DRY_RUN", "true").lower() != "false":
        return True
    return not (ACCESS_TOKEN and AD_ACCOUNT_ID)


def _live() -> bool:
    """True only when real API calls should actually be made — dry-run is
    off, credentials are present, and the SDK is importable."""
    return not _is_dry_run() and FacebookAdsApi is not None


def _numeric_setting(key: str) -> str:
    value = str(_cfg(key) or "").strip()
    return value if value.isascii() and value.isdigit() else ""


def page_id() -> str:
    """The Facebook Page the ads are published as ("" = not set)."""
    return _numeric_setting("META_PAGE_ID")


def pixel_id() -> str:
    """The Meta pixel on the store page, which ad sets optimise on ("" = not set)."""
    return _numeric_setting("META_PIXEL_ID")


# Monotonic counter keeps dry-run IDs unique within one second
_dry_seq = 0


def _next_dry_id(prefix: str) -> str:
    global _dry_seq
    _dry_seq += 1
    now = int(datetime.datetime.now(datetime.UTC).timestamp())
    return f"{prefix}_{now}_{_dry_seq}"


_api_initialized = False


def _ensure_api() -> None:
    """Lazily initialize the facebook-business SDK singleton. Only ever
    called from the live path — dry-run/offline environments never touch
    the SDK's network layer."""
    global _api_initialized
    if not _api_initialized:
        FacebookAdsApi.init(access_token=ACCESS_TOKEN, api_version=GRAPH_API_VERSION, timeout=_TIMEOUT_S)
        _api_initialized = True


def _account() -> "AdAccount":
    """The ad account, whether its id was configured as "123" or "act_123"."""
    return AdAccount("act_" + str(AD_ACCOUNT_ID).strip().removeprefix("act_"))


def _call_with_guards(label: str, fn, cost_usd: float = 0.001, attempts: int = 3):
    """Run *fn* (a zero-arg live-path SDK call) through the same
    rate-limit / retry / cost-tracking guard chain the old raw-REST
    ``_graph_post`` used. Each guard degrades independently on ImportError
    so a missing helper never blocks a call.

    Pass ``attempts=1`` for anything that creates an object: after a timeout
    Meta may already have made it, and asking again would make a second one.
    """
    try:
        from backend.integrations.rate_limiter import rate_limiter
        rate_limiter.acquire("meta")
    except Exception:
        pass

    def _with_retry():
        try:
            from backend.integrations.retry_middleware import retry_call
            return retry_call(fn, attempts=attempts, label=f"meta:{label}")
        except ImportError:
            return fn()

    try:
        from backend.cost_tracking import track_api_call
        with track_api_call("meta_ads", label, cost_usd=cost_usd):
            return _with_retry()
    except ImportError:
        return _with_retry()


@safe_call(default="")
def create_campaign(name: str, objective: str = "OUTCOME_SALES",
                    daily_budget: float = 50.0) -> str:
    """Create a Meta campaign. Returns campaign_id ('' on failure)."""
    if not _live():
        _log.info("meta_dry_run op=create_campaign")
        cid = _next_dry_id("dry_meta")
    else:
        require_live_approval("meta")
        _ensure_api()
        obj = _call_with_guards("campaigns", lambda: _account().create_campaign(
            params={
                "name": name,
                "objective": objective,
                "status": "PAUSED",   # launched paused; budget flips it live
                "special_ad_categories": [],
            },
        ), attempts=1)
        cid = str(obj["id"])
    _log.info("meta_campaign_created id=%s", cid)
    return cid


@safe_call(default=False)
def pause_campaign(campaign_id: str) -> bool:
    """Pause a campaign. True only when it is paused: a real campaign that Meta
    was not asked to pause is still spending, so that is a failure."""
    if str(campaign_id).startswith("dry"):
        _log.info("meta_dry_run op=pause_campaign id=%s", campaign_id)
        ok = True
    elif not _live():
        _log.error("meta_pause_not_sent id=%s reason=meta_not_live", campaign_id)
        return False
    else:
        _ensure_api()
        _call_with_guards(campaign_id, lambda: Campaign(campaign_id).api_update(
            params={"status": "PAUSED"},
        ))
        ok = True
    _log.info("meta_campaign_paused id=%s ok=%s", campaign_id, ok)
    return ok


def _platform_daily_budget(ad_set_id: str) -> float | None:
    """The ad set's daily budget as Meta holds it, or None when it cannot be read."""
    try:
        obj = _call_with_guards(ad_set_id, lambda: AdSet(ad_set_id).api_get(fields=["daily_budget"]))
        return int(obj["daily_budget"]) / 100
    except Exception as exc:
        _log.warning("meta_budget_read_failed id=%s error_type=%s", ad_set_id, type(exc).__name__)
        return None


@safe_call(default=False)
def update_ad_set_budget(ad_set_id: str, new_budget: float, current_budget: float = 0.0) -> bool:
    """Update an ad set's daily budget for scaling winners — Meta's mirror
    of tiktok_ads.scale_budget(), same shape and same risk-gate treatment:
    only the incremental increase over *current_budget* is gated/recorded
    as new spend commitment; a scale-down/kill is never blocked."""
    if not (math.isfinite(new_budget) and math.isfinite(current_budget)):
        _log.warning("meta_budget_scale_refused id=%s reason=non_finite_budget", ad_set_id)
        return False
    delta = max(0.0, new_budget - current_budget)
    from backend.risk.gate import live_action_approved, spend_lock
    with spend_lock if delta > 0 else nullcontext():
        committed_delta = delta
        if not _is_dry_run() and delta > 0:
            from backend.risk.gate import check_spend
            gate = check_spend(delta)
            if not gate["allowed"]:
                _log.warning("meta_budget_scale_blocked_by_risk_gate id=%s reason=%s",
                            ad_set_id, gate["reason"])
                return False
            committed_delta = gate["adjusted_amount"]
            new_budget = current_budget + committed_delta

        if not _live():
            _log.info("meta_dry_run op=update_ad_set_budget id=%s", ad_set_id)
            ok = True
        else:
            _ensure_api()
            if not live_action_approved("meta", new_budget):
                # current_budget is our own record and can be stale, so a cut
                # is only a cut if Meta's budget says so.
                actual = _platform_daily_budget(ad_set_id)
                if actual is None or not 0 < new_budget <= actual:
                    _log.warning("meta_budget_scale_refused id=%s reason=not_a_verified_cut", ad_set_id)
                    return False
            _call_with_guards(ad_set_id, lambda: AdSet(ad_set_id).api_update(
                params={"daily_budget": int(round(new_budget * 100))},
            ))
            ok = True
        _log.info("meta_adset_budget_scaled id=%s budget=%s ok=%s", ad_set_id, new_budget, ok)
        if ok and not _is_dry_run() and committed_delta > 0:
            from backend.risk.gate import record_spend
            record_spend(committed_delta)

    return ok


@safe_call(default="")
def create_ad_set(campaign_id: str, name: str, daily_budget: float = 50.0,
                  targeting: dict | None = None) -> str:
    """Create an ad set under a campaign. Returns ad_set_id ('' on failure).

    *targeting* is Meta's raw targeting spec (geo_locations, age_min/max,
    interests, etc.) — omit it (the default) for the exact previous
    behavior (US-only, no age/interest targeting). Passing a category- or
    brand-specific spec (e.g. narrower geo + interest targeting for a pets
    or baby brand) is what backend.launch.channel_selector's category
    hook is meant to eventually feed.
    """
    if not _live():
        _log.info("meta_dry_run op=create_ad_set")
        asid = _next_dry_id("dry_meta")
    else:
        require_live_approval("meta", daily_budget)
        _ensure_api()
        params = {
            "name": name,
            "campaign_id": campaign_id,
            "daily_budget": int(round(daily_budget * 100)),  # Meta wants cents
            "billing_event": "IMPRESSIONS",
            "optimization_goal": "OFFSITE_CONVERSIONS",
            "targeting": targeting or {"geo_locations": {"countries": ["US"]}},
            "status": "PAUSED",
        }
        if pixel_id():  # what a website conversion is measured by
            params["promoted_object"] = {"pixel_id": pixel_id(), "custom_event_type": "PURCHASE"}
        obj = _call_with_guards("adsets", lambda: _account().create_ad_set(params=params), attempts=1)
        asid = str(obj["id"])
    _log.info("meta_adset_created id=%s", asid)
    return asid


def _creative_params(ad: dict) -> dict:
    headline = ad.get("headline", "")[:40]
    body = ad.get("body", "")[:280]
    link = ad.get("link_url", "")
    if not page_id():
        return {"title": headline, "body": body, "object_url": link}
    link_data = {"link": link, "name": headline, "message": body,
                 "call_to_action": {"type": "SHOP_NOW", "value": {"link": link}}}
    image = os.getenv("META_AD_IMAGE_URL", "").strip()
    if image.startswith("https://"):
        link_data["picture"] = image
    return {"name": ad.get("name") or headline,
            "object_story_spec": {"page_id": page_id(), "link_data": link_data}}


def _ad_params(ad_set_id: str, name: str, creative_id: str) -> dict:
    return {
        "name": name,
        "adset_id": ad_set_id,
        "creative": {"creative_id": creative_id},
        "status": "PAUSED",
    }


@safe_call(default="")
def create_ad(ad_set_id: str, name: str, headline: str = "",
              body: str = "", link_url: str = "") -> str:
    """Create an ad within an ad set. Returns ad_id ('' on failure)."""
    if not _live():
        _log.info("meta_dry_run op=create_ad")
        ad_id = _next_dry_id("dry_meta")
    else:
        require_live_approval("meta")
        _ensure_api()
        creative = _call_with_guards("adcreatives", lambda: _account().create_ad_creative(
            params=_creative_params({"headline": headline, "body": body, "link_url": link_url}),
        ), attempts=1)
        obj = _call_with_guards("ads", lambda: _account().create_ad(
            params=_ad_params(ad_set_id, name, str(creative["id"])),
        ), attempts=1)
        ad_id = str(obj["id"])
    _log.info("meta_ad_created id=%s", ad_id)
    return ad_id


@safe_call(default=list)
def create_ads_batch(ad_set_id: str, ads: list[dict]) -> list[str]:
    """Create multiple ads in two Graph API batch requests: creatives, then ads.

    Each item in ``ads`` is {"name", "headline", "body", "link_url"}.
    Returns ad_ids in the same order as ``ads``; a failed sub-request
    yields "" at that position rather than dropping it (callers zip this
    against ``ads`` by index).

    Uses the SDK's batch support (``FacebookAdsApi.new_batch()`` +
    per-request success callbacks) instead of separate requests per ad.
    An ad whose creative failed is not attempted. Falls back to sequential
    create_ad() calls in dry-run mode, where there's no network cost to
    save.
    """
    if not ads:
        return []
    if not _live():
        return [create_ad(ad_set_id, name=a.get("name", ""),
                          headline=a.get("headline", ""), body=a.get("body", ""),
                          link_url=a.get("link_url", "")) for a in ads]

    require_live_approval("meta")
    _ensure_api()
    def run_batch(label: str, queue: dict[int, tuple]) -> dict[int, str]:
        """Send {position: (create method, params)} as one request; {position: new id}."""
        ids: dict[int, str] = {}
        batch = FacebookAdsApi.get_default_api().new_batch()
        for i, (create, params) in queue.items():
            create(params=params, batch=batch,
                   success=lambda response, i=i: ids.update({i: str(response.json().get("id", ""))}))
        if queue:
            _call_with_guards(label, batch.execute, cost_usd=0.001 * len(queue), attempts=1)
        return {i: new_id for i, new_id in ids.items() if new_id}

    account = _account()
    creatives = run_batch("batch_adcreatives", {
        i: (account.create_ad_creative, _creative_params(ad)) for i, ad in enumerate(ads)})
    created = run_batch("batch_ads", {
        i: (account.create_ad, _ad_params(ad_set_id, ads[i].get("name", ""), creative_id))
        for i, creative_id in creatives.items()})
    results = [created.get(i, "") for i in range(len(ads))]
    _log.info("meta_ads_batch_created count=%d", sum(1 for a in results if a))
    return results


def get_ad_spend(last_n_minutes=60):
    now = datetime.datetime.now(datetime.UTC)
    since = now - datetime.timedelta(minutes=last_n_minutes)

    # fallback if credentials are missing or request fails
    fallback_campaigns = [
        {"campaign_id": "camp_1", "spend": 50.0},
        {"campaign_id": "camp_2", "spend": 40.0},
        {"campaign_id": "camp_3", "spend": 30.0},
    ]
    campaigns = fallback_campaigns
    source = "fallback"

    if ACCESS_TOKEN and AD_ACCOUNT_ID and FacebookAdsApi is not None:
        try:
            _ensure_api()
            insights = _call_with_guards("insights", lambda: _account().get_insights(
                fields=["campaign_id", "spend"],
                params={
                    "level": "campaign",
                    "time_range": {"since": since.date().isoformat(), "until": now.date().isoformat()},
                },
            ))
            parsed = []
            for row in insights:
                campaign_id = row["campaign_id"] if "campaign_id" in row else None
                spend = float(row["spend"]) if "spend" in row else 0.0
                if campaign_id:
                    parsed.append({"campaign_id": campaign_id, "spend": spend})
            if parsed:
                campaigns = parsed
                source = "live"
        except (KeyboardInterrupt, SystemExit):
            raise
        except Exception:
            campaigns = fallback_campaigns
            source = "fallback"

    total_spend = sum(c["spend"] for c in campaigns)

    return {
        "campaigns": campaigns,
        "total_spend": total_spend,
        "since": since.isoformat(),
        "until": now.isoformat(),
        # "fallback" = the built-in placeholder figures above, not real
        # spend; callers that record or act on spend must skip them.
        "source": source,
    }


def get_campaign_lifetime_insights(campaign_ids: list[str]) -> dict[str, dict] | None:
    """Lifetime totals per campaign: {campaign_id: {spend, clicks, impressions}}.

    Lifetime figures (date_preset=maximum) are cumulative, so callers turn
    them into increments with campaign_metrics.record_lifetime_totals and
    never add two readings together. Returns None when Meta isn't live or
    the call fails — never placeholder numbers.
    """
    ids = [str(c) for c in campaign_ids or [] if c and not str(c).startswith("dry")]
    if not ids or not _live():
        return None
    try:
        _ensure_api()
        insights = _call_with_guards("insights_lifetime", lambda: _account().get_insights(
            fields=["campaign_id", "spend", "clicks", "impressions"],
            params={
                "level": "campaign",
                "date_preset": "maximum",
                "filtering": [{"field": "campaign.id", "operator": "IN", "value": ids}],
            },
        ))
        out: dict[str, dict] = {}
        for row in insights:
            cid = str(row["campaign_id"]) if "campaign_id" in row else ""
            if not cid:
                continue
            out[cid] = {
                "spend": float(row["spend"]) if "spend" in row else 0.0,
                "clicks": int(float(row["clicks"])) if "clicks" in row else 0,
                "impressions": int(float(row["impressions"])) if "impressions" in row else 0,
            }
        # A campaign with no delivery yet has no insights row: it spent 0.
        for cid in ids:
            out.setdefault(cid, {"spend": 0.0, "clicks": 0, "impressions": 0})
        reads = load_json(state_path(_SPEND_READS), default={}) or {}
        save_json_atomic(state_path(_SPEND_READS), {**reads, **dict.fromkeys(ids, time.time())})
        return out
    except (KeyboardInterrupt, SystemExit):
        raise
    except Exception as exc:
        _log.warning("meta_lifetime_insights_failed error=%s", exc)
        return None


def last_spend_read(campaign_id: str) -> float:
    """When Meta last answered with this campaign's spend; 0.0 if it never did."""
    reads = load_json(state_path(_SPEND_READS), default={}) or {}
    return float(reads.get(str(campaign_id), 0.0) or 0.0)
