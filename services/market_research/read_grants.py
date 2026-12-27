"""Server-side store behind ``evaluation.companyos.research_read_grant``.

This supplies what that contract says a trusted authority must provide: grant
provenance, usage counts and revocation. It decides nothing itself: ``reserve``
calls ``evaluate_read_grant`` with counts read under a lock and records the
request only when the answer is ``contract_satisfied``.

Nothing in the running application issues a grant or calls ``reserve``. The
canonical registry has no active credential, so every decision is ``blocked``
until an operator completes the review described in the read-grant ADR.
"""
from __future__ import annotations

import dataclasses
import json
import uuid
from collections.abc import Callable, Mapping
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from backend.identity.errors import WorkspaceAccessDenied
from backend.identity.repository import OWNER_TYPE
from backend.identity.roles import INTELLIGENCE_RUN
from backend.identity.workspaces import WorkspaceAccess
from evaluation.companyos.credential_registry import CredentialReference, ProviderCapability
from evaluation.companyos.research_read_grant import (
    GrantUsage,
    ReadGrant,
    ReadGrantDecision,
    ReadRequest,
    evaluate_read_grant,
)

from .evidence_store import LIVE_MODE, EvidenceVersion, MarketEvidenceStore, ResearchSubject, timestamp

_TIMES = ("issued_at", "expires_at", "revoked_at")
_TUPLES = ("scope_ids", "fields", "regions")


class GrantNotFound(LookupError):
    """The workspace has no usable grant with this ID. A foreign one, or one whose approver lost the role, looks the same."""


def _encode(grant: ReadGrant) -> str:
    values = dataclasses.asdict(grant)
    for name in (*_TIMES, "revocation_ref"):
        values.pop(name)
    return json.dumps(values, sort_keys=True, separators=(",", ":"), allow_nan=False)


def _parse(stamp: str | None) -> datetime | None:
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc) if stamp else None


def _decode(row: Any) -> ReadGrant:
    body, issued, expires, revoked, reference = row
    values = json.loads(body)
    for name in _TUPLES:
        values[name] = tuple(values[name])
    return ReadGrant(
        **values, issued_at=_parse(issued), expires_at=_parse(expires), revoked_at=_parse(revoked), revocation_ref=reference
    )


class _CountedUsage:
    """The authority for one evaluation, backed by counts from the open transaction."""

    def __init__(self, stored: ReadGrant, usage: GrantUsage) -> None:
        self._stored, self._usage = stored, usage

    def verify(self, grant: ReadGrant, *, now: datetime) -> bool:
        return grant == self._stored

    def usage(self, grant: ReadGrant, *, now: datetime) -> GrantUsage:
        return self._usage


