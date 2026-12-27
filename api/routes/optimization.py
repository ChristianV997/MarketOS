from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, Query

from backend.optimization.action_generator import generate_portfolio_actions
from backend.optimization.optimization_registry import get_optimization_registry
from backend.optimization.optimizer import build_portfolio_optimization_plan, optimize_actions_for_constraint
from backend.optimization.scenario import ResourceConstraint
from api.routes._workspace_binding import bound_workspace, owned_or_none, verified_workspace
from api.routes.event_access import event_read_gate
from backend.identity.operator_gates import intelligence_run_gate
from backend.identity.workspaces import WorkspaceAccess

router = APIRouter(prefix="/api/optimization", tags=["optimization"])


@router.post("/actions/generate")
def generate(payload: dict[str, Any] = Body(default_factory=dict), access: WorkspaceAccess = Depends(intelligence_run_gate)):
    workspace_id = bound_workspace(payload, access)
    try:
        maximum = min(max(int(payload.get("max_actions", 100)), 0), 200)
        return {"action_set": generate_portfolio_actions(workspace_id, maximum).to_dict(), "status": "completed", "simulated_only": True}
    except Exception as exc:
        return {"status": "error", "errors": ["action_generation_failed", type(exc).__name__]}


@router.get("/action-sets")
def action_sets(workspace_id: str | None = Query(None), limit: int = Query(50, ge=0, le=500), access: WorkspaceAccess = Depends(event_read_gate)):
    return {"action_sets": [x.to_dict() for x in get_optimization_registry().list_action_sets(verified_workspace(workspace_id, access), limit)]}


@router.get("/action-sets/{action_set_id}")
def action_set(action_set_id: str, access: WorkspaceAccess = Depends(event_read_gate)):
    item = owned_or_none(get_optimization_registry().get_action_set(action_set_id), access.workspace_id)
    return {"status": "not_found", "action_set_id": action_set_id} if item is None else {"action_set": item.to_dict()}


@router.post("/portfolio")
def portfolio(payload: dict[str, Any] = Body(default_factory=dict), access: WorkspaceAccess = Depends(intelligence_run_gate)):
    workspace_id = bound_workspace(payload, access)
    try:
        constraints = [ResourceConstraint.from_dict(item) for item in payload.get("constraints", [])][:20] if isinstance(payload.get("constraints"), list) else None
        plan = build_portfolio_optimization_plan(workspace_id, str(payload.get("objective", "Optimize next MarketOS actions under resource constraints")), constraints)
        return {"plan": plan.to_dict(), "status": "completed", "simulated_only": True}
    except Exception as exc:
        return {"status": "error", "errors": ["portfolio_optimization_failed", type(exc).__name__]}


@router.get("/plans")
def plans(workspace_id: str | None = Query(None), limit: int = Query(50, ge=0, le=500), access: WorkspaceAccess = Depends(event_read_gate)):
    return {"plans": [x.to_dict() for x in get_optimization_registry().list_plans(verified_workspace(workspace_id, access), limit)]}


@router.get("/plans/latest")
def latest(workspace_id: str | None = Query(None), access: WorkspaceAccess = Depends(event_read_gate)):
    item = get_optimization_registry().latest_plan(verified_workspace(workspace_id, access))
    return {"status": "not_found"} if item is None else {"plan": item.to_dict()}


@router.get("/plans/{optimization_id}")
def plan(optimization_id: str, access: WorkspaceAccess = Depends(event_read_gate)):
    item = owned_or_none(get_optimization_registry().get_plan(optimization_id), access.workspace_id)
    return {"status": "not_found", "optimization_id": optimization_id} if item is None else {"plan": item.to_dict()}


@router.post("/scenario")
def scenario(payload: dict[str, Any] = Body(default_factory=dict), access: WorkspaceAccess = Depends(intelligence_run_gate)):
    workspace_id = bound_workspace(payload, access)
    try:
        constraint = ResourceConstraint.from_dict(payload.get("constraint", {}))
        action_set = owned_or_none(get_optimization_registry().get_action_set(str(payload["action_set_id"])), workspace_id) if payload.get("action_set_id") else generate_portfolio_actions(workspace_id, 100)
        result = optimize_actions_for_constraint(action_set.actions, constraint)
        return {"scenario": result.to_dict(), "status": "completed", "simulated_only": True}
    except Exception as exc:
        return {"status": "error", "errors": ["scenario_optimization_failed", type(exc).__name__]}
