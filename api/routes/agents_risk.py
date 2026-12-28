"""api.routes.agents_risk — agent hierarchy performance panel + global risk engine controls."""
from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, Request

from agents.arbitration import arbitrate
from backend import api as _core
from backend.identity.operator_gates import runtime_control_gate
from backend.identity.workspaces import WorkspaceAccess
from api.routes.event_access import event_read_gate

_log = logging.getLogger(__name__)

router = APIRouter()


@router.get("/agents", dependencies=[Depends(event_read_gate)])
def agent_performance():
    """Agent performance panel: decisions, PnL, drift detection, and the
    arbitrated outcome (see agents.arbitration) of the four agents' input
    for the latest window."""
    from backend.execution.loop import TOTAL_CYCLE_BUDGET

    state = _core._state
    rows = state.event_log.rows
    recent = rows[-_core._RECENT_ROWS_WINDOW:] if rows else []

    arbitrated = None
    if recent:
        avg_roas = sum(r.get("roas", 0) for r in recent) / len(recent)
        avg_ctr = sum(r.get("ctr", 0) for r in recent) / len(recent)
        avg_cvr = sum(r.get("cvr", 0) for r in recent) / len(recent)

        scaling_dec = _core._scaling_agent.decide({"roas": avg_roas, "current_budget": TOTAL_CYCLE_BUDGET})
        geo_dec = _core._geo_agent.decide({"country": "system", "roas": avg_roas})
        audience_dec = _core._audience_agent.decide({"ctr": avg_ctr, "cvr": avg_cvr})
        risk_input = {
            "current_capital": state.capital,
            "peak_capital": _core._current_peak_capital(),
            "today_spend": _core._global_risk_engine.today_spend(),
            "roas": avg_roas,
            "kill_switch": _core._global_risk_engine.kill_switch_active,
        }
        risk_dec = _core._risk_agent.decide(risk_input)

        decisions = [scaling_dec, geo_dec, audience_dec, risk_dec]
        for dec in decisions:
            _core._agent_metrics.record_decision(dec.agent, dec.action)

        arbitrated = arbitrate(decisions).to_dict()

    return {
        "agents": _core._agent_metrics.snapshot(),
        "risk_status": _core._global_risk_engine.status(),
        "arbitrated_decision": arbitrated,
    }


@router.get("/risk/status", dependencies=[Depends(event_read_gate)])
def risk_engine_status():
    """Global risk engine status: kill-switch, daily spend, drawdown caps."""
    engine = _core._global_risk_engine
    status = engine.status()
    status["spend_blocked"] = _spend_blocked(engine, status)
    # The profit-based daily cap real spend is held to (max($10, 15% of
    # realised net profit)), on top of the engine's own static cap.
    try:
        from backend.risk.profit_budget import budget_status
        status["profit_budget"] = budget_status()
    except Exception:
        pass
    return status


def _spend_blocked(engine, status: dict) -> bool | None:
    """Whether the engine refuses all new spend now; None when it cannot tell."""
    if status["kill_switch_active"] or status["daily_spend_remaining"] <= 0:
        return True
    from backend.risk.gate import _capital_context
    current, peak = _capital_context()
    if peak <= 0:
        return None
    return engine.drawdown_exceeded(current, peak)


async def _body_reason(request: Request) -> str | None:
    """``reason`` from a JSON body, as the dashboard sends it. An unusable body never blocks the halt."""
    try:
        reason = (await request.json())["reason"]
    except Exception:
        return None
    return reason if isinstance(reason, str) else None


@router.post("/risk/killswitch/activate")
def activate_kill_switch(
    reason: str | None = None,
    _access: WorkspaceAccess = Depends(runtime_control_gate),
    body_reason: str | None = Depends(_body_reason),
):
    """Activate the global kill-switch — halts all new spend immediately, then
    pauses the ad campaigns already running.

    ``reason`` comes from the query string or else a JSON body. ``campaigns``
    is present when any were running: a campaign listed under ``failed`` may
    still be spending, so pause it on the ad platform or activate again.
    """
    reason = reason if reason is not None else body_reason or "manual"
    _core._global_risk_engine.activate_kill_switch(reason=reason)
    result = {"kill_switch_active": True, "reason": reason}
    # The halt is already in force, whatever happens to the pauses.
    try:
        from backend.optimization import campaign_ranking
        campaigns = campaign_ranking.pause_running_campaigns(f"kill switch: {reason}")
        if any(campaigns.values()):
            result["campaigns"] = campaigns
    except Exception as exc:
        _log.error("kill_switch_pause_failed error_type=%s", type(exc).__name__)
        result["campaigns"] = {"error": "pause_failed"}
    return result


@router.post("/risk/killswitch/deactivate")
def deactivate_kill_switch(_access: WorkspaceAccess = Depends(runtime_control_gate)):
    """Deactivate the global kill-switch — resumes normal operation."""
    _core._global_risk_engine.deactivate_kill_switch()
    # The local halt switch cannot be cleared from here, so report the real state.
    return {"kill_switch_active": _core._global_risk_engine.kill_switch_active}


__all__ = ["router"]
