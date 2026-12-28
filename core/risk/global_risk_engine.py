"""Global Risk Engine — hard caps, central kill-switch, and risk-agent override.

All budget actions produced by agents are filtered through this engine before
being applied.  The engine maintains:

* max_daily_spend — absolute spend ceiling for a rolling 24-hour window
* max_drawdown    — maximum peak-to-trough capital loss allowed
* kill_switch     — boolean flag that vetoes all non-zero budget actions

Usage::

    engine = GlobalRiskEngine()

    # gate a proposed budget change
    safe_budget = engine.enforce(proposed_budget, current_capital, peak_capital, today_spend)

    # activate emergency stop
    engine.activate_kill_switch(reason="manual override")

    # clear after investigation
    engine.deactivate_kill_switch()

A second, local halt switch needs no API or identity provider: a non-empty
``MARKETOS_KILL_SWITCH`` (other than 0/false/no/off), or a file at
``state/KILL_SWITCH`` (``MARKETOS_KILL_SWITCH_FILE`` overrides the path).  It is
read at check time and can only halt: nothing in it, and no API call, turns an
active switch off.
"""
from __future__ import annotations

import contextlib
import logging
import os
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from backend.core.persistence import state_path
from backend.risk.config import (
    BASE_MAX_DRAWDOWN, BASE_MAX_DAILY_SPEND, DEFAULT_INITIAL_CAPITAL,
    risk_adaptive_live, adaptive_max_drawdown, adaptive_max_daily_spend,
)

_log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Risk override result
# ---------------------------------------------------------------------------


@dataclass
class RiskOverride:
    """Result of a risk-engine enforcement check."""
    allowed: bool
    adjusted_budget: float
    reason: str
    triggered_cap: str = ""  # e.g. "kill_switch", "daily_spend", "drawdown"


# ---------------------------------------------------------------------------
# Local halt switch
# ---------------------------------------------------------------------------


def _local_halt_reason() -> str:
    """Why the local halt switch is on, or "" when it is off.  Errors mean on."""
    try:
        if os.environ.get("MARKETOS_KILL_SWITCH", "").strip().lower() not in {"", "0", "false", "no", "off"}:
            return "local halt: MARKETOS_KILL_SWITCH"
        os.lstat(os.environ.get("MARKETOS_KILL_SWITCH_FILE") or state_path("KILL_SWITCH"))
    except FileNotFoundError:
        return ""
    except Exception:
        return "local halt: switch state unreadable"
    return "local halt: kill switch file"


# ---------------------------------------------------------------------------
# Global Risk Engine
# ---------------------------------------------------------------------------


