"""Validate operator evidence for storage, and rebuild a report from stored evidence."""
from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import Any

from .evidence_store import IMPORT_MODES, LIVE_MODE, MAX_BYTES, PILLARS, ResearchSubject, StoredEvidence
from .report import build_market_research_report
from .schemas import MarketResearchRequest

_SUBJECT_FIELDS = ("candidate_id", "geography", "language", "category", "buyer_context", "offering_kind")
_CLAIM_KEYS = {"evidence_mode", "evidence_class", "provenance"}
_LIVE_CLAIM_KEYS = {"is_live", "live_validated", "fixture_only", "authenticated_observation"}


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


def _check_modes(value: Any, allowed: frozenset[str]) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            if key in _CLAIM_KEYS and item not in allowed:
                raise ValueError("unsupported source classification")
            if key in _LIVE_CLAIM_KEYS and item is not False:
                raise ValueError("unsupported evidence claim")
            _check_modes(item, allowed)
    elif isinstance(value, list):
        for item in value:
            _check_modes(item, allowed)


def check_pillars(subject: ResearchSubject, pillars: Mapping[str, Any], allowed: frozenset[str]) -> None:
    """Each pillar must describe exactly this subject and claim only an allowed source."""
    if not pillars:
        raise ValueError("no evidence")
    for pillar in pillars.values():
        if not isinstance(pillar, dict) or not pillar.get("evidence_mode"):
            raise ValueError("missing source mode")
        _check_modes(pillar, allowed)
        rows = pillar.get("candidates")
        if not isinstance(rows, list) or len(rows) != 1 or not isinstance(rows[0], dict):
            raise ValueError("expected single candidate")
        if rows[0].get("candidate_id") != subject.candidate_id or rows[0].get("query") != subject.query:
            raise ValueError("evidence describes another subject")


def parse_manifest(raw: bytes, *, workspace_id: str) -> tuple[ResearchSubject, dict[str, dict]]:
    """Validate one operator manifest. Nothing is stored unless a report can be built from it."""
    if len(raw) > MAX_BYTES:
        raise ValueError("oversize manifest")
    data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
    if not isinstance(data, dict) or data.keys() - {*PILLARS, *_SUBJECT_FIELDS, "workspace_id", "as_of"}:
        raise ValueError("unsupported manifest")
    if not workspace_id or data.get("workspace_id") != workspace_id:
        raise ValueError("manifest belongs to another workspace")
    pillars = {name: data[name] for name in PILLARS if data.get(name) is not None}
    try:
        query = next(iter(pillars.values()))["candidates"][0]["query"]
    except (StopIteration, KeyError, IndexError, TypeError):
        raise ValueError("no evidence") from None
    subject = ResearchSubject(query=query, **{name: data[name] for name in _SUBJECT_FIELDS if name in data})
    check_pillars(subject, pillars, IMPORT_MODES)
    build_report(workspace_id, subject, pillars)
    return subject, pillars


def build_report(workspace_id: str, subject: ResearchSubject, pillars: Mapping[str, dict], *, now: datetime | None = None) -> dict:
    """Run the canonical report builder with freshness evaluated as of ``now``."""
    return build_market_research_report(MarketResearchRequest(
        workspace_id=workspace_id,
        candidate_id=subject.candidate_id,
        geography=subject.geography,
        language=subject.language,
        offering_kind=subject.offering_kind,
        as_of=(now or datetime.now(timezone.utc)).astimezone(timezone.utc).date().isoformat(),
        **pillars,
    )).to_dict()


def verify_stored(workspace_id: str, stored: StoredEvidence) -> None:
    """Re-check stored rows before use: the version row, not the body, says whether evidence was granted."""
    if stored.workspace_id != workspace_id:
        raise ValueError("evidence belongs to another workspace")
    for item in stored.versions:
        allowed = frozenset({LIVE_MODE}) if item.evidence_mode == LIVE_MODE else IMPORT_MODES
        check_pillars(stored.subject, {item.pillar: stored.pillars[item.pillar]}, allowed)


def report_from_evidence(workspace_id: str, stored: StoredEvidence, *, now: datetime | None = None) -> dict:
    verify_stored(workspace_id, stored)
    return build_report(workspace_id, stored.subject, stored.pillars, now=now)
