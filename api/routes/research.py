"""Market-research ingestion and canonical trend read APIs."""
from __future__ import annotations

import os

from fastapi import APIRouter, Depends, Query

from backend.research import IngestionRunStore, TrendRecordStore
from backend.research.credentials import load_research_credentials
from backend.research.readiness import all_source_readiness
from api.routes.consulting_research import router as consulting_router
from api.routes.research_swarm import router as swarm_router
from api.routes.event_access import event_read_gate

router = APIRouter(dependencies=[Depends(event_read_gate)])

# Keep swarm endpoints in a separate module while exposing one router to the
# existing API assembly path.
router.include_router(swarm_router)
router.include_router(consulting_router)


def _store() -> TrendRecordStore:
    return TrendRecordStore(path=os.getenv("RESEARCH_DB_PATH", "backend/state/research.db"))


def _runs() -> IngestionRunStore:
    return IngestionRunStore(path=os.getenv("RESEARCH_DB_PATH", "backend/state/research.db"))


@router.get("/research/ingestion/status")
def ingestion_status():
    return {"latest": _runs().latest()}


@router.get("/research/ingestion/runs")
def ingestion_runs(limit: int = Query(default=20, ge=1, le=100)):
    return {"runs": _runs().list(limit)}


@router.get("/research/trends/top")
def top_research_trends(
    limit: int = Query(default=20, ge=1, le=100),
    require_competition: bool = False,
):
    return {
        "records": _store().findTopN(limit, require_competition=require_competition),
    }


@router.get("/research/opportunities")
def research_opportunities(
    limit: int = Query(default=20, ge=1, le=100),
    max_age_hours: float | None = Query(default=72.0, ge=0.0, le=24.0 * 365),
    min_sources: int = Query(default=1, ge=1, le=20),
    intent: str | None = Query(default=None, pattern="^(buy|research|compare|unknown)$"),
):
    return {
        "opportunities": _store().find_opportunities(
            limit,
            max_age_hours=max_age_hours,
            min_sources=min_sources,
            intent=intent,
        )
    }


@router.get("/research/sources")
def research_sources(max_age_hours: float | None = Query(default=72.0, ge=0.0, le=24.0 * 365)):
    return {"sources": _store().source_summary(max_age_hours=max_age_hours)}


@router.get("/research/sources/readiness")
def research_sources_readiness(
    max_age_hours: float | None = Query(default=72.0, ge=0.0, le=24.0 * 365),
):
    """Return safe source configuration and live-evidence readiness metadata."""
    return all_source_readiness(
        summaries=_store().source_summary(max_age_hours=max_age_hours),
        credentials=load_research_credentials(),
        runs=_runs().list(100),
    )
