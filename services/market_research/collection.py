"""Gated, read-only collection into the workspace evidence store.

Each source runs on its own. A source that is blocked, fails or returns nothing
is reported as such; it never borrows another source's data, never falls back to
a fixture, and leaves earlier evidence in place.

The gate runs before every request, retries included, so a revoked or exhausted
grant stops a run part-way. This module opens no connection of its own: callers
inject a transport, and the application injects none.
"""
from __future__ import annotations

import copy
import dataclasses
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from backend.adapters.research.ebay_browse import (
    EbayBrowseAdapter,
    EbayBrowseConfig,
    EbayBrowseRateLimitError,
    EbayBrowseRequest,
    EbayBrowseResult,
    EbayBrowseTransport,
    brief_query,
)
from backend.contracts.events import Event
from backend.events.repository import EventRepository
from backend.identity.errors import IdentityFoundationError, StorageConflict
from backend.identity.workspaces import WorkspaceAccess
from evaluation.companyos.credential_registry import CredentialReference, ProviderCapability
from evaluation.companyos.research_read_grant import ReadGrantDecision, ReadRequest

from .evidence_store import LIVE_MODE, PILLARS, EvidenceVersion, ResearchSubject, timestamp
from .read_grants import GrantNotFound, ResearchGrantStore
from .snapshot import build_report, check_pillars

MAX_ATTEMPTS = 3
BACKOFF_SECONDS = (0.5, 1.0)
MAX_SOURCES = 6
# The report builder accepts 5,000 nodes per input; a listing row uses about 35.
MAX_EVIDENCE_ROWS = 60
EVENT_TYPE = "research_evidence_collected"
EBAY_PROVIDER_ID = "ebay"


class ReadBlocked(PermissionError):
    def __init__(self, decision: ReadGrantDecision) -> None:
        super().__init__("read_not_granted")
        self.decision = decision


class SourceEnded(Exception):
    """Access or storage was lost during a source. ``__cause__`` is that error."""

    def __init__(self, calls: int) -> None:
        super().__init__("source_ended")
        self.calls = calls


@dataclass(frozen=True)
class Gate:
    """Everything one source needs to ask permission. ``acquire`` counts one request or raises."""

    store: ResearchGrantStore
    access: WorkspaceAccess
    grant_id: str
    request: ReadRequest
    credential: CredentialReference | None
    capability: ProviderCapability | None
    clock: Callable[[], datetime]

    def acquire(self) -> None:
        decision = self.store.reserve(
            self.access, self.grant_id, dataclasses.replace(self.request, requested_calls=1),
            credential=self.credential, capability=self.capability, clock=self.clock,
        )
        if decision.status != "contract_satisfied":
            raise ReadBlocked(decision)


@dataclass
class GatedTransport:
    """Wraps a page transport: permission, then the call, then bounded retries.

    Only timeouts and transport failures are retried. A rate-limit or
    authorization answer ends the run, because repeating it cannot help.

    The adapter turns every exception into an error code, so a refusal is kept in
    ``blocked`` and lost access or storage in ``fatal`` for the source to act on.
    """

    transport: EbayBrowseTransport
    gate: Gate
    sleep: Callable[[float], None] = time.sleep
    attempts: int = 1
    calls: int = 0
    blocked: tuple[str, ...] = ()
    fatal: IdentityFoundationError | None = None

    @property
    def kind(self) -> str:
        return self.transport.kind

    def __call__(self, request: EbayBrowseRequest, *, timeout_s: float) -> Mapping[str, Any]:
        for attempt in range(self.attempts):
            try:
                self.gate.acquire()
            except ReadBlocked as exc:
                self.blocked = exc.decision.reasons
                raise
            except GrantNotFound:
                self.blocked = ("grant_not_available",)
                raise
            except IdentityFoundationError as exc:
                self.fatal = exc
                raise
            self.calls += 1
            try:
                return self.transport(request, timeout_s=timeout_s)
            except (PermissionError, EbayBrowseRateLimitError):
                raise
            except (TimeoutError, ConnectionError, RuntimeError):
                if attempt == self.attempts - 1:
                    raise
                self.sleep(BACKOFF_SECONDS[attempt])
        raise AssertionError("unreachable")