class ResearchGrantStore(MarketEvidenceStore):
    _COLUMNS = "body, issued_at, expires_at, revoked_at, revocation_ref"

    def issue(self, access: WorkspaceAccess, grant: ReadGrant) -> None:
        """Record a grant whose approver is the verified caller, for the caller's own workspace."""
        if grant.approver_id != access.subject or grant.workspace_id != access.workspace_id:
            raise WorkspaceAccessDenied()
        if grant.revoked_at is not None or grant.revocation_ref:
            raise ValueError("a new grant cannot be revoked")

        def operation(cursor: Any) -> None:
            self._require_access(cursor, access, OWNER_TYPE, INTELLIGENCE_RUN)
            cursor.execute(self._sql(
                "INSERT INTO research_read_grants (grant_id, workspace_id, approver_issuer, approver_subject, body, "
                "issued_at, expires_at) VALUES (?, ?, ?, ?, ?, ?, ?)"
            ), (grant.grant_id, grant.workspace_id, access.issuer, access.subject, _encode(grant),
                timestamp(grant.issued_at), timestamp(grant.expires_at)))

        self._run(operation, write=True)

    def _load(self, cursor: Any, access: WorkspaceAccess, grant_id: str) -> ReadGrant:
        # The approver must still be an operator of the workspace: losing that role ends their grants.
        cursor.execute(self._sql(
            f"SELECT {self._COLUMNS}, approver_issuer, approver_subject FROM research_read_grants "
            "WHERE grant_id = ? AND workspace_id = ?"
        ), (grant_id, access.workspace_id))
        row = cursor.fetchone()
        if row is None:
            raise GrantNotFound("no such grant")
        approver = dataclasses.replace(access, issuer=row[5], subject=row[6])
        try:
            self._require_access(cursor, approver, OWNER_TYPE, INTELLIGENCE_RUN)
        except WorkspaceAccessDenied:
            raise GrantNotFound("no such grant") from None
        return _decode(row[:5])

    def get(self, access: WorkspaceAccess, grant_id: str) -> ReadGrant:
        def operation(cursor: Any) -> ReadGrant:
            self._require_access(cursor, access, OWNER_TYPE, INTELLIGENCE_RUN)
            return self._load(cursor, access, grant_id)

        return self._run(operation)

    def revoke(self, access: WorkspaceAccess, grant_id: str, *, reference: str, now: datetime) -> None:
        """Permanent. The next reservation is refused; a request already sent is not recalled."""

        def operation(cursor: Any) -> None:
            self._require_access(cursor, access, OWNER_TYPE, INTELLIGENCE_RUN)
            cursor.execute(self._sql(
                "UPDATE research_read_grants SET revoked_at = COALESCE(revoked_at, ?), "
                "revocation_ref = CASE WHEN revoked_at IS NULL THEN ? ELSE revocation_ref END "
                "WHERE grant_id = ? AND workspace_id = ?"
            ), (timestamp(now), reference, grant_id, access.workspace_id))
            if cursor.rowcount != 1:
                raise GrantNotFound("no such grant")

        self._run(operation, write=True)

    def _count(self, cursor: Any, column: str, value: str, since: datetime) -> tuple[int, Decimal]:
        # column is one of two constants below, never input.
        cursor.execute(self._sql(
            f"SELECT calls, estimated_cost FROM research_read_usage WHERE {column} = ? AND reserved_at > ?"
        ), (value, timestamp(since)))
        rows = cursor.fetchall()
        return sum(row[0] for row in rows), sum((Decimal(row[1]) for row in rows), Decimal(0))

    def reserve(
        self,
        access: WorkspaceAccess,
        grant_id: str,
        request: ReadRequest,
        *,
        credential: CredentialReference | None,
        capability: ProviderCapability | None,
        clock: Callable[[], datetime],
    ) -> ReadGrantDecision:
        """Decide one request and, if allowed, count it before it is sent."""

        def operation(cursor: Any) -> ReadGrantDecision:
            self._require_access(cursor, access, OWNER_TYPE, INTELLIGENCE_RUN)
            meter = self._load(cursor, access, grant_id).credential_id
            cursor.execute(self._sql(
                "INSERT INTO research_read_meters (credential_id) VALUES (?) ON CONFLICT (credential_id) DO NOTHING"
            ), (meter,))
            cursor.execute(self._sql(
                "UPDATE research_read_meters SET reservations = reservations + 1 WHERE credential_id = ?"
            ), (meter,))
            grant = self._load(cursor, access, grant_id)  # again, now that this credential is locked
            now = clock()  # after the lock wait, or a grant that just expired could still pass
            month = now.astimezone(timezone.utc).replace(day=1, hour=0, minute=0, second=0, microsecond=0)
            usage = GrantUsage(
                spent_this_month=float(self._count(cursor, "credential_id", meter, month - timedelta(microseconds=1))[1]),
                calls_in_window=self._count(cursor, "grant_id", grant_id, now - timedelta(seconds=grant.window_seconds))[0],
                calls_in_last_minute=self._count(cursor, "credential_id", meter, now - timedelta(minutes=1))[0],
                calls_in_last_day=self._count(cursor, "credential_id", meter, now - timedelta(days=1))[0],
            )
            decision = evaluate_read_grant(
                request, grant, verified_workspace_id=access.workspace_id, credential=credential,
                capability=capability, now=now, authority=_CountedUsage(grant, usage),
            )
            if decision.status == "contract_satisfied":
                cursor.execute(self._sql(
                    "INSERT INTO research_read_usage (usage_id, grant_id, credential_id, calls, estimated_cost, reserved_at) "
                    "VALUES (?, ?, ?, ?, ?, ?)"
                ), (uuid.uuid4().hex, grant_id, meter, request.requested_calls, str(Decimal(str(request.estimated_cost))),
                    timestamp(now)))
            return decision

        return self._run(operation, write=True)

    def record_granted(
        self,
        access: WorkspaceAccess,
        grant_id: str,
        subject: ResearchSubject,
        pillars: Mapping[str, Mapping[str, Any]],
        *,
        read_since: datetime,
        now: datetime,
    ) -> tuple[EvidenceVersion, ...]:
        """Store live evidence. Everything that allows it is checked in the write transaction.

        The caller must still have access, the grant must belong to the workspace
        and not be revoked, and at least one request must have been counted under
        it since ``read_since``. A grant that merely expired during the run still
        covers pages already read. Its retention, not the caller, sets the expiry.
        """

        def authorize(cursor: Any) -> tuple[str, datetime]:
            self._require_access(cursor, access, OWNER_TYPE, INTELLIGENCE_RUN)
            grant = self._load(cursor, access, grant_id)
            cursor.execute(self._sql(
                "SELECT COUNT(*) FROM research_read_usage WHERE grant_id = ? AND reserved_at >= ?"
            ), (grant_id, timestamp(read_since)))
            if grant.revoked_at is not None or cursor.fetchone()[0] == 0:
                raise GrantNotFound("no such grant")
            return grant_id, now + timedelta(days=grant.retention_days)

        return self._record(access.workspace_id, subject, pillars, now, authorize, frozenset({LIVE_MODE}))
