"""backend.risk.gate — the one choke point real ad spend passes through
before it reaches a platform API.

Before this module, GlobalRiskEngine (core/risk/global_risk_engine.py) had
a real kill switch, daily-spend cap, and drawdown check — but nothing in
the money-spending path ever called record_spend() (so today_spend() was
permanently 0.0 and the cap could never fire) or enforce() (so
POST /risk/kill_switch had no effect on anything that actually spends).

Call check_spend(amount) before any real (non-dry-run) campaign
create/scale call; if not allowed, skip the call entirely rather than
hitting the platform API. Call record_spend(amount) once that call
actually succeeds, so today_spend() reflects reality. Both are no-ops-safe
to call unconditionally — check_spend defaults to "allowed" and
record_spend on a non-positive amount is a no-op — but callers should only
invoke them on the LIVE branch (dry-run spend is not real spend and must
never be recorded).
"""
from __future__ import annotations

import logging
import threading
from typing import Any

from backend.risk.live_grant import current_grant

_log = logging.getLogger(__name__)

# Live paths hold this from check_spend to record_spend, so two of them cannot
# both see the same headroom. It covers one process, like the spend log itself.
spend_lock = threading.RLock()


def _engine():
    from core.risk.global_risk_engine import global_risk_engine
    return global_risk_engine


def _capital_context() -> tuple[float, float]:
    """(current_capital, peak_capital) from the shared system state.

    Falls back to (0.0, 0.0) when the API process's state isn't reachable
    (e.g. a standalone script) — enforce() treats that as "no drawdown
    signal" rather than raising, so the gate degrades to daily-cap/kill-switch
    only rather than failing spend checks outright.
    """
    try:
        from backend.api import _state, _current_peak_capital
        return float(_state.capital), float(_current_peak_capital())
    except Exception:
        return 0.0, 0.0


NOT_APPROVED = "live_action_not_approved"


def live_action_approved(platform: str | None = None, daily_budget: float | None = None) -> bool:
    """Whether the operator's grant (``backend.risk.live_grant``) covers this platform write.

    A caller that names no platform is never approved, so only writes that say where the money goes can pass.
    A write that carries a budget must give it, and it must not exceed the grant's daily maximum.
    Do not turn this into a flag or an environment variable.
    """
    if platform is None:
        return False
    grant = current_grant()
    if grant is None or platform not in grant.platforms:
        return False
    if daily_budget is not None and not 0 < daily_budget <= grant.max_daily_budget:
        return False
    _log.warning("live_grant used platform=%s daily_budget=%s granted_by=%s", platform, daily_budget, grant.granted_by)
    return True


def spend_approved(total_today: float) -> bool:
    """Whether the operator's grant covers this much recorded daily spend, on any platform.

    The platform write still asks ``live_action_approved`` for its own platform.
    """
    grant = current_grant()
    return grant is not None and total_today <= grant.max_daily_budget


def require_live_approval(platform: str | None = None, daily_budget: float | None = None) -> None:
    """Call before any platform write that creates ads or raises a budget."""
    if not live_action_approved(platform, daily_budget):
        raise RuntimeError(NOT_APPROVED)


def check_spend(proposed_amount: float) -> dict[str, Any]:
    """Gate a real-money launch or scale-up: the caps in check_caps, then the grant's
    daily maximum across what has already been recorded today. The platform write
    still asks for approval itself. Pausing and budget cuts do not come through here."""
    verdict = check_caps(proposed_amount)
    if not verdict["allowed"]:
        return verdict
    if not spend_approved(_engine().today_spend() + verdict["adjusted_amount"]):
        _log.warning("risk_gate proposed=%.2f allowed=False reason=%s", proposed_amount, NOT_APPROVED)
        return {"allowed": False, "adjusted_amount": 0.0,
                "reason": NOT_APPROVED, "triggered_cap": "approval"}
    return verdict


def check_caps(proposed_amount: float) -> dict[str, Any]:
    """Check an amount against the kill switch, drawdown, and daily-spend cap,
    without asking for approval. Only for proposals and simulations that spend
    nothing. Returns {allowed, adjusted_amount, reason, triggered_cap} —
    adjusted_amount may be lower than proposed_amount if it was capped down to
    what's left of the daily budget."""
    # A zero budget would reach a platform client as "use the default budget".
    if not proposed_amount > 0:
        return {"allowed": False, "adjusted_amount": 0.0,
                "reason": "non_positive_budget", "triggered_cap": "budget"}
    engine = _engine()
    current_capital, peak_capital = _capital_context()
    override = engine.enforce(
        proposed_budget=proposed_amount,
        current_capital=current_capital,
        peak_capital=peak_capital,
    )
    if not override.allowed or override.adjusted_budget < proposed_amount:
        _log.warning("risk_gate proposed=%.2f allowed=%s adjusted=%.2f reason=%s",
                    proposed_amount, override.allowed, override.adjusted_budget,
                    override.reason)
    return {
        "allowed": override.allowed,
        "adjusted_amount": override.adjusted_budget,
        "reason": override.reason,
        "triggered_cap": override.triggered_cap,
    }


def record_spend(amount: float) -> None:
    """Record real (non-dry-run) spend that actually went live. No-op for
    non-positive amounts (a paused/killed campaign frees budget, it
    doesn't spend more)."""
    if amount <= 0:
        return
    _engine().record_spend(amount)
