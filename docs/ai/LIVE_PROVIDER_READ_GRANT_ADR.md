# ADR: Research Read Grant Contract (Decision Seam Only)

- Status: Accepted 2026-12-27 as a tested decision seam. A grant store now implements the authority; no runtime path issues a grant or calls a provider (see Update).
- Date: 2026-10-14
- Module: `evaluation/companyos/research_read_grant.py`
- Tests: `tests/contracts/test_research_read_grant_contract.py`

## Context

- `evaluation/companyos/approval_ledger.py` is the canonical offline policy and simulation gate. It refuses `approved` through `transition_status` and through serialized input.
- `evaluation/companyos/credential_registry.py` is metadata-only. It holds references, scopes, capabilities, budgets, and health state, never secret values. Every default credential is `needed`.
- No trusted server-side grant store or verified approval identity exists on `main`.
- `backend/governance/approval_policy.py` detects human review by substring match on `decided_by_agent_id`. That is not a verified identity, so this seam does not use it as approval evidence.

## Decision

1. The contract lives in a new module. It imports the canonical policy table, capability records, and credential references. It duplicates none of them and changes neither canonical module.
2. Reads and mutations are split by allowlist. Only `web_data_acquisition` can be a read grant, because the canonical policy allows later approval for it with zero spend and a `human_operator` approver. Every other request type is `request_type_not_grantable`, including `provider_call`, outreach, payment, publish, order, ad launch, CRM, vector indexing, and model spend. Non-read side effects are denied.
3. A grant binds to:
   - the verified workspace (passed by the server, never taken from the request body)
   - the approval request ID
   - the canonical policy ID
   - provider and capability
   - a credential reference that must be `active_reference_only` in the registry
   - exact scope IDs, fields, and regions
   - a purpose code
   - per-run and monthly caps, where canonical zero caps dominate
   - a per-window request cap
   - terms and privacy review references
   - retention of 1 to 30 days
   - a TTL of at most 7 days
   - revocation
   - an approver ID and role
4. Authority is a caller-supplied `GrantAuthority` protocol with `verify` and `usage`. Without one, the status is `not_wired`. An authority that raises produces `blocked`. This repository has no production implementation.
5. Serialized input is data. `read_grant_from_mapping` rejects unknown keys, so `status`, `approved`, `approval_status`, `authority`, and `server_verified` claims cannot enter. A payload cannot approve itself.
6. Reporting is sanitized. Reasons come from a fixed vocabulary (`DECISION_REASONS`). Validation errors never echo input values, and secret-like values are rejected by the registry's own `_secret_like` check.
7. Cost caps and estimates must be finite nonnegative numbers, and counts must be nonnegative integers. Verification must return the boolean `True`. The credential's linked policy must match the grant, and its budget and rate limits also apply. A trusted usage result must include the requested window and the preceding minute and day counts; missing counters block the decision.
8. An active credential reference also needs a timezone-aware ISO-8601 expiry strictly after the evaluation time. Unconfigured, malformed, naive, and expired values block the decision. Registry defaults remain unconfigured.
9. A proposed read must request at least one call. Zero-call requests cannot satisfy a zero rate cap or bypass usage accounting.

## Update 2026-12-27: Grant Store

`services/market_research/read_grants.py` implements `GrantAuthority` on PostgreSQL. It decides nothing itself: every reservation goes through `evaluate_read_grant`. It adds what the Context section lists as missing: grants tied to a verified internal operator, usage counted under a lock shared by all grants of one credential, and revocation read before every request. `authorize_research_read` still passes no authority. Collection stays blocked because no credential is active. See `docs/MARKET_EVIDENCE_STORE.md`. Statements below that say no authority or persistence exists describe `research_read_grant.py` alone.

## Status Vocabulary

- `contract_satisfied`: every binding passed and the authority verified the grant. This is not runtime permission.
- `blocked`: at least one binding or cap failed.
- `not_wired`: every contract check passed but no authority exists. This is the only result a valid grant can produce in this repository.
- `authorize_research_read` is the runtime entry point. It always passes `authority=None`, so it never returns `contract_satisfied`.

## Consequences

- Nothing executes. There are no provider calls, no network access, no secret reads, and no persistence.
- `now` and `verified_workspace_id` are trusted only because the caller supplies them. A future wiring must take both from the server clock and the authenticated request context, never from the request body.
- Activating any read requires separately reviewed work: a trusted grant store, identity-verified human approval, usage counters, revocation propagation, and review of the terms and privacy references.
- A credential moves to `active_reference_only` only through its own reviewed registry path. This seam does not do that.
- `FakeAuthority` exists only inside the test module.

## Open Items

- Decided 2026-12-27 (the owner delegated the choice): purpose codes `market_research` and `evidence_review`, a 7-day TTL ceiling and a 30-day retention ceiling. These are ceilings, not defaults. A grant must use a shorter retention where a provider's terms require one (some allow only 24 hours), and expired evidence is never served, but the command that deletes it must still be scheduled before a real read.
- `backend/governance/approval_policy.py` approver detection uses substring matching on `decided_by_agent_id`. This predates this lane and needs an owner. It is not changed here.
- Rate-window accounting belongs to the authority. The seam only compares the counts it is given.
