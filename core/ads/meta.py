"""core.ads.meta — Meta (Facebook) Ads API connector."""
from __future__ import annotations

import math
from typing import Any


def create_ad(
    account_id: str, token: str, payload: dict[str, Any],
    daily_budget: float | None = None,
) -> dict[str, Any]:
    """Create a Meta Ads ad object.

    Parameters
    ----------
    account_id:
        Meta Ads account ID (without the ``act_`` prefix).
    token:
        Facebook access token.
    payload:
        Ad creation payload per the Graph API spec.
    daily_budget:
        Daily budget in USD of the ad set the ad will run in. An ad carries no
        budget of its own, so the ad is refused when this is unknown or does
        not fit in what is left of the daily spend cap.

    Returns
    -------
    dict
        API response dict, or an error dict when the request fails.
    """
    from backend.risk.gate import (
        NOT_APPROVED, check_spend, live_action_approved, record_spend, spend_lock,
    )
    if not live_action_approved():
        return {"error": NOT_APPROVED}

    try:
        import requests  # type: ignore[import]
    except ImportError:
        return {"error": "requests not installed"}

    url = f"https://graph.facebook.com/v18.0/{account_id}/ads"
    if type(daily_budget) not in (int, float) or not math.isfinite(daily_budget):
        return {"error": "budget_unknown"}
    with spend_lock:
        gate = check_spend(daily_budget)
        if not gate["allowed"] or gate["adjusted_amount"] < daily_budget:
            return {"error": f"risk_gate_blocked: {gate['reason']}"}
        try:
            result = requests.post(url, data=payload, timeout=10).json()
        except Exception as exc:
            record_spend(daily_budget)  # no readable answer: the ad may exist
            return {"error": str(exc)}
        if not (isinstance(result, dict) and result.get("error")):
            record_spend(daily_budget)
        return result
