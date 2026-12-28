"""Saved proposal requests, their human review, and the reviewed client export.

Only the request is saved, never a draft: every read rebuilds the draft from the current evidence, and a review
counts only while the rebuilt draft is the one that was reviewed. A review covers the wording of the document.
Sending it stays with the Approval Ledger, which blocks it.
"""
from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from datetime import datetime
from typing import Any

from backend.core.persistence import update_json
from backend.workspaces.artifact_store import ArtifactStore
from backend.workspaces.registry import WorkspaceRegistry
from evaluation.companyos.approval_ledger import make_request
from evaluation.secret_markers import contains_secret_shaped
from evaluation.trustos.client_workspace_isolation import check_workspace_leakage

from .findings import proposed_fee

EXPORT_SCHEMA = "consulting-proposal-client-export-v2"
APPROVE, REJECT = "approve_for_export", "reject"
DECISIONS = (APPROVE, REJECT)
NOTICE = "Planning draft. Not a quote, contract, invoice, launch approval, or authority to do work."
_PROPOSAL_ID = re.compile(r"consulting-proposal-[0-9a-f]{24}")
_REQUEST_FILE, _REVIEW_FILE = "consulting-proposal-request.json", "consulting-proposal-reviews.json"


class ProposalReviewError(ValueError):
    """A refusal with a stable code. ``blockers`` are the draft's own client-safe codes."""

    def __init__(self, code: str, blockers: list[str] | None = None) -> None:
        self.code = code
        self.blockers = list(blockers or [])
        super().__init__(code)


def _digest(value: Any) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest()


def _proposal_id(workspace_id: str, research_workspace_id: str | None, request: Mapping[str, Any]) -> str:
    return f"consulting-proposal-{_digest([workspace_id, research_workspace_id, request])[:24]}"


def _has_secret(value: Any) -> bool:
    if isinstance(value, Mapping):
        return any(_has_secret(key) or _has_secret(item) for key, item in value.items())
    if isinstance(value, list):
        return any(_has_secret(item) for item in value)
    return isinstance(value, str) and contains_secret_shaped(value)


def review_digest(request: Mapping[str, Any], draft: Mapping[str, Any], research: Mapping[str, Any] | None,
                  document: Mapping[str, Any]) -> str:
    """Identifies what a reviewer saw, including every word of the client document.

    The research run ID is left out because it changes every day.
    """
    seen = {key: value for key, value in (research or {}).items() if key != "run_id"}
    return _digest([request, draft["fingerprint"], seen, document])


def save_request(store: ArtifactStore, request: Mapping[str, Any], *, research_workspace_id: str | None,
                 submitted_by: list[str], now: datetime) -> str:
    """Save one request under an ID made from its content, so a repeat finds the first record."""
    if _has_secret(request):
        raise ProposalReviewError("invalid_request")
    workspace_id = store.workspace.workspace_id
    proposal_id = _proposal_id(workspace_id, research_workspace_id, request)

    def change(saved: dict[str, Any]) -> bool:
        if saved:
            return False
        saved.update(workspace_id=workspace_id, research_workspace_id=research_workspace_id, request=dict(request),
                     submitted_by=submitted_by, submitted_at=now.isoformat())
        return True

    update_json(store.path_for(proposal_id, _REQUEST_FILE), change)
    return proposal_id


def _read(path: str) -> Any:
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)


def load_request(store: ArtifactStore, proposal_id: str) -> dict[str, Any]:
    """The saved record. ``LookupError`` for an unknown ID, ``ValueError`` for a changed or unreadable file."""
    if _PROPOSAL_ID.fullmatch(proposal_id) is None:
        raise LookupError("unknown proposal")
    try:
        saved = _read(store.path_for(proposal_id, _REQUEST_FILE))
    except FileNotFoundError:
        raise LookupError("unknown proposal") from None
    workspace_id = store.workspace.workspace_id
    if (not isinstance(saved, dict) or not isinstance(saved.get("request"), dict)
            or saved.get("workspace_id") != workspace_id
            or _proposal_id(workspace_id, saved.get("research_workspace_id"), saved["request"]) != proposal_id):
        raise ValueError("saved proposal does not match its ID")
    return saved


def _reviews(saved: Any, store: ArtifactStore, proposal_id: str) -> list[dict[str, Any]]:
    if (not isinstance(saved, dict) or saved.get("workspace_id") != store.workspace.workspace_id
            or saved.get("proposal_id") != proposal_id or not isinstance(saved.get("reviews"), list)
            or not saved["reviews"]):
        raise ValueError("saved reviews do not match the proposal")
    return saved["reviews"]