class GlobalRiskEngine:
    """Thread-safe global risk guard.

    Parameters
    ----------
    max_daily_spend:
        Maximum total spend allowed per 24-hour window (USD).
    max_drawdown:
        Maximum allowed peak-to-trough capital drop (fraction, e.g. 0.30 = 30%).
    """

    def __init__(
        self,
        max_daily_spend: float = BASE_MAX_DAILY_SPEND,
        max_drawdown: float = BASE_MAX_DRAWDOWN,
        persist_name: str = "",
    ):
        self.max_daily_spend = max_daily_spend
        self.max_drawdown = max_drawdown

        self._lock = threading.Lock()
        self._kill_switch_active: bool = False
        self._kill_switch_reason: str = ""
        self._kill_switch_ts: float | None = None

        # Rolling daily spend tracker: list of (timestamp, amount)
        self._spend_log: list[tuple[float, float]] = []

        # Optional persistence (the process-wide singleton uses it): the
        # kill switch and the 24h spend log survive a restart, so a crash
        # or redeploy can neither clear an active kill switch nor reset
        # today's spend to zero and let the daily cap be spent twice.
        self._persist_name = persist_name
        self._halt_unsaved = False

    # ------------------------------------------------------------------
    # Persistence (must be called under lock)
    #
    # The API and the orchestrator each hold an engine on the same file, so
    # the file is re-read on every check and before every write: a switch
    # turned on in one process halts the other, and no process writes back a
    # switch or a spend log that has moved on since it last looked.
    # ------------------------------------------------------------------

    def _sync(self) -> None:
        """Take over what other processes saved. Keeps our own state when the
        file is missing or unreadable."""
        if not self._persist_name:
            return
        try:
            from backend.core.persistence import load_json, state_path
            path = state_path(self._persist_name)
            data = load_json(path, default=None)
            halt_marked = os.path.exists(path + ".halt")
            unreadable = not isinstance(data, dict) and os.path.exists(path)
        except Exception:
            data, halt_marked, unreadable = None, False, True
        if halt_marked or unreadable:
            # Either a switch was turned on, or the file that may say so can't be read.
            if not self._kill_switch_active:
                self._kill_switch_reason = "halt marker" if halt_marked else "risk state unreadable"
                self._kill_switch_active = True
        if not isinstance(data, dict):
            return
        if data.get("kill_switch_active"):
            self._kill_switch_active = True
            self._kill_switch_reason = str(data.get("kill_switch_reason", "") or "restored")
            self._kill_switch_ts = data.get("kill_switch_ts")
        elif not self._halt_unsaved and not halt_marked:
            self._kill_switch_active = False
            self._kill_switch_reason = ""
            self._kill_switch_ts = None
        cutoff = time.time() - 86_400.0
        saved = []
        for row in data.get("spend_log", []) or []:
            try:
                ts, amount = float(row[0]), float(row[1])
            except (TypeError, ValueError, IndexError):
                continue
            if ts >= cutoff and amount > 0:
                saved.append((ts, amount))
        own = [row for row in self._spend_log if row not in saved]
        self._spend_log = sorted(saved + own)

    @contextlib.contextmanager
    def _update(self):
        """Change the state as the file has it now, and save it, with the other
        processes kept out. Works on our own state alone if that fails."""
        with self._lock, contextlib.ExitStack() as stack:
            if self._persist_name:
                try:
                    import fcntl

                    from backend.core.persistence import state_path
                    path = state_path(self._persist_name) + ".lock"
                    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
                    lock = stack.enter_context(open(path, "a"))
                    # Released when the file closes. Never wait long: a stuck
                    # process must not hold up a halt.
                    for _ in range(40):
                        try:
                            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                            break
                        except BlockingIOError:
                            time.sleep(0.05)
                except (ImportError, OSError):
                    pass
            self._sync()
            yield
            self._save()

    def _save(self) -> None:
        if not self._persist_name:
            return
        try:
            from backend.core.persistence import save_json_atomic, state_path
            saved = save_json_atomic(state_path(self._persist_name), {
                "kill_switch_active": self._kill_switch_active,
                "kill_switch_reason": self._kill_switch_reason,
                "kill_switch_ts": self._kill_switch_ts,
                "spend_log": [[t, a] for t, a in self._spend_log],
            })
        except Exception:
            saved = False
        # A halt the file does not hold yet must not be read back as "off".
        self._halt_unsaved = self._kill_switch_active and not saved

    # ------------------------------------------------------------------
    # Kill switch
    # ------------------------------------------------------------------

    def _mark_halt(self, on: bool) -> None:
        if not self._persist_name:
            return
        try:
            from backend.core.persistence import state_path
            marker = state_path(self._persist_name) + ".halt"
            if on:
                os.makedirs(os.path.dirname(marker) or ".", exist_ok=True)
                with open(marker, "w", encoding="utf-8"):
                    pass
            elif os.path.exists(marker):
                os.remove(marker)
        except OSError as exc:
            _log.error("kill_switch_marker_failed on=%s error_type=%s", on, type(exc).__name__)

    def activate_kill_switch(self, reason: str = "manual") -> None:
        """Immediately halt all new spend."""
        # A marker of its own: another process saving the state file at the same
        # moment cannot write this away.
        self._mark_halt(True)
        with self._update():
            self._kill_switch_active = True
            self._kill_switch_reason = reason
            self._kill_switch_ts = time.time()

    def deactivate_kill_switch(self) -> None:
        """Re-enable spend after investigation (the local halt switch still applies)."""
        with self._update():
            self._mark_halt(False)
            self._kill_switch_active = False
            self._kill_switch_reason = ""
            self._kill_switch_ts = None

    @property
    def kill_switch_active(self) -> bool:
        return self._halt_reason() is not None

    def _halt_reason(self) -> str | None:
        """The active switch's reason, or None when spend is not halted."""
        with self._lock:
            self._sync()
            if self._kill_switch_active:
                return self._kill_switch_reason
        return _local_halt_reason() or None

    # ------------------------------------------------------------------
    # Daily spend tracking
    # ------------------------------------------------------------------

    def _prune_spend_log(self, now: float) -> None:
        """Remove entries older than 24 hours (must be called under lock)."""
        cutoff = now - 86_400.0
        self._spend_log = [(t, s) for t, s in self._spend_log if t >= cutoff]

    def record_spend(self, amount: float) -> None:
        """Log *amount* as spend that occurred right now."""
        now = time.time()
        with self._update():
            self._prune_spend_log(now)
            self._spend_log.append((now, amount))

    def today_spend(self) -> float:
        """Total spend recorded in the rolling 24-hour window."""
        now = time.time()
        with self._lock:
            self._sync()
            self._prune_spend_log(now)
            return sum(s for _, s in self._spend_log)

    # ------------------------------------------------------------------
    # Drawdown check
    # ------------------------------------------------------------------

    def drawdown_exceeded(self, current_capital: float, peak_capital: float,
                          effective_max_drawdown: float | None = None) -> bool:
        """Return True if current drawdown exceeds the configured threshold.

        *effective_max_drawdown* lets callers pass an adaptively-computed
        threshold (see ``enforce``); defaults to the static
        ``self.max_drawdown`` when omitted, preserving legacy behavior.
        """
        if peak_capital <= 0:
            return False
        threshold = self.max_drawdown if effective_max_drawdown is None else effective_max_drawdown
        drawdown = (peak_capital - current_capital) / peak_capital
        return drawdown > threshold

    # ------------------------------------------------------------------
    # Enforcement (main entry point)
    # ------------------------------------------------------------------

    def enforce(
        self,
        proposed_budget: float,
        current_capital: float,
        peak_capital: float,
        additional_spend: float = 0.0,
        initial_capital: float | None = None,
        volatility: float | None = None,
        concentration_frac: float = 0.0,
    ) -> RiskOverride:
        """Gate *proposed_budget* against all risk rules.

        Parameters
        ----------
        proposed_budget:
            Budget amount the agent wishes to allocate.
        current_capital:
            Current account capital.
        peak_capital:
            Peak capital since inception (for drawdown calculation).
        additional_spend:
            Any spend that will be added on top of *proposed_budget* this cycle
            (e.g. from other agents).  Used to check the daily cap.
        initial_capital, volatility, concentration_frac:
            Phase 5 adaptive-risk context (all optional). When
            ``RISK_ADAPTIVE_LIVE`` is on and *initial_capital* is supplied,
            the static ``max_drawdown``/``max_daily_spend`` are replaced by
            values scaled to capital growth, realized volatility, and
            portfolio concentration. Omitting them (the default) preserves
            exact legacy behavior regardless of the flag.

        Returns
        -------
        RiskOverride with the adjusted (safe) budget and reasons.
        """
        adaptive_live = risk_adaptive_live()
        effective_max_drawdown = self.max_drawdown
        effective_max_daily_spend = self.max_daily_spend

        if adaptive_live and initial_capital is not None:
            effective_max_drawdown = adaptive_max_drawdown(
                concentration_frac, volatility, base_drawdown=self.max_drawdown)
            effective_max_daily_spend = adaptive_max_daily_spend(
                current_capital, initial_capital, volatility, base_spend=self.max_daily_spend)

        try:
            from backend.orchestration.event_store import event_store, new_workflow_id
            event_store.append(
                new_workflow_id("globalrisk"), "shadow_adaptive_risk",
                workflow="global_risk_engine", step="enforce",
                data={
                    "static_max_drawdown": round(self.max_drawdown, 4),
                    "adaptive_max_drawdown": round(adaptive_max_drawdown(
                        concentration_frac, volatility, base_drawdown=self.max_drawdown), 4),
                    "static_max_daily_spend": round(self.max_daily_spend, 2),
                    "adaptive_max_daily_spend": round(adaptive_max_daily_spend(
                        current_capital, initial_capital or DEFAULT_INITIAL_CAPITAL,
                        volatility, base_spend=self.max_daily_spend), 2),
                    "concentration_frac": round(concentration_frac, 4),
                    "volatility": volatility,
                    "live": adaptive_live and initial_capital is not None,
                },
            )
        except Exception:
            pass  # journaling must never block risk enforcement

        # 1. Kill switch — hard stop
        halt_reason = self._halt_reason()
        if halt_reason is not None:
            return RiskOverride(
                allowed=False,
                adjusted_budget=0.0,
                reason=f"Kill switch active: {halt_reason}",
                triggered_cap="kill_switch",
            )

        # 2. Drawdown check
        if self.drawdown_exceeded(current_capital, peak_capital, effective_max_drawdown):
            return RiskOverride(
                allowed=False,
                adjusted_budget=0.0,
                reason=(
                    f"Max drawdown exceeded: capital={current_capital:.2f}, "
                    f"peak={peak_capital:.2f}"
                ),
                triggered_cap="drawdown",
            )

        # 3. Daily spend cap
        current_daily = self.today_spend() + additional_spend
        remaining = effective_max_daily_spend - current_daily
        if remaining <= 0:
            return RiskOverride(
                allowed=False,
                adjusted_budget=0.0,
                reason=f"Daily spend cap reached: {current_daily:.2f}/{effective_max_daily_spend:.2f}",
                triggered_cap="daily_spend",
            )

        safe_budget = min(proposed_budget, max(0.0, remaining))
        if safe_budget < proposed_budget:
            return RiskOverride(
                allowed=True,
                adjusted_budget=safe_budget,
                reason=f"Budget capped by daily limit (remaining={remaining:.2f})",
                triggered_cap="daily_spend",
            )

        return RiskOverride(
            allowed=True,
            adjusted_budget=proposed_budget,
            reason="all_clear",
        )

    # ------------------------------------------------------------------
    # Status snapshot
    # ------------------------------------------------------------------

    def status(self) -> dict[str, Any]:
        """Return a serialisable status dict for dashboard use."""
        halt_reason = self._halt_reason()
        return {
            "kill_switch_active": halt_reason is not None,
            "kill_switch_reason": halt_reason or "",
            "max_daily_spend": self.max_daily_spend,
            "max_drawdown": self.max_drawdown,
            "today_spend": round(self.today_spend(), 2),
            "daily_spend_remaining": round(
                max(0.0, self.max_daily_spend - self.today_spend()), 2
            ),
        }


# ---------------------------------------------------------------------------
# Module-level singleton
# ---------------------------------------------------------------------------

global_risk_engine = GlobalRiskEngine(persist_name="risk_engine.json")
