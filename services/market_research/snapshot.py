"""Resolve one operator-provisioned inline manifest, never a request-supplied path."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .report import build_market_research_report
from .schemas import MarketResearchRequest

MAX_BYTES = 512 * 1024
PILLARS = ("marketplace_report", "supplier_report", "consumer_report")


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def _check_modes(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if key in {"evidence_mode", "evidence_class", "provenance"} and item not in (
                "sanitized_report", "manual", "manual_import", "derived", "unavailable"
            ):
                raise ValueError("unsupported source classification")
            if key in {"is_live", "live_validated", "fixture_only", "authenticated_observation"} and item is not False:
                raise ValueError("unsupported evidence claim")
            _check_modes(item)
    elif isinstance(value, list):
        for item in value:
            _check_modes(item)


def resolve_snapshot(path: Path, *, workspace_id: str, selectors: dict[str, str]) -> dict:
    """Read an exact workspace/query match and re-evaluate freshness as of today."""
    if not path.is_file():
        raise ValueError("missing snapshot")
    with path.open("rb") as stream:
        raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("oversize snapshot")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(data, dict) or not workspace_id or data.get("workspace_id") != workspace_id:
        raise LookupError("no match")
    if data.keys() - {*PILLARS, "candidate_id", "workspace_id", "offering_kind", "geography",
                      "language", "as_of", "category", "buyer_context"}:
        raise ValueError("unsupported manifest")
    for key in ("candidate_id", "geography", "language", "offering_kind", "category", "buyer_context"):
        if key in data or key == "candidate_id":
            value = data.get(key)
            if not isinstance(value, str) or not value.strip() or len(value) > 512:
                raise ValueError("invalid manifest selector")
    if any(data.get(k) != v for k, v in selectors.items() if k != "query"):
        raise LookupError("no match")
    pillars = {k: data[k] for k in PILLARS if data.get(k) is not None}
    if not pillars or not selectors.get("query"):
        raise LookupError("no match")
    _check_modes(pillars)
    for pillar in pillars.values():
        if not isinstance(pillar, dict) or not pillar.get("evidence_mode"):
            raise ValueError("missing source mode")
        rows = pillar.get("candidates")
        if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
            raise ValueError("expected single candidate")
        if rows[0].get("candidate_id") != data.get("candidate_id") or rows[0].get("query") != selectors["query"]:
            raise LookupError("no match")
    request = MarketResearchRequest(
        workspace_id=workspace_id,
        candidate_id=data.get("candidate_id"),
        geography=data.get("geography", ""),
        language=data.get("language", ""),
        offering_kind=data.get("offering_kind", "unknown"),
        as_of=datetime.now(timezone.utc).date().isoformat(),
        **pillars,
    )
    return build_market_research_report(request).to_dict()
