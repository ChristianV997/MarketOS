"""Stored evidence to report, opportunity review, proposal draft and reviewed client export.

Evidence is always read from the owner workspace's store. A request names a subject and may add the operator's
own costs; it can never supply evidence. ``/proposals`` saves the request and a person's review of the draft. That
review only opens the client-safe export: nothing here calls a provider, sends anything or authorizes spend or work.
"""
from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from api.routes._workspace_binding import bound_workspace, service_workspace
from backend.identity.errors import WorkspaceAccessDenied
from backend.identity.http import http_exception, require_workspace_permission, resolve_workspace_access
from backend.identity.repository import CLIENT_TYPE, OWNER_TYPE
from backend.identity.roles import INTELLIGENCE_RUN, role_grants
from backend.identity.workspaces import WorkspaceAccess
from backend.workspaces.artifact_store import ArtifactStore
from services.consulting_proposal_draft.review import (
    APPROVE,
    DECISIONS,
    ProposalReviewError,
    build_client_export,
    client_document,
    delivery_state,
    load_request,
    load_reviews,
    record_review,
    review_digest,
    review_state,
    save_request,
)
from services.consulting_proposal_draft.findings import research_findings
from services.market_research.evidence_store import (
    MAX_BYTES,
    MarketEvidenceStore,
    StoredEvidence,
    get_market_evidence_store,
    storable,
)
from services.market_research.opportunity import review_stored_opportunity
from services.market_research.snapshot import report_from_evidence

router = APIRouter()
_access = require_workspace_permission(OWNER_TYPE, INTELLIGENCE_RUN)
_FIELDS = {"query", "candidate_id", "geography", "language", "category", "buyer_context"}
_UNAVAILABLE = (OSError, ValueError, TypeError, AttributeError, RuntimeError, ArithmeticError, KeyError, IndexError)
# Everything a proposal request may say. Component reports are referenced by id and resolved on the server.
_PROPOSAL_FIELDS = {
    "request_version", "workspace_id", "client_id", "client_objective", "geography", "language", "scope",
    "offering_kind", "selected_offer_ids", "selected_deliverables", "pricing_currency", "evidence", "assumptions",
    "conflicts", "missing_information", "linked_component_report_ids", "optional_upsell_offer_ids", "economics",
    "research",
}
_NOT_EXPORTABLE = {"requires_review": "proposal_not_reviewed", "outdated": "proposal_changed",
                   "rejected": "proposal_review_rejected"}
_CALLER_EVIDENCE = {"manual", "manual_import", "planned", "unavailable"}


def _invalid() -> HTTPException:
    return HTTPException(422, "invalid_research_request")


def _too_deep(value: Any, levels: int = 32) -> bool:
    """Refused before anything walks the payload, because deep nesting exhausts the stack."""
    children = value.values() if isinstance(value, dict) else value if isinstance(value, list) else ()
    return levels == 0 or any(_too_deep(child, levels - 1) for child in children)


def _storable_json(value: Any) -> bool:
    if isinstance(value, dict):
        return all(storable(key) and _storable_json(item) for key, item in value.items())
    if isinstance(value, list):
        return all(_storable_json(item) for item in value)
    return not isinstance(value, str) or storable(value)


def _selectors(payload: Mapping[str, Any]) -> dict[str, str]:
    selectors = {}
    for key, value in payload.items():
        if value is None:
            continue
        if not isinstance(value, str) or not value.strip() or len(value) > 512 or not storable(value):
            raise _invalid()
        selectors[key] = value.strip()
    if "query" not in selectors:
        raise _invalid()
    return selectors


def _split_subject(payload: Any) -> tuple[dict[str, str], dict[str, Any]]:
    """Subject selectors and the operator's own costs."""
    if not isinstance(payload, dict) or payload.keys() - _FIELDS - {"economics"}:
        raise _invalid()
    economics = payload.get("economics") or {}
    if not isinstance(economics, dict) or not _storable_json(economics):
        raise _invalid()
    return _selectors({key: value for key, value in payload.items() if key != "economics"}), economics


