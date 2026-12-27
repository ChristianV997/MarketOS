from __future__ import annotations

from fastapi import APIRouter, Depends

from backend.organization.org_registry import get_organization_registry
from api.routes.event_access import event_read_gate
from backend.identity.operator_gates import intelligence_run_gate

router = APIRouter(prefix="/api/organization", tags=["organization"])


@router.get("/departments", dependencies=[Depends(event_read_gate)])
def departments() -> dict:
    return {"departments": [d.to_dict() for d in get_organization_registry().list_departments()]}


@router.get("/agents", dependencies=[Depends(event_read_gate)])
def agents() -> dict:
    return {"agents": [a.to_dict() for a in get_organization_registry().list_agents()]}


@router.get("/defaults", dependencies=[Depends(event_read_gate)])
def defaults() -> dict:
    registry = get_organization_registry()
    return {"departments": [d.to_dict() for d in registry.list_departments()], "agents": [a.to_dict() for a in registry.list_agents()], "bootstrapped": bool(registry.list_departments())}


@router.post("/bootstrap-defaults", dependencies=[Depends(intelligence_run_gate)])
def bootstrap_defaults() -> dict:
    return get_organization_registry().bootstrap_defaults()
