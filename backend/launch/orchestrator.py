"""backend.launch.orchestrator — turn a built product into live campaigns.

Reuses the existing platform integrations (backend.integrations.tiktok_ads,
backend.integrations.meta_ads_client) — both dry-run safe by default — and
splits the daily budget across the requested platforms.

Per-platform failure is isolated: one platform erroring never blocks the
others, and the summary reports exactly what went live where.
"""
from __future__ import annotations

import logging
from typing import Any

_log = logging.getLogger(__name__)


def _platform_is_live(platform: str) -> bool:
    if platform == "tiktok":
        from backend.integrations import tiktok_ads
        return not tiktok_ads._DRY_RUN
    if platform == "meta":
        from backend.integrations import meta_ads_client as meta
        return not meta._is_dry_run()
    return False


def _live_stage_refusal(build: dict[str, Any],
                        platforms: tuple[str, ...]) -> dict[str, Any] | None:
    """Never spend real money on a half-live setup: if any ad platform is
    live, every money stage (store page, checkout, supplier quotes and
    orders, fulfillment) must be live too and the page must be public
    https. Returns an error result to hand back, or None when it's safe."""
    if not any(_platform_is_live(p) for p in platforms):
        return None
    from backend.dropship.launch_policy import live_readiness
    product = build.get("product", "unknown")
    problems = live_readiness((build.get("page") or {}).get("url", ""))
    if not problems:
        return None
    _log.warning("launch_refused_live_stage_mismatch product=%s problems=%s",
                 product, ",".join(problems))
    return {"status": "error", "product": product, "campaigns": [],
            "total_budget": 0.0, "reason": "live_stage_mismatch:" + ",".join(problems)}


def launch_product(
    build: dict[str, Any],
    budget_daily: float = 50.0,
    platforms: tuple[str, ...] = ("tiktok", "meta"),
) -> dict[str, Any]:
    """Launch campaigns for a built product (output of build_product()).

    Returns {status, product, campaigns: [{platform, campaign_id, ...}], total_budget}.
    status is "ok" if at least one platform launched, else "error".
    """
    from backend.risk.gate import check_spend, record_spend, spend_lock
    from backend.launch.channel_selector import select_weights

    product = build.get("product", "unknown")
    page_url = (build.get("page") or {}).get("url", "")
    ad_copy = build.get("ad_copy") or {}

    brand = None
    try:
        from backend.commerce.brands import brand_registry
        brand = brand_registry.get(build.get("brand_id", ""))
    except Exception:
        pass
    weights = select_weights(platforms, brand=brand)

    refusal = _live_stage_refusal(build, platforms)
    if refusal:
        return refusal

    campaigns: list[dict[str, Any]] = []
    with spend_lock:
        for platform in platforms:
            budget = round(budget_daily * weights[platform], 2)
            live = _platform_is_live(platform)

            # Only real (non-dry-run) spend passes through the risk gate — a
            # dry-run launch never actually spends, so gating it would just be
            # noise, and recording it would corrupt today_spend() with fake data.
            if live:
                gate = check_spend(budget)
                if not gate["allowed"]:
                    campaigns.append({"platform": platform, "status": "error",
                                      "error": f"risk_gate_blocked: {gate['reason']}"})
                    continue
                budget = gate["adjusted_amount"]

            try:
                if platform == "tiktok":
                    result = _launch_tiktok(product, page_url, budget, ad_copy.get("tiktok") or {})
                elif platform == "meta":
                    result = _launch_meta(product, page_url, budget, ad_copy.get("meta") or {})
                else:
                    _log.debug("launch_unknown_platform platform=%s", platform)
                    continue
                campaigns.append(result)
                if live and result.get("status") == "live":
                    record_spend(budget)
            except Exception as exc:
                _log.exception("launch_platform_failed platform=%s product=%s", platform, product)
                campaigns.append({"platform": platform, "status": "error", "error": str(exc)})


    live_campaigns = [c for c in campaigns if c.get("status") == "live"]
    return {
        "status": "ok" if live_campaigns else "error",
        "product": product,
        "campaigns": campaigns,
        "live_count": len(live_campaigns),
        "total_budget": round(sum(c.get("budget", 0.0) for c in live_campaigns), 2),
    }