def _review(access: WorkspaceAccess, store: MarketEvidenceStore, subject: Any,
            now: datetime | None = None) -> tuple[dict[str, Any], StoredEvidence]:
    """The review and the very evidence it was made from."""
    from backend.commerce.owner_opportunity_read_model import OwnerOpportunityReadModelError
    from backend.workspaces.registry import get_workspace_registry

    selectors, economics = _split_subject(subject)
    now = now or datetime.now(timezone.utc)
    try:
        stored = store.resolve(access, selectors, now=now)
        return review_stored_opportunity(
            stored, workspace=service_workspace(access),
            registry=get_workspace_registry(), now=now, economics=economics,
        ), stored
    except LookupError as exc:
        raise HTTPException(404, "review_unavailable") from exc
    except OwnerOpportunityReadModelError as exc:
        raise HTTPException(422, {"code": "review_rejected", "reason": exc.code}) from None
    except _UNAVAILABLE as exc:
        raise HTTPException(503, "review_unavailable") from exc


def _json(result: Mapping[str, Any]) -> Response:
    body = json.dumps(result, allow_nan=False).encode()
    if len(body) > MAX_BYTES:
        raise HTTPException(503, "review_unavailable")
    return Response(body, media_type="application/json", headers={"Cache-Control": "no-store"})


def client_operator_access(access: WorkspaceAccess = Depends(resolve_workspace_access)) -> WorkspaceAccess:
    """An operator's own membership of a client workspace. The header only picks among the caller's memberships."""
    if access.workspace_type != CLIENT_TYPE or not role_grants(access.role, INTELLIGENCE_RUN):
        raise http_exception(WorkspaceAccessDenied("role_not_authorized"))
    return access


@router.post("/api/consulting-research/opportunity")
def consulting_opportunity(
    request: Request,
    payload: dict,
    access: WorkspaceAccess = Depends(_access),
    store: MarketEvidenceStore = Depends(get_market_evidence_store),
):
    """Synthesis, unit economics and the client-safe projection for one stored subject. Always needs review."""
    if (request.query_params or "x-marketos-workspace" in request.headers or _too_deep(payload)
            or payload.pop("request_version", None) != "stored-opportunity-review-request-v1"):
        raise _invalid()
    return _json(_review(access, store, payload)[0])


def _proposal_request(request: Request, payload: Any, client: WorkspaceAccess) -> dict[str, Any]:
    """The checked proposal request. Its workspace is dropped, because the verified one is always used."""
    if (request.query_params or not isinstance(payload, dict) or payload.keys() - _PROPOSAL_FIELDS or _too_deep(payload)
            or payload.pop("request_version", None) != "consulting-proposal-draft-request-v1"):
        raise _invalid()
    bound_workspace(payload, client)
    payload.pop("workspace_id", None)
    evidence = payload.get("evidence", [])
    if not isinstance(evidence, list) or any(
        not isinstance(item, dict) or str(item.get("evidence_class")) not in _CALLER_EVIDENCE
        or item.get("authoritative", False) is not False for item in evidence
    ):
        raise _invalid()
    if (not isinstance(payload.get("missing_information") or [], list)
            or not isinstance(payload.get("economics") or {}, dict)):
        raise _invalid()
    return payload


def _proposal(payload: Mapping[str, Any], client: WorkspaceAccess, owner: WorkspaceAccess,
              store: MarketEvidenceStore) -> tuple[dict[str, Any], dict[str, Any] | None, dict[str, Any] | None]:
    """The draft for a checked request, what its stored research still needs, and what a client may read of it."""
    from backend.organization.report_registry import get_report_registry
    from backend.workspaces.registry import get_workspace_registry
    from services.consulting_proposal_draft import ConsultingProposalDraftError, build_consulting_proposal_draft

    subject, research, findings = payload.get("research"), None, None
    unknowns = payload.get("missing_information") or []
    if subject is not None:
        now = datetime.now(timezone.utc)
        review, stored = _review(owner, store, subject, now)
        found = review["operator_view"]["opportunities"][0]
        gaps = list(dict.fromkeys([*found["evidence_gaps"], *found["blockers"]]))
        if found["readiness"] != "ready" or review["client_view"]["status"] != "requires_review":
            gaps.append("research_not_ready")
        unknowns = [*unknowns, *(f"research: {gap}" for gap in gaps)]
        research = {key: found[key] for key in ("candidate_id", "readiness", "recommendation")}
        research |= {"run_id": review["operator_view"]["run_id"], "open_items": gaps,
                     "evidence_versions": review["evidence_versions"]}
        try:
            findings = research_findings(
                report_from_evidence(owner.workspace_id, stored, now=now),
                marketplace=stored.pillars.get("marketplace_report"), economics_view=found["economics"],
                stated_economics=subject.get("economics") or {})
        except _UNAVAILABLE as exc:
            raise HTTPException(503, "proposal_unavailable") from exc
    economics = {**(payload.get("economics") or {}), "evidence_mode": "manual"}
    artifacts = _artifacts(client)
    body = {key: value for key, value in payload.items() if key != "research"}
    try:
        draft = build_consulting_proposal_draft(
            {**body, "workspace_id": client.workspace_id, "missing_information": unknowns, "economics": economics},
            workspace=artifacts.workspace, artifact_store=artifacts,
            workspace_registry=get_workspace_registry(), report_registry=get_report_registry(),
        )
    except ConsultingProposalDraftError as exc:
        # Another workspace's report must look exactly like one that doesn't exist.
        reason = str(exc).replace("component_report_workspace_mismatch", "component_report_unavailable")
        raise HTTPException(422, {"code": "proposal_rejected", "reason": reason}) from None
    except _UNAVAILABLE as exc:
        raise HTTPException(503, "proposal_unavailable") from exc
    return draft, research, findings


