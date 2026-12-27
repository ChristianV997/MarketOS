"""Read-only operational status for governed research-swarm jobs."""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, Query

from backend.research.swarm import SwarmJobStore, swarm_readiness
from backend.research.swarm_adapters import build_default_swarm_runtimes
from api.routes.event_access import event_read_gate

router = APIRouter(dependencies=[Depends(event_read_gate)])


def _store() -> SwarmJobStore:
    return SwarmJobStore(path=os.getenv("RESEARCH_DB_PATH", "backend/state/research.db"))


@router.get("/research/swarm/status")
def research_swarm_status():
    jobs = _store().list_public(5)
    runtimes = build_default_swarm_runtimes()
    return {"readiness": swarm_readiness(runtime_names=tuple(runtimes)), "recent_jobs": jobs}


@router.get("/research/swarm/jobs")
def research_swarm_jobs(limit: int = Query(default=20, ge=1, le=100)):
    return {"jobs": _store().list_public(limit)}
