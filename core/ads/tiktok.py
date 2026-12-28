"""core.ads.tiktok — TikTok Ads API connector."""
from __future__ import annotations

import math
from typing import Any

# Modes in which TikTok treats ``budget`` as a hard ceiling.
_BINDING_MODES = ("BUDGET_MODE_DAY", "BUDGET_MODE_TOTAL")


def create_campaign(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Create a TikTok Ads campaign.

    Parameters
    ----------
    token:
        TikTok Ads API access token.
    payload:
        Campaign creation payload per the TikTok Marketing API spec. It must
        hold a positive ``budget`` that binds the campaign; the budget is cut
        to what is left of the daily spend cap.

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

    url = "https://business-api.tiktok.com/open_api/v1.3/campaign/create/"
    headers = {"Access-Token": token}
    budget = payload.get("budget")
    mode = payload.get("budget_mode", "BUDGET_MODE_DAY")
    if type(budget) not in (int, float) or not math.isfinite(budget) or mode not in _BINDING_MODES:
        return {"error": "budget_unknown"}
    with spend_lock:
        gate = check_spend(budget)
        if not gate["allowed"]:
            return {"error": f"risk_gate_blocked: {gate['reason']}"}
        budget = gate["adjusted_amount"]
        payload = {**payload, "budget": budget, "budget_mode": mode}
        try:
            result = requests.post(url, json=payload, headers=headers, timeout=10).json()
        except Exception as exc:
            record_spend(budget)  # no readable answer: the campaign may exist
            return {"error": str(exc)}
        if not (isinstance(result, dict) and result.get("code")):  # a non-zero code is a refusal
            record_spend(budget)
        return result