def _artifacts(client: WorkspaceAccess) -> ArtifactStore:
    from backend.workspaces.registry import get_workspace_registry

    workspace = service_workspace(client)
    return ArtifactStore(workspace, get_workspace_registry())


@router.post("/api/consulting-research/proposal-draft")
def consulting_proposal_draft(
    request: Request,
    payload: dict,
    client: WorkspaceAccess = Depends(client_operator_access),
    owner: WorkspaceAccess = Depends(_access),
    store: MarketEvidenceStore = Depends(get_market_evidence_store),
):
    """A proposal draft for the verified client workspace. Nothing is saved; ``/proposals`` saves one for review.

    ``research`` names a subject in the operator's own evidence store. Its open gaps and blockers become
    unknowns of the draft, so a draft can't be ready while the research behind it is not.
    """
    draft, research, _ = _proposal(_proposal_request(request, payload, client), client, owner, store)
    return _json({"draft": draft, "research": research, "review": {"status": "requires_review", "human_approved": False}})


def _saved_proposal(request: Request, proposal_id: str, client: WorkspaceAccess, owner: WorkspaceAccess,
                    store: MarketEvidenceStore) -> dict[str, Any]:
    """A saved proposal as its evidence stands now. Unknown, foreign and malformed IDs give the same 404."""
    if request.query_params:
        raise _invalid()
    artifacts = _artifacts(client)
    try:
        saved = load_request(artifacts, proposal_id)
        reviews = load_reviews(artifacts, proposal_id)
    except LookupError as exc:
        raise HTTPException(404, "proposal_not_found") from exc
    except _UNAVAILABLE as exc:
        raise HTTPException(503, "proposal_unavailable") from exc
    # Research belongs to one operator workspace; another one's evidence must not stand in for it.
    if saved["research_workspace_id"] not in (None, owner.workspace_id):
        raise HTTPException(404, "proposal_not_found")
    draft, research, findings = _proposal(saved["request"], client, owner, store)
    versions = (research or {}).get("evidence_versions", ())
    document = client_document(
        proposal_id, client.workspace_id, saved["request"], draft, findings=findings,
        evidence_modes=sorted({item["evidence_mode"] for item in versions}))
    return {"saved": saved, "reviews": reviews, "draft": draft, "research": research, "document": document,
            "digest": review_digest(saved["request"], draft, research, document)}


def _proposal_view(proposal_id: str, found: Mapping[str, Any], reviews: list[dict[str, Any]],
                   client: WorkspaceAccess, owner: WorkspaceAccess) -> Response:
    try:
        preview = _client_export(found, client, owner)
    except HTTPException:  # not ready or not client safe: there is no document to show
        preview = None
    return _json({
        "schema": "consulting-proposal-v1", "proposal_id": proposal_id, "review_digest": found["digest"],
        "draft": found["draft"], "research": found["research"], "client_document": preview,
        "review": review_state(reviews, found["digest"]), "delivery": delivery_state(proposal_id),
    })


def _client_export(found: Mapping[str, Any], client: WorkspaceAccess, owner: WorkspaceAccess) -> dict[str, Any]:
    from backend.workspaces.registry import get_workspace_registry

    try:
        return build_client_export(
            found["draft"], found["document"], store=_artifacts(client), registry=get_workspace_registry(),
            private_ids=(owner.workspace_id,))
    except ProposalReviewError as exc:
        raise HTTPException(409, {"code": exc.code, "blockers": exc.blockers}) from None


