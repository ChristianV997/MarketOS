"""Hard execution boundary for legacy automatic campaign budget proposals.

No legacy record binds verified client/account/campaign scope, receipts,
refunds, variable costs, advertising spend and approval. The automatic
actuator therefore fails closed, even when the global flag requests live
mode. A future authoritative scoped-evidence resolver and canonical Approval
Ledger integration are required; proposal flags are not authority.
"""
from __future__ import annotations

import os
from typing import Any


def live() -> bool:
    """Whether live mode was requested, not whether it was authorized."""
    return os.getenv("BUDGET_APPLY_LIVE", "false").lower() == "true"


def apply_decision(decision: dict[str, Any], adgroup_id: str = "") -> dict[str, Any]:
    """Retain the existing automatic actuator entrypoint without live writes."""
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
    return {**result, "status": "blocked", "reason": "verified_campaign_economics_and_approval_required"}


def apply_decisions_live(decisions: list[dict[str, Any]],
                         adgroup_ids: dict[str, str] | None = None) -> dict[str, Any]:
    """Review requested actions at the fail-closed automatic boundary."""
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
