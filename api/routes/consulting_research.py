"""Owner-only stored market report lookup. No provider or execution authority."""
from __future__ import annotations

import json
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from backend.identity.http import require_workspace_permission
from backend.identity.repository import OWNER_TYPE
from backend.identity.roles import INTELLIGENCE_RUN
from backend.identity.workspaces import WorkspaceAccess
from services.market_research.evidence_store import MAX_BYTES, MarketEvidenceStore, get_market_evidence_store, storable
from services.market_research.snapshot import report_from_evidence

router = APIRouter()
_access = require_workspace_permission(OWNER_TYPE, INTELLIGENCE_RUN)
_FIELDS = {"query", "candidate_id", "geography", "language", "category", "buyer_context"}


@router.post("/api/consulting-research/report")
def consulting_report(
    request: Request,
    payload: dict,
    access: WorkspaceAccess = Depends(_access),
    store: MarketEvidenceStore = Depends(get_market_evidence_store),
):
    if (request.query_params or "x-marketos-workspace" in request.headers
            or payload.pop("request_version", None) != "consulting-live-research-request-v1"
            or payload.keys() - _FIELDS):
        raise HTTPException(422, "invalid_research_request")
    selectors = {}
    for key, value in payload.items():
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip() or len(value) > 512 or not storable(value):
            raise HTTPException(422, "invalid_research_request")
        selectors[key] = value.strip()
    if "query" not in selectors:
        raise HTTPException(422, "invalid_research_request")
    try:
        now = datetime.now(timezone.utc)
        report = report_from_evidence(access.workspace_id, store.resolve(access, selectors, now=now), now=now)
        body = json.dumps(report, allow_nan=False).encode()
        if len(body) > MAX_BYTES:
            raise ValueError("oversize result")
    except LookupError as exc:
        raise HTTPException(404, "report_unavailable") from exc
    except (OSError, ValueError, TypeError, AttributeError, RuntimeError, ArithmeticError) as exc:
        raise HTTPException(503, "report_unavailable") from exc
    return Response(body, media_type="application/json", headers={"Cache-Control": "no-store"})