def load_reviews(store: ArtifactStore, proposal_id: str) -> list[dict[str, Any]]:
    try:
        return _reviews(_read(store.path_for(proposal_id, _REVIEW_FILE)), store, proposal_id)
    except FileNotFoundError:
        return []


def review_state(reviews: list[dict[str, Any]], digest: str) -> dict[str, Any]:
    """The newest review, if it covers what the draft says now."""
    if not reviews:
        return {"status": "requires_review", "human_approved": False}
    latest = reviews[-1]
    if latest["review_digest"] != digest:
        return {"status": "outdated", "human_approved": False}
    approved = latest["decision"] == APPROVE
    return {"status": "approved_for_export" if approved else "rejected", "human_approved": approved,
            "reviewed_at": latest["reviewed_at"], "reviewed_by_submitter": latest["reviewed_by_submitter"]}


def delivery_state(proposal_id: str) -> dict[str, Any]:
    """What the Approval Ledger says about sending the document. A review never changes it."""
    request = make_request(
        approval_id=f"approval-{proposal_id}", request_type="customer_message", title="Send reviewed proposal to client",
        target_resource=proposal_id, side_effect_type="message", requested_mode="approval_required")
    return {"authority": "evaluation.companyos.approval_ledger", "request_type": request.request_type,
            "status": request.status, "external_action_performed": request.external_action_performed}


def client_document(proposal_id: str, workspace_id: str, request: Mapping[str, Any], draft: Mapping[str, Any], *,
                    evidence_modes: list[str], findings: Mapping[str, Any] | None) -> dict[str, Any]:
    """What the client would receive. Unchecked: only ``build_client_export`` lets it out."""
    scope = draft["scope"]
    return {
        "schema": EXPORT_SCHEMA,
        "workspace_id": workspace_id,
        "proposal_id": proposal_id,
        "notice": NOTICE,
        "scope": scope["text"],
        "inclusions": scope["inclusions"],
        "exclusions": scope["exclusions"],
        "assumptions": scope["assumptions"],
        "price": proposed_fee(request),
        "research_evidence_modes": evidence_modes,
        "research": findings,
        "client_export": draft["client_export"],
    }


def build_client_export(draft: Mapping[str, Any], document: Mapping[str, Any], *, store: ArtifactStore,
                        registry: WorkspaceRegistry, private_ids: tuple[str, ...]) -> dict[str, Any]:
    """The client's document. Refused unless the draft is ready and every field passes the TrustOS boundary.

    ``private_ids`` are workspace IDs that must not appear in it, such as the operator's own workspace.
    """
    if draft["status"] != "draft_ready" or draft["blockers"] or not draft["client_export"]:
        raise ProposalReviewError("proposal_not_ready", draft["blockers"])

    def unsafe(value: Any) -> bool:
        text = json.dumps(value, ensure_ascii=False).casefold()
        return bool(_has_secret(value) or any(item.casefold() in text for item in private_ids)
                    or check_workspace_leakage({"document": value}, client_safe=True,
                                               current_workspace_id=store.workspace.workspace_id, registry=registry))

    if unsafe(document):
        # Says whether to fix the wording of the request or the stored evidence.
        blockers = ["research_findings_not_client_safe"] if unsafe(document["research"]) else []
        raise ProposalReviewError("proposal_not_client_safe", blockers)
    return {**document, "document_sha256": _digest(document)}


def record_review(store: ArtifactStore, proposal_id: str, *, decision: str, digest: str, reviewer: list[str],
                  submitted_by: list[str], now: datetime) -> list[dict[str, Any]]:
    """Append one decision. A repeat adds nothing, and a rejected draft can't be approved later without a change."""
    if decision not in DECISIONS:
        raise ProposalReviewError("invalid_decision")
    result: list[dict[str, Any]] = []

    def change(saved: dict[str, Any]) -> bool:
        reviews = _reviews(saved, store, proposal_id) if saved else []
        result[:] = reviews
        if reviews and (reviews[-1]["review_digest"], reviews[-1]["decision"]) == (digest, decision):
            return False
        if decision == APPROVE and any((r["review_digest"], r["decision"]) == (digest, REJECT) for r in reviews):
            raise ProposalReviewError("proposal_already_rejected")
        result.append({"review_digest": digest, "decision": decision, "reviewer": reviewer,
                       "reviewed_at": now.isoformat(), "reviewed_by_submitter": reviewer == submitted_by})
        saved.update(workspace_id=store.workspace.workspace_id, proposal_id=proposal_id, reviews=list(result))
        return True

    update_json(store.path_for(proposal_id, _REVIEW_FILE), change)
    return result
