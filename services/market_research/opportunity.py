"""Feed stored evidence to the canonical opportunity-discovery engine.

``run_discovery`` already owns synthesis, Decimal economics and the TrustOS
export. This only translates contracts: offering names, evidence labels,
freshness and size limits. Costs are never derived from evidence here; anything
the operator did not supply stays a named missing input.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from backend.commerce.owner_opportunity_read_model import build_owner_opportunity_read_model
from backend.workspaces.client_workspace import ClientWorkspace
from backend.workspaces.registry import WorkspaceRegistry
from services.client_safe_product_opportunity_report import (
    ClientSafeProductOpportunityReportError,
    build_client_safe_product_opportunity_report,
)
from services.market_research_evidence.freshness import classify_freshness
from services.opportunity_discovery.service import DiscoveryRun, run_discovery

from .evidence_store import LIVE_MODE, StoredEvidence
from .report import DEFAULT_FRESHNESS_DAYS
from .snapshot import verify_stored

REVIEW_SCHEMA = "stored-opportunity-review-v1"

_OFFERING = {"goods": "product"}
_PILLAR = {
    "marketplace_report": ("marketplace", "demand"),
    "supplier_report": ("supplier", "supply"),
    "consumer_report": ("consumer", "consumer"),
}
# Discovery accepts 2,000 nodes for the whole payload. Scores already reflect every row.
_MAX_ROWS = 10


def _bounded(report: Mapping[str, Any]) -> dict[str, Any]:
    row = dict(report["candidates"][0])
    for name in ("evidence", "offers"):
        if isinstance(row.get(name), list):
            row[name] = row[name][:_MAX_ROWS]
    return {**report, "candidates": [row]}


def discovery_payload(
    stored: StoredEvidence, *, run_id: str, now: datetime, economics: Mapping[str, Any] | None = None
) -> dict[str, Any]:
    subject = stored.subject
    as_of = now.astimezone(timezone.utc).date().isoformat()
    evidence, reports = [], {}
    for version in stored.versions:
        name, area = _PILLAR[version.pillar]
        report = stored.pillars[version.pillar]
        row = report["candidates"][0]
        observed_at = str(row.get("observed_at") or row.get("as_of") or "")
        freshness = classify_freshness(observed_at, as_of, freshness_days=DEFAULT_FRESHNESS_DAYS)
        freshness = {"supplied": "current", "missing": "unknown"}.get(freshness, freshness)
        reports[name] = _bounded(report)
        evidence.append({
            "evidence_id": f"{name}-v{version.version}",
            "area": area,
            "status": "observed_fact" if version.evidence_mode == LIVE_MODE else "hypothesis",
            "evidence_class": "observed" if version.evidence_mode == LIVE_MODE else "manual",
            "source_type": name,
            "source_ref": f"evidence://{name}/{version.sha256[:16]}/v{version.version}",
            "freshness": freshness,
        })
    candidate = {
        "candidate_id": subject.candidate_id,
        "name": subject.query,
        "offering_kind": _OFFERING.get(subject.offering_kind, subject.offering_kind),
        "category": subject.category or "unknown",
        "evidence": evidence,
        "economics": dict(economics or {}),
        "reports": reports,
    }
    if subject.geography:
        candidate["geography"] = {"destination_country": subject.geography}
    return {"run_id": run_id, "candidates": [candidate]}


def evaluate_stored_opportunity(
    stored: StoredEvidence,
    *,
    run_id: str,
    now: datetime,
    economics: Mapping[str, Any] | None = None,
    workspace: ClientWorkspace | None = None,
    registry: WorkspaceRegistry | None = None,
) -> DiscoveryRun:
    """One read-only evaluation. ``workspace`` and ``registry`` enable the TrustOS export."""
    if workspace is not None and workspace.workspace_id != stored.workspace_id:
        raise ValueError("evidence belongs to another workspace")
    payload = discovery_payload(stored, run_id=run_id, now=now, economics=economics)
    return run_discovery("evaluate", payload, workspace=workspace, registry=registry)


def review_stored_opportunity(
    stored: StoredEvidence,
    *,
    workspace: ClientWorkspace,
    registry: WorkspaceRegistry,
    now: datetime,
    economics: Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Operator view plus client-safe projection of one stored subject. Approves and stores nothing.

    ``run_id`` follows from the evidence, costs and evaluation date, so a repeat gives the same review.
    A projection the export boundary refuses is reported as unavailable; the operator view still shows why.
    """
    verify_stored(workspace.workspace_id, stored)
    versions = [{"pillar": v.pillar, "version": v.version, "sha256": v.sha256, "evidence_mode": v.evidence_mode,
                 "recorded_at": v.recorded_at} for v in stored.versions]
    as_of = now.astimezone(timezone.utc).date().isoformat()
    key = json.dumps([stored.workspace_id, stored.subject.subject_id, versions, dict(economics or {}), as_of],
                     sort_keys=True, default=str)
    payload = discovery_payload(
        stored, run_id=f"review-{hashlib.sha256(key.encode()).hexdigest()[:24]}", now=now, economics=economics)
    operator_view = build_owner_opportunity_read_model(
        "evaluate", payload, workspace=workspace, registry=registry).to_dict()
    try:
        client_view = {"status": "requires_review", "report": build_client_safe_product_opportunity_report(
            "evaluate", payload, workspace=workspace, registry=registry).to_dict()}
    except ClientSafeProductOpportunityReportError as exc:
        client_view = {"status": "unavailable", "reason": exc.code}
    return {
        "schema": REVIEW_SCHEMA,
        "workspace_id": stored.workspace_id,
        "as_of": as_of,
        "evidence_source": "market_evidence_store",
        "evidence_versions": versions,
        "operator_view": operator_view,
        "client_view": client_view,
        "review": {"status": "requires_review", "human_approved": False},
        "read_only": True,
        "network_calls": False,
        "mutated": False,
    }
