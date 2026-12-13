"""api.routes.agents_risk — agent hierarchy performance panel + global risk engine controls."""
from __future__ import annotations

import hmac
import os

from fastapi import APIRouter, Header, HTTPException

from agents.arbitration import arbitrate
from backend import api as _core

router = APIRouter()


def require_operator(authorization: str | None) -> None:
    """Allow a request only with ``Authorization: Bearer <MARKETOS_OPERATOR_TOKEN>``.

    Fails closed: with no token configured, protected actions are refused.
    Used for actions that resume or start real spending.
    """
    expected = os.getenv("MARKETOS_OPERATOR_TOKEN", "")
    if not expected:
        raise HTTPException(status_code=503, detail="operator_token_not_configured")
    supplied = ""
    if authorization and authorization.lower().startswith("bearer "):
        supplied = authorization[7:].strip()
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(status_code=401, detail="operator_token_required")


@router.get("/agents")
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


@router.get("/risk/status")
def risk_engine_status():
    """Global risk engine status: kill-switch, daily spend, drawdown caps,
    and the profit-based daily cap that real spend is held to."""
    status = dict(_core._global_risk_engine.status())
    try:
        from backend.risk.profit_budget import budget_status
        status["profit_budget"] = budget_status()
    except Exception:
        pass
    return status


@router.post("/risk/killswitch/activate")
def activate_kill_switch(reason: str = "manual"):
    """Activate the global kill-switch — halts all new spend immediately.

    Deliberately open: stopping spend must never be blocked by auth. The
    switch is persisted, so a restart doesn't clear it."""
    _core._global_risk_engine.activate_kill_switch(reason=reason)
    return {"kill_switch_active": True, "reason": reason}


@router.post("/risk/killswitch/deactivate")
def deactivate_kill_switch(authorization: str | None = Header(default=None)):
    """Deactivate the global kill-switch — resumes normal operation.

    Requires the operator token, since it resumes real spending."""
    require_operator(authorization)
    _core._global_risk_engine.deactivate_kill_switch()
    return {"kill_switch_active": False}


__all__ = ["router"]
