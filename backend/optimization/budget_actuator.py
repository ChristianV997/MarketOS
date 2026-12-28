"""Hard execution boundary for legacy automatic campaign budget decisions.

No legacy record binds verified client/account/campaign scope, receipts,
refunds, variable costs, advertising spend and approval. So nothing that
would raise spend leaves this module, whatever the live flag or a decision's
own approval fields say. Pauses and budget cuts only reduce spend and are
actuated as before: the platform clients accept a cut only when the budget
read back from the platform is at least the new one.

A future authoritative scoped-evidence resolver and canonical Approval Ledger
integration are required for increases; proposal flags are not authority.
"""
from __future__ import annotations

import logging
import math
import os
from typing import Any

_log = logging.getLogger(__name__)

_INCREASE_REFUSED = "verified_campaign_economics_and_approval_required"
_ADVISORY_MODES = ("shadow_simulation", "reviewed_campaign_advisory")


def live() -> bool:
    """Whether BUDGET_APPLY_LIVE asks for decisions to reach the platforms."""
    return os.getenv("BUDGET_APPLY_LIVE", "false").lower() == "true"


def refusal_reason(decision: dict[str, Any]) -> str | None:
    """Why this decision may not change a campaign, or None if it may.

    Judged on the budgets, not the action label: only a pause or a budget that
    does not exceed the current one is allowed, and a "scale_up" must be
    strictly lower (the daily ceiling cutting an oversized campaign).
    """
    if decision.get("decision_mode") in _ADVISORY_MODES or "measurement_scope" in decision:
        return "advisory_only"
    action = decision.get("action", "maintain")
    if action == "kill":
        return None
    new, current = decision.get("new_budget"), decision.get("current_budget")
    if not all(isinstance(v, (int, float)) and math.isfinite(v) for v in (new, current)):
        return _INCREASE_REFUSED
    if new > current or (action == "scale_up" and new == current):
        return _INCREASE_REFUSED
    return None


def apply_decision(decision: dict[str, Any], adgroup_id: str = "") -> dict[str, Any]:
    """Actuate one spend-reducing decision against its real platform.

    *adgroup_id* is the Meta ad-set id (Meta's budget lives on the ad set,
    not the campaign) — required for a budget cut on Meta, unused for TikTok
    (whose budget lives on the campaign) and for kill (Meta pauses at the
    campaign level). Never raises; always returns a result dict with a
    "status" key.
    """
    action = decision.get("action", "maintain")
    platform = decision.get("platform", "")
    campaign_id = decision.get("campaign_id", "")
    result = {"campaign_id": campaign_id, "action": action}

    if action == "maintain" or not campaign_id:
        return {**result, "status": "skipped"}
    if platform not in ("tiktok", "meta"):
        return {**result, "status": "error", "error": f"unknown_platform:{platform}"}
    if action not in ("kill", "scale_up", "scale_down"):
        return {**result, "status": "error", "error": "unknown_action"}
    reason = refusal_reason(decision)
    if reason:
        return {**result, "status": "blocked", "reason": reason}

    try:
        if action == "kill":
            ok = _pause(platform, campaign_id)
        else:
            if platform == "meta" and not adgroup_id:
                return {**result, "status": "error", "error": "missing_adgroup_id"}
            ok = _scale(platform, campaign_id, adgroup_id,
                        decision["new_budget"], decision["current_budget"])
        return {**result, "status": "ok" if ok else "error"}
    except Exception as exc:
        _log.error("budget_actuation_failed campaign=%s platform=%s action=%s error=%s",
                   campaign_id, platform, action, exc, exc_info=True)
        return {**result, "status": "error", "error": str(exc)}


def _launched_for_real(campaign_id: str) -> bool:
    """Whether the launch records hold this as a campaign that is running for real."""
    try:
        from backend.optimization.campaign_ranking import running_campaigns
        return campaign_id in running_campaigns()
    except Exception as exc:
        _log.warning("launch_records_unreadable error_type=%s", type(exc).__name__)
        return True  # unknown: don't claim it was paused


def _pause(platform: str, campaign_id: str) -> bool:
    if platform == "tiktok":
        from backend.integrations import tiktok_ads
        # In dry-run the client answers without asking TikTok, so a real campaign is still spending.
        if tiktok_ads._DRY_RUN and _launched_for_real(campaign_id):
            _log.error("tiktok_pause_not_sent campaign=%s reason=tiktok_dry_run", campaign_id)
            return False
        return tiktok_ads.pause_campaign(campaign_id)
    from backend.integrations import meta_ads_client as meta
    return meta.pause_campaign(campaign_id)


def _scale(platform: str, campaign_id: str, adgroup_id: str,
           new_budget: float, current_budget: float) -> bool:
    if platform == "tiktok":
        from backend.integrations import tiktok_ads
        return tiktok_ads.scale_budget(campaign_id, new_budget, current_budget=current_budget)
    from backend.integrations import meta_ads_client as meta
    return meta.update_ad_set_budget(adgroup_id, new_budget, current_budget=current_budget)


def apply_decisions_live(decisions: list[dict[str, Any]],
                         adgroup_ids: dict[str, str] | None = None) -> dict[str, Any]:
    """Actuate every allowed decision. *adgroup_ids* maps campaign_id -> Meta
    ad-set id, for decisions whose platform is "meta". Returns a summary dict."""
    adgroup_ids = adgroup_ids or {}
    results = [
        apply_decision(d, adgroup_id=adgroup_ids.get(d.get("campaign_id", ""), ""))
        for d in decisions
    ]
    return {
        "status": "ok", "total": len(results),
        "applied": sum(r["status"] == "ok" for r in results),
        "errors": sum(r["status"] == "error" for r in results),
        "blocked": sum(r["status"] == "blocked" for r in results),
        "results": results,
    }
