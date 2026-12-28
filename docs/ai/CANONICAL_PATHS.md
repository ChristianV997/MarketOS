# Canonical Paths

Updated: 2026-12-26

| Concern | Inspect first |
|---|---|
| Financial calculations and money | `backend/economics/kernel.py` |
| Event spine & envelope | `backend/contracts/events.py` |
| Replay certification & identity | `backend/events/replay_certification.py` |
| Operator identity & route authorization | `backend/identity/http.py` (`require_workspace_permission`), `backend/identity/operator_gates.py` (runtime-control, commerce-execution and intelligence gates), `docs/IDENTITY_WORKSPACE_FOUNDATION.md` |
| Identity deployment wiring & migrations | `backend/deployment/identity_wiring.py`, `backend/deployment/migrations.py`, `scripts/identity_admin.py`, `docs/IDENTITY_DEPLOYMENT.md` |
| Stored market evidence, read grants & gated collection | `services/market_research/evidence_store.py`, `read_grants.py`, `collection.py`, `opportunity.py`, `scripts/market_evidence_admin.py`, `docs/MARKET_EVIDENCE_STORE.md` |
| Saved proposals, human review & client export | `services/consulting_proposal_draft/review.py`, `api/routes/consulting_research.py`, `docs/ai/CONSULTING_RESEARCH_SURFACE.md` |
| Event read/write gates, read rate limit, event-file size bound | `api/routes/event_access.py` |
| Binding intelligence requests to the verified workspace | `api/routes/_workspace_binding.py` |
| Live commerce dispatch decision (API routes only) | `backend/commerce/live_authority.py` |
| Kill switch and spend caps | `core/risk/global_risk_engine.py`, `backend/risk/gate.py` |
| Secret-shaped text detection | `evaluation/secret_markers.py` |
| Offline reconciliation of merchant/event evidence (no runtime caller) | `services/ecommerce_operator/reviewed_events.py`, `backend/ecommerce/merchant_readonly.py` |
| Live `/ws` event stream gate | `api/ws.py` (`event_stream`, operator permission `event_stream:read`) |
| Private managed review receipts (local advisory, no runtime caller) | `backend/execution_cockpit/review_intake.py`, `docs/PRIVATE_MANAGED_REVIEW_INTAKE.md` |
| Client export & isolation boundary | `evaluation/trustos/client_workspace_isolation.py` |
| Resource execution governance | `evaluation/companyos/resource_execution_governor.py` |
| Pre-integration policy gate & approval | `evaluation/companyos/approval_ledger.py` |
| Research read grant decision seam (not wired; grants no runtime permission) | `evaluation/companyos/research_read_grant.py`, `docs/ai/LIVE_PROVIDER_READ_GRANT_ADR.md` |
| Opportunity synthesis (3 pillars) | `evaluation/commerce/opportunity_synthesis.py` |
| Service projection contracts | `evaluation/companyos/service_delivery_artifact.py`, `evaluation/companyos/service_engagement.py` |
| Frontend API client & base URL | `frontend/src/lib/apiBase.ts` |
| API and readiness | `backend/api.py`, `api/` |
| Main execution | `orchestrator/`, `backend/execution/` |
| Signals and ingestion | `signals/`, `backend/signals/`, `backend/adapters/` |
| Product ranking/economics | `evaluation/`, `backend/validation/`, `backend/decision/` |
| Ads and publishing | `backend/integrations/`, `backend/launch/`, `backend/organic/` |
| Commerce state | `backend/commerce/`, `connectors/` |
| Metrics/alerts | `backend/observability/`, `backend/metrics/`, `monitoring/` |
| Tests | `tests/` |
| Deployment | `.github/`, `docker-compose*.yml`, `Dockerfile*` |
| AI workflow memory | `docs/ai/` |

Do not infer ownership from filenames alone; verify imports and runtime callers.
