"""Owner read models for the verified operator's workspace: performance report and research portfolio.

Both come from sources the server already holds. An unconfigured or unreadable source is 503, never an empty report.
"""
from __future__ import annotations

import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Response

from api.routes._workspace_binding import verified_workspace
from api.routes.event_access import MAX_EVENT_JSONL_BYTES, admit_event_read, event_read_gate
from backend.commerce.owner_performance_event_adapter import (
    OwnerPerformanceEventAdapterError,
    adapt_events_to_performance_report_payload,
)
from backend.commerce.owner_performance_report import OwnerPerformanceReportError, build_owner_performance_report
from backend.events.query_service import load_events_from_jsonl
from backend.identity.operator_gates import intelligence_run_gate
from backend.identity.workspaces import WorkspaceAccess
from services.market_research.evidence_store import MarketEvidenceStore, get_market_evidence_store

router = APIRouter(tags=["owner-reports"], dependencies=[Depends(admit_event_read)])
ARTIFACTS = (Path(__file__).resolve().parents[2] / "artifacts").resolve()
PERFORMANCE_DAYS = 30
PORTFOLIO_SCHEMA = "owner-research-portfolio-v1"
MAX_PORTFOLIO_ITEMS = 500  # the reader refuses more


@router.get("/api/owner/performance")
def owner_performance(
    response: Response,
    period_start: date | None = None,
    period_end: date | None = None,
    currency: str = "USD",
    access: WorkspaceAccess = Depends(event_read_gate),
):
    """The workspace's canonical events as ``owner-performance-report-v1``. Defaults to the last 30 days in USD.

    ``event_coverage`` says what was left out, for example amounts in another currency.
    """
    configured = os.getenv("MARKETOS_EVENT_READ_JSONL_PATH", "")
    if not configured:
        raise HTTPException(503, "owner_performance_unavailable")
    events, warnings = load_events_from_jsonl(configured, max_bytes=MAX_EVENT_JSONL_BYTES, allowed_root=ARTIFACTS)
    malformed = sum(item.startswith("malformed_jsonl_row:") for item in warnings)
    if malformed != len(warnings) or (malformed and not events):
        raise HTTPException(503, "owner_performance_unavailable")
    end = period_end or datetime.now(timezone.utc).date()
    try:
        start = period_start or end - timedelta(days=PERFORMANCE_DAYS - 1)
        # Other workspaces' events never reach the adapter, so its coverage can't count them.
        adapted = adapt_events_to_performance_report_payload(
            [event for event in events if event.workspace_id == access.workspace_id],
            workspace_id=access.workspace_id, period_start=start.isoformat(), period_end=end.isoformat(),
            currency=currency,
        )
    except (OwnerPerformanceEventAdapterError, OverflowError):
        raise HTTPException(422, "invalid_performance_request") from None
    try:
        report = build_owner_performance_report(adapted.payload).to_dict()
    except OwnerPerformanceReportError as exc:  # the request was already accepted, so the stored events are at fault
        raise HTTPException(503, "owner_performance_unavailable") from exc
    response.headers["Cache-Control"] = "no-store"
    return {**report, "workspace_id": access.workspace_id, "event_coverage": adapted.coverage,
            "source_has_unreadable_rows": malformed > 0}


@router.get("/api/owner-research/portfolio")
def owner_research_portfolio(
    response: Response,
    workspace_id: str | None = None,
    access: WorkspaceAccess = Depends(intelligence_run_gate),
    store: MarketEvidenceStore = Depends(get_market_evidence_store),
):
    """Every researched candidate; ``active`` means it still has unexpired evidence.

    Draft-research eligibility is left out because nothing decides it, and the reader treats that as not eligible.
    """
    verified_workspace(workspace_id, access)
    now = datetime.now(timezone.utc)
    try:
        subjects = store.list_subjects(access, now=now, limit=MAX_PORTFOLIO_ITEMS)
    except (OSError, ValueError, TypeError) as exc:
        raise HTTPException(503, "owner_portfolio_unavailable") from exc
    modes = {mode for _, evidence in subjects for mode in evidence}
    response.headers["Cache-Control"] = "no-store"
    return {
        "schema_version": PORTFOLIO_SCHEMA,
        "workspace_id": access.workspace_id,
        # Freshness is not reported: an import date would make old observations look new. The review states it.
        "generated_at": None,
        "evidence_mode": modes.pop() if len(modes) == 1 else "manual" if "manual" in modes else "unknown",
        "items": [{"candidate_id": subject.candidate_id, "status": "active" if evidence else "inactive",
                   "title": subject.query} for subject, evidence in subjects],
        "truncated": len(subjects) == MAX_PORTFOLIO_ITEMS,
        "read_only": True,
        "mutated": False,
        "network_calls": False,
    }