@dataclass(frozen=True)
class SourceReport:
    """What one source produced. ``complete`` is False when pages are missing."""

    report: Mapping[str, Any] | None
    complete: bool
    status: str
    calls: int = 0
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class Source:
    source_id: str
    pillar: str
    grant_id: str
    collect: Callable[[ResearchSubject], SourceReport]


@dataclass(frozen=True)
class SourceOutcome:
    source_id: str
    pillar: str
    status: str  # recorded | unchanged | blocked | failed | empty
    complete: bool = False
    calls: int = 0
    reasons: tuple[str, ...] = ()
    version: int | None = None


@dataclass(frozen=True)
class CollectionResult:
    outcomes: tuple[SourceOutcome, ...]
    versions: tuple[EvidenceVersion, ...] = field(default=())

    @property
    def status(self) -> str:
        stored = [item for item in self.outcomes if item.status in {"recorded", "unchanged"}]
        if not stored:
            return "blocked" if all(item.status == "blocked" for item in self.outcomes) else "failed"
        return "complete" if len(stored) == len(self.outcomes) and all(item.complete for item in stored) else "partial"


def _is_complete(result: EbayBrowseResult) -> bool:
    """The page cap is a deliberate limit, but the result is still not the full listing set."""
    return result.status == "ok" and "pagination_cap_reached" not in result.warnings


def marketplace_evidence(result: EbayBrowseResult) -> dict[str, Any]:
    """Convert an adapter result to the shape the report builder accepts.

    The raw report cannot be used: it carries an ``authorization`` block the
    builder rejects, has no candidate-level ``observed_at`` for the freshness
    check, and three full pages exceed the builder's input bounds. Scores still
    come from every listing; only the stored rows are limited, and the count and
    completeness of the original are kept.
    """
    report = copy.deepcopy(result.marketplace_report())
    report.pop("authorization", None)
    for row in report["candidates"]:
        evidence = row["evidence"]
        row["observed_at"] = min(item["observed_at"] for item in evidence)
        row["evidence_total"] = len(evidence)
        row["evidence"] = evidence[:MAX_EVIDENCE_ROWS]
    report["collection_complete"] = _is_complete(result)
    return report


def ebay_source_report(result: EbayBrowseResult, transport: GatedTransport) -> SourceReport:
    """Keep pages already read when a later page fails; say why the rest is missing."""
    reasons = transport.blocked or ((result.error_code,) if result.error_code else ())
    refused = bool(transport.blocked) or result.error_code in {"approval_denied", "network_gate_required"}
    status = "blocked" if refused else result.status
    complete = _is_complete(result)
    if not result.listings:
        return SourceReport(None, complete, "empty" if result.status == "ok" else status, transport.calls, reasons)
    return SourceReport(marketplace_evidence(result), complete, status, transport.calls, reasons)


def ebay_source(
    source_id: str,
    gate: Gate,
    config: EbayBrowseConfig,
    transport: EbayBrowseTransport,
    *,
    attempts: int = 1,
    sleep: Callable[[float], None] = time.sleep,
) -> Source:
    """Marketplace pillar from the existing eBay Browse adapter, whose own approval gate still applies.

    ``attempts`` stays 1 until the retry policy is reviewed, which the adapter
    lists as a condition for live use. What the gate approves must be what the
    adapter calls: same provider, credential reference and region.
    """
    region = config.marketplace_id.removeprefix("EBAY_")
    if (
        gate.request.provider_id != EBAY_PROVIDER_ID
        or gate.capability is None or gate.capability.provider_id != EBAY_PROVIDER_ID
        or gate.credential is None or gate.credential.provider_id != EBAY_PROVIDER_ID
        or gate.credential.credential_id != config.credential_ref
        or gate.request.region != region
        # The live transport resolves its own reference; it must be the approved one.
        or (transport.kind == "live" and getattr(transport, "credential_ref", None) != config.credential_ref)
    ):
        raise ValueError("the grant request does not match the provider configuration")
    if not 1 <= attempts <= MAX_ATTEMPTS:
        raise ValueError("invalid attempt limit")

    def run(subject: ResearchSubject) -> SourceReport:
        brief = {"candidate_id": subject.candidate_id, "product_query": subject.query}
        if brief_query(brief) != subject.query or len(subject.candidate_id) > 100:
            raise ValueError("subject does not fit the provider query")
        gated = GatedTransport(transport, gate, sleep, attempts)
        adapter = EbayBrowseAdapter(config, transport=gated, clock=lambda: gate.clock().timestamp())
        result = adapter.search_brief(brief)
        if gated.fatal is not None:
            raise SourceEnded(gated.calls) from gated.fatal
        return ebay_source_report(result, gated)

    return Source(source_id, "marketplace_report", gate.grant_id, run)


