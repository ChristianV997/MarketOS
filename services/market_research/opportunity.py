"""Feed stored evidence to the canonical opportunity-discovery engine.

``run_discovery`` already owns synthesis, Decimal economics and the TrustOS
export. This only translates contracts: offering names, evidence labels,
freshness and size limits. Costs are never derived from evidence here; anything
the operator did not supply stays a named missing input.
"""
from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from backend.workspaces.client_workspace import ClientWorkspace
from backend.workspaces.registry import WorkspaceRegistry
from services.market_research_evidence.freshness import classify_freshness
from services.opportunity_discovery.service import DiscoveryRun, run_discovery

from .evidence_store import LIVE_MODE, StoredEvidence
from .report import DEFAULT_FRESHNESS_DAYS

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
