"""Explicitly gated public-network Commerce MVP operator endpoint."""
from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from api.routes.event_access import admit_event_read, event_write_gate
from backend.ecommerce.shopify_readonly.events import shopify_batch_events
from backend.ecommerce.shopify_readonly.importer import import_shopify_readonly
from backend.events.adapters.supabase_staging import build_supabase_staging_repository, explain_supabase_staging_readiness
from backend.events.repository import EventIdentityConflict, EventRepository, JsonlEventRepository
from backend.events.supabase_event_validation import validate_events_for_supabase
from backend.identity.errors import WorkspaceAccessDenied
from backend.identity.http import http_exception
from backend.identity.workspaces import WorkspaceAccess
from backend.mvp_commerce.public_run import run_commerce_mvp_from_public_rss
from backend.security.rate_limit import check_rate_limit, public_run_policy

router = APIRouter(prefix="/api/commerce-mvp", tags=["commerce-mvp"])
ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = (ROOT / "artifacts").resolve()


class PublicCommerceRunRequest(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    workspace_id: str = Field(default="commerce-mvp-public", min_length=1, max_length=100)
    max_signals: int = Field(default=10, ge=1, le=25)
    max_candidates: int = Field(default=5, ge=1, le=10)
    allow_public_network: bool = False
    include_shopify_fixture_context: bool = False
    source: Literal["google_news_rss"] = "google_news_rss"
    event_target: Literal["none", "jsonl", "supabase_staging", "both"] = "none"
    operator_note: str = Field(default="", max_length=500)
    attempt_supplier_evidence: bool = False
    supplier_source: Literal["public_static", "public_js", "authenticated_readonly", "unavailable"] = "public_static"
    allow_authenticated_supplier: bool = False
    supplier_candidate_urls: list[str] = Field(default_factory=list, max_length=5)
    use_opportunity_ranking: bool = False
    attempt_competition_evidence: bool = False
    competitor_urls: list[str] = Field(default_factory=list, max_length=5)


def _blocked(message: str, *, request: PublicCommerceRunRequest) -> dict:
    return {
        "status": "blocked",
        "public_source_status": "blocked",
        "blockers": [message],
        "query": request.query,
        "source": request.source,
        "read_only": True,
        "advisory": True,
        "mutated": False,
        "network_used": False,
        "write_targets": [],
    }


def _client_key(http_request: Request | None) -> str:
    return getattr(getattr(http_request, "client", None), "host", None) or "direct"


def _request_id(http_request: Request | None) -> str | None:
    return getattr(getattr(http_request, "state", None), "marketos_request_id", None)


def _server_jsonl_path() -> Path | None:
    configured = os.getenv("MARKETOS_EVENT_WRITE_JSONL_PATH", "")
    if not configured:
        return None
    path = Path(configured).resolve()
    return path if ARTIFACTS in path.parents else None


def _stable_observation(event) -> dict:
    """Return event content without the fields that legitimately vary between runs."""
    data = event.to_dict()
    data["payload"] = {key: value for key, value in data["payload"].items() if key not in {"rank", "score"}}
    data["metadata"] = {key: value for key, value in data["metadata"].items() if key != "cache_status"}
    return data


def _same_stored_event(existing, candidate) -> bool:
    if candidate.event_type == "public_signal_observed":
        return _stable_observation(existing) == _stable_observation(candidate)
    return existing.canonical_json() == candidate.canonical_json()


def _preflight_public_run_events(repository: EventRepository, events: list) -> tuple[set[str], set[str]]:
    """Find no-op duplicates and identity conflicts before a batch can write.

    The public-run route emits dependent run/ranking events together with
    observations. A conflicting identity must therefore abort the whole
    target batch; otherwise later events could describe a run whose source
    observation was rejected. New IDs are tracked locally so conflicts
    between two events in the same request are caught before the first write.
    """
    known: dict[str, object] = {}
    skipped: set[str] = set()
    conflicts: set[str] = set()
    for event in events:
        if event.event_id not in known:
            existing = repository.get(event.event_id)
            known[event.event_id] = existing if existing is not None else event
            if existing is not None and _same_stored_event(existing, event):
                if event.event_type == "public_signal_observed":
                    skipped.add(event.event_id)
                continue
            if existing is not None:
                conflicts.add(event.event_id)
            continue
        if _same_stored_event(known[event.event_id], event):
            continue
        conflicts.add(event.event_id)
    return skipped, conflicts


def _append_public_run_events(repository: EventRepository, events: list, skipped: set[str], conflicts: set[str]) -> None:
    """Write in order, skipping exact repeats, and stop at the first conflict.

    A stored public observation that differs only in rank, score or cache status
    keeps its first version. Preflight rejects the conflicts it can see; one
    found only here means another writer stored that ID in between, so the
    events that depend on it must not follow. Stored rows are never overwritten.
    """
    for event in events:
        if event.event_type == "public_signal_observed":
            stored = repository.get(event.event_id)
            if stored is not None:
                if _stable_observation(stored) == _stable_observation(event):
                    skipped.add(event.event_id)
                    continue
                conflicts.add(event.event_id)
                return
        try:
            repository.append(event)
        except EventIdentityConflict:
            conflicts.add(event.event_id)
            return


@router.post("/public-run", dependencies=[Depends(admit_event_read)])
def public_run(request: PublicCommerceRunRequest, http_request: Request = None, access: WorkspaceAccess = Depends(event_write_gate)) -> dict:
    """Run one bounded public RSS query after explicit server/operator gates.

    Operator-only: the verified principal's sole internal workspace is the only workspace the run may write to.
    A body ``workspace_id`` that names another workspace is refused before any network or write.
    """
    if "workspace_id" in request.model_fields_set and request.workspace_id != access.workspace_id:
        raise http_exception(WorkspaceAccessDenied())
    request = request.model_copy(update={"workspace_id": access.workspace_id})
    if os.getenv("MARKETOS_PUBLIC_COMMERCE_RUNS", "0") != "1":
        return _blocked("MARKETOS_PUBLIC_COMMERCE_RUNS=1 is required on the server", request=request)
    if not request.allow_public_network:
        return _blocked("allow_public_network must be true for a public-network run", request=request)
    decision = check_rate_limit(public_run_policy(), _client_key(http_request))
    if not decision.allowed:
        return JSONResponse(
            {
                "status": "rate_limited",
                "blockers": ["public_commerce_run_rate_limit_exceeded"],
                "retry_after_seconds": decision.retry_after_seconds,
                "request_id": _request_id(http_request),
                "read_only": True,
                "advisory": True,
                "mutated": False,
            },
            status_code=429,
            headers={"Retry-After": str(decision.retry_after_seconds)},
        )

    target = request.event_target
    jsonl_path = _server_jsonl_path() if target in {"jsonl", "both"} else None
    if target in {"jsonl", "both"} and jsonl_path is None:
        return _blocked("MARKETOS_EVENT_WRITE_JSONL_PATH must point beneath artifacts/ for JSONL writes", request=request)
    supabase_readiness = explain_supabase_staging_readiness()
    if target in {"supabase_staging", "both"} and not supabase_readiness["configured"]:
        return _blocked("Supabase staging requires its server-side credentials and explicit write gate", request=request)

    context = None
    batch = None
    if request.include_shopify_fixture_context:
        batch, context = import_shopify_readonly(ROOT / "tests/fixtures/shopify_readonly/shopify_sample.json", request.workspace_id)

    # Supplier evidence is an enhancement on top of the gated public-commerce
    # run, not a second capability with its own blocking gate: if the
    # operator asks for it but the server hasn't opted in, it's silently
    # not attempted (economics fall back to assumptions) rather than
    # blocking the whole run.
    authenticated_supplier_allowed = (
        request.supplier_source == "authenticated_readonly"
        and request.allow_authenticated_supplier
        and os.getenv("MARKETOS_SUPPLIER_AUTH_READONLY", "0") == "1"
    )
    attempt_supplier_evidence = request.attempt_supplier_evidence and (
        os.getenv("MARKETOS_SUPPLIER_EVIDENCE_LIVE", "0") == "1" or authenticated_supplier_allowed
    )
    attempt_competition_evidence = request.attempt_competition_evidence and os.getenv("MARKETOS_COMPETITION_EVIDENCE_LIVE", "0") == "1"

    result = run_commerce_mvp_from_public_rss(
        workspace_id=request.workspace_id,
        query=request.query,
        max_signals=request.max_signals,
        max_candidates=request.max_candidates,
        allow_network=True,
        cache_dir=os.getenv("MARKETOS_PUBLIC_SIGNAL_CACHE_DIR", str(ROOT / "artifacts/public-signal-cache")),
        shopify_store_context=context,
        operator_note=request.operator_note,
        attempt_supplier_evidence=attempt_supplier_evidence,
        supplier_source=request.supplier_source,
        allow_authenticated_supplier=authenticated_supplier_allowed,
        supplier_candidate_urls=list(request.supplier_candidate_urls),
        use_opportunity_ranking=request.use_opportunity_ranking,
        attempt_competition_evidence=attempt_competition_evidence,
        competitor_urls=list(request.competitor_urls),
    )
    events = list(result.events)
    if batch is not None:
        events = shopify_batch_events(batch, context) + events
    supabase_repository = None
    if target in {"supabase_staging", "both"}:
        # Validate the complete batch before even constructing the JSONL
        # writer. In `both` mode, a Supabase-invalid batch must not leave a
        # locally persisted partial run behind.
        supabase_repository = build_supabase_staging_repository()
        validate_events_for_supabase(events)
    jsonl_repository = JsonlEventRepository(jsonl_path) if jsonl_path is not None else None
    written: list[str] = []
    skipped: set[str] = set()
    conflicts: set[str] = set()
    target_repositories = [
        repository for repository in (supabase_repository, jsonl_repository)
        if repository is not None
    ]
    preflight_skipped: set[str] = set()
    for repository in target_repositories:
        target_skipped, target_conflicts = _preflight_public_run_events(repository, events)
        preflight_skipped.update(target_skipped)
        conflicts.update(target_conflicts)
    if not conflicts:
        skipped.update(preflight_skipped)
        for name, repository in (("supabase_staging", supabase_repository), ("jsonl", jsonl_repository)):
            if repository is not None and not conflicts:
                _append_public_run_events(repository, events, skipped, conflicts)
                written.append(name)
    report = result.to_dict()
    report.update({
        "status": result.status,
        "write_targets": written,
        "event_count": len(events),
        "supplier_evidence_attempted": attempt_supplier_evidence,
        "supplier_source": request.supplier_source,
        "authenticated_supplier_allowed": authenticated_supplier_allowed,
        "opportunity_ranking_used": request.use_opportunity_ranking,
        "competition_evidence_attempted": attempt_competition_evidence,
        "read_only": True,
        "advisory": True,
        "mutated": False,
        "event_type_counts": dict(sorted({event.event_type: sum(item.event_type == event.event_type for item in events) for event in events}.items())),
    })
    if target in {"supabase_staging", "both"}:
        report["supabase_validation"] = validate_events_for_supabase(events)
    if skipped:
        report["skipped_event_ids"] = sorted(skipped)
    if conflicts:
        report["status"] = "blocked"
        report["blockers"] = [*report.get("blockers", []), "canonical_event_identity_conflict"]
        report["conflicting_event_ids"] = sorted(conflicts)
    return report


__all__ = ["PublicCommerceRunRequest", "router"]