def collect(
    access: WorkspaceAccess,
    subject: ResearchSubject,
    sources: Sequence[Source],
    store: ResearchGrantStore,
    *,
    clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    events: EventRepository | None = None,
    run_id: str = "",
) -> CollectionResult:
    """Run every source, storing each success on its own.

    Lost access or storage ends the run with that error, after the event has
    recorded what was already stored.
    """
    if not 1 <= len(sources) <= MAX_SOURCES or len({item.pillar for item in sources}) != len(sources):
        raise ValueError("one source per pillar is required")
    if any(item.pillar not in PILLARS for item in sources) or (events is not None and not run_id):
        raise ValueError("invalid collection request")
    outcomes: list[SourceOutcome] = []
    versions: list[EvidenceVersion] = []
    ended: IdentityFoundationError | None = None
    for source in sources:
        started = clock()

        def outcome(status: str, collected: SourceReport | None = None, reasons: tuple[str, ...] = (), version: int | None = None) -> None:
            outcomes.append(SourceOutcome(
                source.source_id, source.pillar, status, bool(collected and collected.complete),
                collected.calls if collected else 0, reasons or (collected.reasons if collected else ()), version,
            ))

        if ended is not None:
            outcome("failed", reasons=("run_ended",))
            continue
        try:
            store.get(access, source.grant_id)
            collected = source.collect(subject)
        except (GrantNotFound, ReadBlocked):
            outcome("blocked", reasons=("grant_not_available",))
            continue
        except (IdentityFoundationError, SourceEnded) as exc:
            ended = exc.__cause__ if isinstance(exc, SourceEnded) else exc
            outcome("failed", SourceReport(None, False, "failed", getattr(exc, "calls", 0)), (str(ended),))
            continue
        except Exception as exc:  # provider text is never kept
            outcome("failed", reasons=(type(exc).__name__,))
            continue
        if collected.report is None:
            outcome(collected.status if collected.status in {"blocked", "empty"} else "failed", collected)
            continue
        pillars = {source.pillar: dict(collected.report)}
        now = clock()
        try:
            check_pillars(subject, pillars, frozenset({LIVE_MODE}))
            build_report(access.workspace_id, subject, pillars, now=now)
        except (ValueError, TypeError, KeyError, ArithmeticError):
            outcome("failed", collected, ("evidence_rejected",))
            continue
        try:
            (version,) = store.record_granted(access, source.grant_id, subject, pillars, read_since=started, now=now)
        except GrantNotFound:
            outcome("blocked", collected, ("grant_not_available",))
            continue
        except (ValueError, StorageConflict):
            outcome("failed", collected, ("evidence_not_stored",))
            continue
        except IdentityFoundationError as exc:
            ended = exc
            outcome("failed", collected, (str(exc),))
            continue
        versions.append(version)
        outcome("recorded" if version.created else "unchanged", collected, version=version.version)
    result = CollectionResult(tuple(outcomes), tuple(versions))
    if events is not None:
        events.append(_event(access, subject, result, run_id, clock()))
    if ended is not None:
        raise ended
    return result


def _event(access: WorkspaceAccess, subject: ResearchSubject, result: CollectionResult, run_id: str, now: datetime) -> Event:
    """Outcome and version references only; evidence stays in the store."""
    return Event(
        event_id=f"{access.workspace_id}:{EVENT_TYPE}:{run_id}",
        workspace_id=access.workspace_id,
        aggregate_type="market_research_subject",
        aggregate_id=subject.subject_id,
        event_type=EVENT_TYPE,
        schema_version=1,
        occurred_at=now.timestamp(),
        correlation_id=run_id,
        source="services.market_research.collection",
        payload={
            "status": result.status,
            "recorded_at": timestamp(now),
            "sources": [dataclasses.asdict(item) for item in result.outcomes],
            "evidence": [{"pillar": item.pillar, "version": item.version, "sha256": item.sha256} for item in result.versions],
        },
    )