def launch_product_tx(
    build: dict[str, Any],
    budget_daily: float = 50.0,
    platforms: tuple[str, ...] = ("tiktok", "meta"),
    atomic: bool = False,
) -> dict[str, Any]:
    """Coordinated launch through the orchestration framework.

    Unlike launch_product(): health-gates platforms before spending,
    re-allocates an unhealthy platform's budget to healthy ones, launches
    in parallel, journals every phase to the event store, and (atomic=True)
    pauses live campaigns when a sibling platform fails.
    """
    from backend.orchestration.transaction import LaunchTransaction

    refusal = _live_stage_refusal(build, platforms)
    if refusal:
        return refusal

    tx = LaunchTransaction(atomic=atomic).execute(
        build, budget_daily=budget_daily, platforms=platforms)
    live = [c for c in tx.campaigns if c.get("status") == "live"]
    return {
        "status": "ok" if tx.status in ("ok", "partial") else "error",
        "tx_status": tx.status,
        "workflow_id": tx.workflow_id,
        "product": build.get("product", "unknown"),
        "campaigns": tx.campaigns,
        "live_count": len(live),
        "total_budget": tx.total_budget,
        "skipped_platforms": tx.skipped_platforms,
        "compensated": tx.compensated,
    }


def _launch_tiktok(product: str, page_url: str, budget: float,
                   copy: dict[str, Any]) -> dict[str, Any]:
    from backend.integrations import tiktok_ads

    video_ids = tiktok_ads.usable_video_ids(copy.get("video_ids"))
    # Never create a paid campaign around placeholder creative ids.
    if not tiktok_ads._DRY_RUN and not video_ids:
        return {"platform": "tiktok", "status": "error", "error": "video_ids_required"}

    campaign_id = tiktok_ads.create_campaign(
        name=f"ds_{product[:40]}_tiktok", budget=budget)
    if not campaign_id:
        return {"platform": "tiktok", "status": "error", "error": "campaign_create_failed"}

    hooks = copy.get("hooks") or [f"Meet the {product}"]
    angles = copy.get("angles") or ["problem-solution"]
    ad_specs = [
        {
            "creative_id": video_ids[i % len(video_ids)] if video_ids else f"ds_{product[:30]}_{i}",
            "name": f"ad_{product[:30]}_{i}",
            "hook": hook,
            "angle": angles[i % len(angles)],
        }
        for i, hook in enumerate(hooks[:3])
    ]
    adgroup_id, ad_ids = "", []
    try:
        adgroup_id = tiktok_ads.create_ad_group(
            campaign_id, name=f"ag_{product[:40]}", daily_budget=budget)
        ad_ids = [aid for aid in tiktok_ads.create_ads_batch(adgroup_id, ad_specs) if aid]
    except Exception as exc:
        # The campaign exists, so it must still be reported.
        _log.error("tiktok_launch_incomplete campaign_id=%s error_type=%s", campaign_id, type(exc).__name__)
    # A campaign with no ads must not stay enabled; pausing only reduces spend.
    paused = None if ad_ids else bool(tiktok_ads.pause_campaign(campaign_id))

    return {
        "platform": "tiktok",
        "status": "live" if ad_ids else "error",
        **({} if ad_ids else {"error": "no_ads_created", "paused": paused}),
        "campaign_id": campaign_id,
        "adgroup_id": adgroup_id,
        "ad_ids": ad_ids,
        "budget": budget,
        "hook": hooks[0],
        "angle": angles[0],
    }


def _launch_meta(product: str, page_url: str, budget: float,
                 copy: dict[str, Any]) -> dict[str, Any]:
    from backend.integrations import meta_ads_client as meta

    campaign_id = meta.create_campaign(
        name=f"ds_{product[:40]}_meta", daily_budget=budget)
    if not campaign_id:
        return {"platform": "meta", "status": "error", "error": "campaign_create_failed"}

    headlines = copy.get("headlines") or [f"{product} — Shop Now"]
    hooks = copy.get("hooks") or [f"Meet the {product}"]
    angles = copy.get("angles") or ["problem-solution"]
    ad_specs = [
        {
            "name": f"ad_{product[:30]}_{i}",
            "headline": headline,
            "body": hooks[i % len(hooks)],
            "link_url": page_url,
        }
        for i, headline in enumerate(headlines[:3])
    ]
    ad_set_id, ad_ids = "", []
    try:
        ad_set_id = meta.create_ad_set(campaign_id, name=f"as_{product[:40]}",
                                       daily_budget=budget)
        ad_ids = [aid for aid in meta.create_ads_batch(ad_set_id, ad_specs) if aid]
    except Exception as exc:
        # The campaign exists, so it must still be reported.
        _log.error("meta_launch_incomplete campaign_id=%s error_type=%s", campaign_id, type(exc).__name__)
    paused = None if ad_ids else bool(meta.pause_campaign(campaign_id))

    return {
        "platform": "meta",
        "status": "live" if ad_ids else "error",
        **({} if ad_ids else {"error": "no_ads_created", "paused": paused}),
        "campaign_id": campaign_id,
        "adgroup_id": ad_set_id,
        "ad_ids": ad_ids,
        "budget": budget,
        "hook": hooks[0],
        "angle": angles[0],
    }
