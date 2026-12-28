"""Durable, workspace-scoped market-research evidence.

Evidence enters from server-side code only: the operator import command and the
gated collector. No HTTP route writes here, so a client payload can never become
authoritative evidence.

* Every read re-checks membership, workspace type and role in the same
  transaction as the data it returns.
* ``record`` is all-or-nothing across pillars and idempotent: content equal to
  the newest version returns that version instead of adding one.
* Versions are explicit, append-only and never reused; pillars written together
  share one version. Freshness is evaluated by the report
  builder at read time; ``expires_at`` is a retention limit and hides a row as
  soon as it passes, whether or not ``purge_expired`` has run.
"""
from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass, fields
from datetime import datetime, timezone
from typing import Any

from backend.identity.errors import StorageUnavailable
from backend.identity.repository import OWNER_TYPE, PostgresWorkspaceRepository
from backend.identity.roles import INTELLIGENCE_RUN
from backend.identity.workspaces import WorkspaceAccess
from services.market_research_evidence.identity import validate_candidate_id

from .schemas import OFFERING_KINDS

PILLARS = ("marketplace_report", "supplier_report", "consumer_report")
MAX_BYTES = 512 * 1024
IMPORT_MODES = frozenset({"sanitized_report", "manual", "manual_import", "derived"})
LIVE_MODE = "live_readonly"

_FILTERS = ("candidate_id", "geography", "language", "category", "buyer_context")
_SUBJECT_COLUMNS = "candidate_id, query, geography, language, category, buyer_context, offering_kind"


@dataclass(frozen=True)
class ResearchSubject:
    """One research question. Everything except ``offering_kind`` identifies it."""

    candidate_id: str
    query: str
    geography: str = ""
    language: str = ""
    category: str = ""
    buyer_context: str = ""
    offering_kind: str = "unknown"

    def __post_init__(self) -> None:
        validate_candidate_id(self.candidate_id)
        for item in fields(self):
            value = getattr(self, item.name)
            if not isinstance(value, str) or value != value.strip() or len(value) > 512 or not storable(value):
                raise ValueError(f"invalid subject {item.name}")
        if not self.query or self.offering_kind not in OFFERING_KINDS:
            raise ValueError("invalid subject")

    @property
    def subject_id(self) -> str:
        key = [self.candidate_id, self.query, self.geography, self.language, self.category, self.buyer_context]
        return hashlib.sha256(json.dumps(key, ensure_ascii=False).encode()).hexdigest()


@dataclass(frozen=True)
class EvidenceVersion:
    pillar: str
    version: int
    sha256: str
    evidence_mode: str
    recorded_at: str
    created: bool = False


@dataclass(frozen=True)
class StoredEvidence:
    workspace_id: str
    subject: ResearchSubject
    pillars: Mapping[str, dict]
    versions: tuple[EvidenceVersion, ...]


def storable(text: str) -> bool:
    """PostgreSQL text holds no NUL and no lone surrogate; other control characters have no use in a selector."""
    return not any(ord(char) < 32 or 0xD800 <= ord(char) <= 0xDFFF for char in text)


def timestamp(moment: datetime) -> str:
    """One fixed-width UTC form, so stored text sorts in time order."""
    if moment.utcoffset() is None:
        raise ValueError("timestamps must be timezone-aware")
    return moment.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")


def get_market_evidence_store() -> "MarketEvidenceStore":
    """Default provider: unavailable until a deployment installs a store."""
    raise StorageUnavailable()


