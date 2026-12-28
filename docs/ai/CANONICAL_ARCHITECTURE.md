# Canonical Architecture

Updated: 2026-12-26
Scope: MarketOS agent-assisted development context.

Source of truth: executable code, tests, and current deployment configuration. This file is a compact index, not a second architecture document.

Inspect first: `orchestrator/`, `backend/`, `core/`, `signals/`, `evaluation/`, and `tests/`.

Current shape: signals and research feed normalized commerce/evaluation contracts; decision and validation logic applies economics and safety gates; commerce and launch adapters perform external actions (see the mutation gates below for which paths check approval); metrics and signal-cache telemetry feed feedback and learning.

Avoid duplicating orchestration, provider clients, risk gates, commerce contracts, or telemetry. Search callers before adding a subsystem.

Financial contract: `backend.economics.kernel` is the sole authority for
money arithmetic, Decimal `Money`, `EvidenceRef`, `MarketLane`, unit economics,
scenarios, and service economics. Re-implementing formulas or adding a second
calculator is strictly prohibited. Existing float-shaped evaluation and service
reports are compatibility adapters. FX conversion requires explicit rate
provenance; unknown/fixture evidence demotes to assumed and never upgrades to
live without verified proof.

Event spine & replay identity: `backend/contracts/events.py` defines the canonical
`Event` envelope with deterministic `replay_hash()`. Replay sequence validation,
hash verification, and live-authority exclusion are owned by
`backend/events/replay_certification.py`. Replay stores and journals are
temporary adapters pending `EventRepository`. The live `/ws` stream is
operator-gated in `api/ws.py` before `accept()`: identity comes only from the
`bearer.` subprotocol, never from a query string or `Authorization` header.

Route authorization: operator, event, intelligence and commerce-execution gates
come from `backend.identity.http.require_workspace_permission`. The verifier,
workspace repository and evidence store are installed by `backend/deployment/identity_wiring.py`; until that is
configured (`docs/IDENTITY_DEPLOYMENT.md`) every gated route answers 503. The only ungated routes are the `PUBLIC`
list in `tests/identity/test_route_sign_in.py`. PostgreSQL membership is the workspace authority; the JSON
`WorkspaceRegistry` holds only service settings and is keyed by the verified workspace id.

Research to proposal: `api/routes/consulting_research.py` serves the report, the opportunity review and the
proposal draft from the workspace's evidence store (`docs/MARKET_EVIDENCE_STORE.md`). A review always needs a
person; a draft binds to the operator's own client workspace and copies in only the research's open items. `/proposals` saves the request, not the draft: every read rebuilds it,
and a person's review (`services/consulting_proposal_draft/review.py`) opens the client-safe export only while the
rebuilt draft is the one reviewed. Sending it stays blocked by the Approval Ledger. Owner
performance and the research portfolio are in `api/routes/owner_reports.py`.

Export & isolation contract: `evaluation.trustos.client_workspace_isolation` is
the canonical export boundary for client-facing artifacts (`check_workspace_leakage`).
Internal prompts, scoring formulas, raw heuristics, source code, and cross-client data
must never cross into client workspace projections or exports (enforced fail-closed).

Resource execution governance: `evaluation.companyos.resource_execution_governor`
is the canonical offline authority for deterministic budget, quota, portfolio,
model spend, runaway guard, and cross-department decisions.

Validation sprint planning: `backend.discovery.validation_sprint_runner.plan_validation_sprint`
produces a deterministic, side-effect-free, advisory preflight that consults that governor and the
fixture-backed learning ledger; `run_validation_sprint` does not read it, and it grants no execution or approval
(see `docs/VALIDATION_SPRINT_PLAN.md`).

Pre-integration & mutation gates: `evaluation.companyos.approval_ledger` governs
simulation and fail-closed approval policy for external mutations
(`LIVE_ACTION_TYPES`). The ledger is offline and cannot grant live approval, so
`backend/commerce/live_authority.py` refuses every non-dry-run request to
`/commerce/cycle`, `/commerce/provider-cycle` and `/commerce/publish`, and the
TikTok routes refuse when `TIKTOK_DRY_RUN` is off.

Below the routes, `backend.risk.gate.live_action_approved()` returns `False`
because no approval step exists. The spend gate and the TikTok, Meta and Adobe
clients therefore refuse to create ads or raise a budget on a live account,
including from the orchestrator worker and `backend.launch.orchestrator`. Pausing
and budget cuts stay open (`docs/LIVE_MODE_SAFETY.md`). Other live writes, such as
publishing, are not covered by this check.

Kill switch: `core/risk/global_risk_engine.py`. The operator-gated
`/risk/killswitch/activate` and `/deactivate` routes set and clear a process-local
flag. `MARKETOS_KILL_SWITCH`, or the file `state/KILL_SWITCH`
(`MARKETOS_KILL_SWITCH_FILE` overrides the path), is a second, halt-only switch: it
needs no API or identity provider, it can only stop spend, and no API call clears
it. Both act only where a caller asks `backend.risk.gate.check_spend` or
`check_caps` (the launch
paths, including the commerce cycle's launcher) or reads the switch (Adobe AJO
scale-ups). Live TikTok launches are refused on every path until uploaded video
ids can be supplied.

JSON state files: `backend/core/persistence.py`. A store that keeps its state in memory
saves with `save_snapshot`, which orders saves within one process only: such a store
must have one writing process. A file that several processes change uses `update_json`,
which locks it across processes; `state/workspaces.json` does. The lock is `filelock`
4.x (MIT, no dependencies, POSIX and Windows; reviewed at 4.7.0, sdist sha256
`e8bd243a446fc6d5b72beaf66ea9c8fe861b9c9282cd22866c41e9899182c076`). To remove it,
replace the one `with` in `update_json`; no file format depends on it.

Research-to-decision & service projections:
`evaluation.commerce.opportunity_synthesis` is the canonical three-pillar fusion
layer. Service projections in `evaluation.companyos.service_engagement` and
`evaluation.companyos.service_delivery_artifact` are pure read-only projections.
Duplicate projection packets for an existing domain are strictly rejected.

Frontend boundary: `frontend/src/lib/apiBase.ts` (`resolveApiBaseUrl`) is the
sole API base resolution authority. Frontend code must never compute backend
economics or margin formulas (`price - cost`, `break_even_roas`, `break_even_cac`,
`contribution_before_cac`, `contribution_after_cac`, `refund_lag_exposure`).

Benchmark isolation: benchmarks (`scripts.*`, `evaluation.perf.*`) must never
be imported by `PRODUCTION_ROOTS` or create alternative production execution paths.

Readiness contract: readiness gates compose without competing authorities:
`evaluation/commerce/readiness.py` governs Phase 1 commercial viability;
`backend/deployment/readiness.py` governs infrastructure and environment deployment;
`evaluation/trustos/public_launch_readiness.py` governs pre-launch governance and compliance.

## Runtime ownership of the cycle

With `ORCHESTRATOR_HANDLES_CYCLES=true` the orchestrator is the only writer of the
state file and the only runner of sleep consolidation (every phase). The API reloads
its checkpoint read-only and never saves over it. Without the flag the API does both.
