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
import os
import threading
from typing import Any

from filelock import FileLock, Timeout

_log = logging.getLogger(__name__)

_LOCK_WAIT_S = 60.0


class _SpendLock:
    """A reentrant lock across threads and processes: the API and the orchestrator
    share one spend log. If the other processes can't be kept out, entering still
    works, so dry runs go on, but check_spend then refuses."""

    def __init__(self) -> None:
        self._thread = threading.RLock()
        self._depth = 0
        self._file: FileLock | None = None

    def __enter__(self) -> "_SpendLock":
        self._thread.acquire()
        try:
            if self._depth == 0:
                self._file = self._lock_file()
            self._depth += 1
        except BaseException:
            self._thread.release()
            raise
        return self

    def __exit__(self, *exc: object) -> None:
        try:
            self._depth -= 1
            if self._depth == 0 and self._file is not None:
                held, self._file = self._file, None
                held.release()
        finally:
            self._thread.release()

    @staticmethod
    def _lock_file() -> FileLock | None:
        try:
            from backend.core.persistence import state_path
            path = os.path.abspath(state_path("spend_gate.lock"))
            os.makedirs(os.path.dirname(path), exist_ok=True)
            lock = FileLock(path, timeout=_LOCK_WAIT_S, mode=0o666)
            lock.acquire()  # the system frees it if this process dies
            return lock
        except (Timeout, OSError) as exc:
            _log.error("spend_lock_unavailable error_type=%s", type(exc).__name__)
            return None

    @property
    def unshared(self) -> bool:
        """Whether this thread holds it without keeping other processes out."""
        if not self._thread.acquire(blocking=False):
            return False  # another thread holds it, so this one does not
        try:
            return self._depth > 0 and self._file is None
        finally:
            self._thread.release()


# Live paths hold this from check_spend to record_spend, so two of them cannot
# both see the same headroom.
spend_lock = _SpendLock()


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


def live_action_approved() -> bool:
    """No approval step exists yet, so no live ad launch or scale-up is approved.

    Replace the body with a lookup that binds a recorded human approval to the
    action. Do not turn it into a flag or an environment variable.
    """
    return False


def require_live_approval() -> None:
    """Call before any platform write that creates ads or raises a budget."""
    if not live_action_approved():
        raise RuntimeError(NOT_APPROVED)


def check_spend(proposed_amount: float) -> dict[str, Any]:
    """Gate a real-money launch or scale-up: the caps in check_caps, then
    approval. Pausing and budget cuts do not come through here."""
    if spend_lock.unshared:
        return {"allowed": False, "adjusted_amount": 0.0,
                "reason": "spend_lock_unavailable", "triggered_cap": "lock"}
    verdict = check_caps(proposed_amount)
    if verdict["allowed"] and not live_action_approved():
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
    result_allowed = override.allowed
    adjusted = override.adjusted_budget
    reason = override.reason
    triggered = override.triggered_cap
    if result_allowed:
        # Owner's rule: real spend per 24h never exceeds the profit-based
        # cap ($10 base, growing at 15% of realised profit). Applied on top
        # of the engine's own (much higher) static cap.
        try:
            from backend.risk.profit_budget import daily_cap
            cap = daily_cap()
        except Exception:
            cap = 10.0
        # Spend already committed per day: the 24h spend log (every launch)
        # plus the daily budgets of real dropship campaigns still running
        # that the log does not hold. A campaign launched yesterday keeps
        # spending its budget today even though its launch has left the log.
        used = engine.today_spend()
        try:
            from backend.dropship.launch_policy import committed_daily_budget, logged_daily_budget
            used += max(0.0, committed_daily_budget() - logged_daily_budget())
            used = max(used, committed_daily_budget())
        except ImportError:
            pass
        except Exception:
            used = max(used, cap)  # what is already running is unknown: allow no more
        remaining = cap - used
        if remaining <= 0:
            result_allowed, adjusted = False, 0.0
            reason = f"Profit-based daily cap reached ({cap:.2f})"
            triggered = "profit_budget"
        elif adjusted > remaining:
            adjusted = round(remaining, 2)
            reason = f"Capped by profit-based daily cap (remaining={remaining:.2f} of {cap:.2f})"
            triggered = "profit_budget"
    if not result_allowed or adjusted < proposed_amount:
        _log.warning("risk_gate proposed=%.2f allowed=%s adjusted=%.2f reason=%s",
                    proposed_amount, result_allowed, adjusted, reason)
    return {
        "allowed": result_allowed,
        "adjusted_amount": adjusted,
        "reason": reason,
        "triggered_cap": triggered,
    }


def record_spend(amount: float) -> None:
    """Record real (non-dry-run) spend that actually went live. No-op for
    non-positive amounts (a paused/killed campaign frees budget, it
    doesn't spend more)."""
    if amount <= 0:
        return
    _engine().record_spend(amount)