class MarketEvidenceStore(PostgresWorkspaceRepository):
    """Shares the identity repository's connection, transaction and error handling."""

    def _sql(self, text: str) -> str:
        return text.replace("?", "%s") if self._paramstyle == "format" else text

    def record(
        self,
        workspace_id: str,
        subject: ResearchSubject,
        pillars: Mapping[str, Mapping[str, Any]],
        *,
        now: datetime,
        expires_at: datetime | None = None,
    ) -> tuple[EvidenceVersion, ...]:
        """Store operator-supplied pillars atomically. The caller is trusted server-side code.

        Live evidence is refused here; it needs ``ResearchGrantStore.record_granted``.
        """
        return self._record(workspace_id, subject, pillars, now, lambda cursor: (None, expires_at))

    def _record(
        self,
        workspace_id: str,
        subject: ResearchSubject,
        pillars: Mapping[str, Mapping[str, Any]],
        now: datetime,
        authorize: Callable[[Any], tuple[str | None, datetime | None]],
        allowed: frozenset[str] = IMPORT_MODES,
    ) -> tuple[EvidenceVersion, ...]:
        """``authorize`` runs inside the write transaction and returns (grant ID, expiry)."""
        if not pillars or set(pillars) - set(PILLARS):
            raise ValueError("unknown or missing evidence pillar")
        encoded: dict[str, tuple[str, str, str]] = {}
        for pillar, report in sorted(pillars.items()):
            mode = report.get("evidence_mode") if isinstance(report, Mapping) else None
            if mode not in allowed:
                raise ValueError("unsupported evidence mode")
            body = json.dumps(report, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
            if len(body.encode()) > MAX_BYTES or "\x00" in body:
                raise ValueError("evidence body is not storable")
            encoded[pillar] = (body, hashlib.sha256(body.encode()).hexdigest(), mode)
        stamp = timestamp(now)

        def operation(cursor: Any) -> tuple[EvidenceVersion, ...]:
            cursor.execute(self._sql(
                f"INSERT INTO market_research_subjects (subject_id, workspace_id, {_SUBJECT_COLUMNS}, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT (workspace_id, subject_id) DO NOTHING"
            ), (subject.subject_id, workspace_id, *(getattr(subject, f.name) for f in fields(subject)), stamp))
            # Takes the row lock, so writers of one subject go one after another.
            cursor.execute(self._sql(
                "UPDATE market_research_subjects SET revision = revision WHERE workspace_id = ? AND subject_id = ?"
            ), (workspace_id, subject.subject_id))
            cursor.execute(self._sql(
                "SELECT offering_kind, revision FROM market_research_subjects WHERE workspace_id = ? AND subject_id = ?"
            ), (workspace_id, subject.subject_id))
            kind, revision = cursor.fetchone()
            # After the lock wait, or a revocation committed during it would be missed.
            grant_id, expires_at = authorize(cursor)
            expiry = timestamp(expires_at) if expires_at is not None else None
            if kind != subject.offering_kind:
                raise ValueError("subject already exists with another offering kind")
            version = revision + 1
            results = []
            for pillar, (body, digest, mode) in encoded.items():
                cursor.execute(self._sql(
                    "SELECT version, sha256, recorded_at, expires_at, grant_id FROM market_evidence "
                    "WHERE workspace_id = ? AND subject_id = ? AND pillar = ? ORDER BY version DESC LIMIT 1"
                ), (workspace_id, subject.subject_id, pillar))
                latest = cursor.fetchone()
                live = latest is not None and (latest[3] is None or latest[3] > stamp)
                # A repeated live read keeps the first, earlier limit. A manual limit must match, never be dropped.
                same_limit = grant_id is not None or (latest is not None and latest[3] == expiry)
                if live and latest[1] == digest and latest[4] == grant_id and same_limit:
                    results.append(EvidenceVersion(pillar, latest[0], digest, mode, latest[2]))
                    continue
                cursor.execute(self._sql(
                    "INSERT INTO market_evidence (workspace_id, subject_id, pillar, version, sha256, evidence_mode, "
                    "grant_id, body, recorded_at, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
                ), (workspace_id, subject.subject_id, pillar, version, digest, mode, grant_id, body, stamp, expiry))
                results.append(EvidenceVersion(pillar, version, digest, mode, stamp, True))
            if any(item.created for item in results):
                cursor.execute(self._sql(
                    "UPDATE market_research_subjects SET revision = ? WHERE workspace_id = ? AND subject_id = ?"
                ), (version, workspace_id, subject.subject_id))
            return tuple(results)

        return self._run(operation, write=True)

    def resolve(self, access: WorkspaceAccess, selectors: Mapping[str, str], *, now: datetime) -> StoredEvidence:
        """Newest unexpired version of each pillar for the one subject that matches.

        Raises ``LookupError`` when nothing matches or more than one subject does:
        choosing between candidates is the caller's decision, never a guess here.
        """
        if not selectors.get("query") or set(selectors) - {"query", *_FILTERS}:
            raise LookupError("no match")
        names = ["query", *(name for name in _FILTERS if name in selectors)]
        stamp = timestamp(now)

        def operation(cursor: Any) -> tuple[Any, list[Any]]:
            self._require_access(cursor, access, OWNER_TYPE, INTELLIGENCE_RUN)
            where = " AND ".join(f"s.{name} = ?" for name in names)
            cursor.execute(self._sql(
                f"SELECT s.subject_id, {_SUBJECT_COLUMNS} FROM market_research_subjects s "
                f"WHERE s.workspace_id = ? AND {where} AND EXISTS (SELECT 1 FROM market_evidence e "
                "WHERE e.workspace_id = s.workspace_id AND e.subject_id = s.subject_id "
                "AND (e.expires_at IS NULL OR e.expires_at > ?)) LIMIT 2"
            ), (access.workspace_id, *(selectors[name] for name in names), stamp))
            subjects = cursor.fetchall()
            if len(subjects) != 1:
                raise LookupError("no single match")
            # One statement, so all pillars come from the same committed state.
            cursor.execute(self._sql(
                "SELECT e.pillar, e.version, e.sha256, e.evidence_mode, e.recorded_at, e.body FROM market_evidence e "
                "WHERE e.workspace_id = ? AND e.subject_id = ? AND e.version = (SELECT MAX(n.version) FROM market_evidence n "
                "WHERE n.workspace_id = e.workspace_id AND n.subject_id = e.subject_id AND n.pillar = e.pillar "
                "AND (n.expires_at IS NULL OR n.expires_at > ?)) ORDER BY e.pillar"
            ), (access.workspace_id, subjects[0][0], stamp))
            return subjects[0], cursor.fetchall()

        row, evidence = self._run(operation)
        if not evidence:
            raise LookupError("no match")
        pillars, versions = {}, []
        for pillar, version, digest, mode, recorded_at, body in evidence:
            if hashlib.sha256(body.encode()).hexdigest() != digest:
                raise ValueError("stored evidence does not match its digest")
            pillars[pillar] = json.loads(body)
            versions.append(EvidenceVersion(pillar, version, digest, mode, recorded_at))
        return StoredEvidence(access.workspace_id, ResearchSubject(*row[1:]), pillars, tuple(versions))

    def list_subjects(self, access: WorkspaceAccess, *, now: datetime, limit: int) -> list[tuple[ResearchSubject, tuple[str, ...]]]:
        """Newest ``limit`` subjects, each with the evidence_mode of every pillar that has unexpired evidence."""
        stamp = timestamp(now)

        def operation(cursor: Any) -> list[Any]:
            self._require_access(cursor, access, OWNER_TYPE, INTELLIGENCE_RUN)
            newest = "SELECT subject_id FROM market_research_subjects WHERE workspace_id = ? ORDER BY created_at DESC, subject_id LIMIT ?"
            # One statement, so a subject and its evidence come from the same committed state.
            cursor.execute(self._sql(
                f"SELECT s.subject_id, {_SUBJECT_COLUMNS}, e.evidence_mode "
                f"FROM market_research_subjects s JOIN ({newest}) p ON p.subject_id = s.subject_id "
                "LEFT JOIN market_evidence e ON e.workspace_id = s.workspace_id AND e.subject_id = s.subject_id "
                "AND e.version = (SELECT MAX(n.version) FROM market_evidence n WHERE n.workspace_id = e.workspace_id "
                "AND n.subject_id = e.subject_id AND n.pillar = e.pillar AND (n.expires_at IS NULL OR n.expires_at > ?)) "
                "WHERE s.workspace_id = ? ORDER BY s.created_at DESC, s.subject_id, e.pillar"
            ), (access.workspace_id, limit, stamp, access.workspace_id))
            return cursor.fetchall()

        found: dict[str, tuple[ResearchSubject, list[str]]] = {}
        for subject_id, *columns, mode in self._run(operation):
            entry = found.setdefault(subject_id, (ResearchSubject(*columns), []))
            if mode is not None:
                entry[1].append(mode)
        return [(subject, tuple(current)) for subject, current in found.values()]

    def purge_expired(self, *, now: datetime) -> int:
        """Delete evidence past its retention limit, in every workspace."""

        def operation(cursor: Any) -> int:
            cursor.execute(self._sql("DELETE FROM market_evidence WHERE expires_at <= ?"), (timestamp(now),))
            return cursor.rowcount

        return self._run(operation, write=True)