@router.post("/api/consulting-research/proposals")
def save_consulting_proposal(
    request: Request,
    payload: dict,
    client: WorkspaceAccess = Depends(client_operator_access),
    owner: WorkspaceAccess = Depends(_access),
    store: MarketEvidenceStore = Depends(get_market_evidence_store),
):
    """Save a proposal request for review. Takes the proposal-draft body; the same body gives the same record."""
    body = _proposal_request(request, payload, client)
    try:
        oversize = len(json.dumps(body, allow_nan=False, ensure_ascii=False).encode()) > MAX_BYTES
    except ValueError:  # NaN, or half of a surrogate pair
        raise _invalid() from None
    if oversize:
        raise _invalid()
    _proposal(body, client, owner, store)  # refuses a bad request before anything is saved
    try:
        proposal_id = save_request(
            _artifacts(client), body, submitted_by=[client.issuer, client.subject], now=datetime.now(timezone.utc),
            research_workspace_id=owner.workspace_id if body.get("research") is not None else None)
    except ProposalReviewError as exc:
        raise HTTPException(422, {"code": "proposal_rejected", "reason": exc.code}) from None
    except _UNAVAILABLE as exc:
        raise HTTPException(503, "proposal_unavailable") from exc
    found = _saved_proposal(request, proposal_id, client, owner, store)
    return _proposal_view(proposal_id, found, found["reviews"], client, owner)


@router.get("/api/consulting-research/proposals/{proposal_id}")
def read_consulting_proposal(
    request: Request,
    proposal_id: str,
    client: WorkspaceAccess = Depends(client_operator_access),
    owner: WorkspaceAccess = Depends(_access),
    store: MarketEvidenceStore = Depends(get_market_evidence_store),
):
    """The proposal rebuilt from current evidence, with its review state."""
    found = _saved_proposal(request, proposal_id, client, owner, store)
    return _proposal_view(proposal_id, found, found["reviews"], client, owner)


@router.post("/api/consulting-research/proposals/{proposal_id}/review")
def review_consulting_proposal(
    request: Request,
    proposal_id: str,
    payload: dict,
    client: WorkspaceAccess = Depends(client_operator_access),
    owner: WorkspaceAccess = Depends(_access),
    store: MarketEvidenceStore = Depends(get_market_evidence_store),
):
    """Record the verified operator's decision on exactly the draft they read. It allows the export and nothing else."""
    if (payload.keys() != {"request_version", "review_digest", "decision"}
            or payload["request_version"] != "consulting-proposal-review-request-v1"
            or payload["decision"] not in DECISIONS or not isinstance(payload["review_digest"], str)):
        raise _invalid()
    found = _saved_proposal(request, proposal_id, client, owner, store)
    if payload["review_digest"] != found["digest"]:
        raise HTTPException(409, {"code": "proposal_changed", "blockers": []})
    if payload["decision"] == APPROVE:
        _client_export(found, client, owner)  # only something that can be exported can be approved
    try:
        reviews = record_review(
            _artifacts(client), proposal_id, decision=payload["decision"], digest=found["digest"],
            reviewer=[client.issuer, client.subject], submitted_by=found["saved"]["submitted_by"],
            now=datetime.now(timezone.utc))
    except ProposalReviewError as exc:
        raise HTTPException(409, {"code": exc.code, "blockers": exc.blockers}) from None
    except _UNAVAILABLE as exc:
        raise HTTPException(503, "proposal_unavailable") from exc
    return _proposal_view(proposal_id, found, reviews, client, owner)


@router.get("/api/consulting-research/proposals/{proposal_id}/export")
def export_consulting_proposal(
    request: Request,
    proposal_id: str,
    client: WorkspaceAccess = Depends(client_operator_access),
    owner: WorkspaceAccess = Depends(_access),
    store: MarketEvidenceStore = Depends(get_market_evidence_store),
):
    """The client-safe document, only while a person's approval covers the draft as it is now."""
    found = _saved_proposal(request, proposal_id, client, owner, store)
    state = review_state(found["reviews"], found["digest"])
    if not state["human_approved"]:
        raise HTTPException(409, {"code": _NOT_EXPORTABLE[state["status"]], "blockers": found["draft"]["blockers"]})
    return _json(_client_export(found, client, owner))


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
    selectors = _selectors(payload)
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
