# Stored Market Evidence

`POST /api/consulting-research/report` answers from evidence stored per workspace in PostgreSQL. No HTTP route writes evidence, and the request body never supplies any. Set up identity first: [IDENTITY_DEPLOYMENT.md](IDENTITY_DEPLOYMENT.md). Without it the route returns 503.

## Adding evidence

`import` reads one JSON object with `workspace_id` (it must match `--workspace`), `candidate_id` and at least one of `marketplace_report`, `supplier_report`, `consumer_report`, each with exactly one candidate. Every report states its `evidence_mode`: `manual`, `manual_import`, `sanitized_report` or `derived`. Fixtures are refused, and live evidence can come only from the gated collector.

```sh
python scripts/identity_admin.py migrate --apply
python scripts/market_evidence_admin.py import --workspace ws_... --file evidence.json          # checks only
python scripts/market_evidence_admin.py import --workspace ws_... --file evidence.json --apply
python scripts/market_evidence_admin.py purge-expired --apply                                   # run daily
```

## Behavior

* **Versions:** a changed report adds a version; an identical one adds nothing. Reports written together share a version, and a number is never reused, so gaps are normal. All reports of one import commit together or not at all.
* **Reading:** membership is checked in the same transaction as the evidence. The newest unexpired version of each report wins. Unknown, foreign and ambiguous subjects all return the same 404; send `candidate_id` when two candidates share a query.
* **Age:** evidence older than 180 days is reported as stale, and undated evidence as unknown.
* **Expiry:** an expired version is never served. `purge-expired` deletes it; nothing schedules that command yet.

## Collecting from a provider (blocked today)

`services/market_research/collection.py` runs sources one after another. Before **every** request, retries included, `ResearchGrantStore.reserve` re-reads the grant, runs the canonical `evaluate_read_grant`, and commits the usage row. A source that is refused or fails is reported by name and other sources continue. Pages read before a provider error are kept and marked incomplete; pages read before a revocation are discarded. If the caller loses access or the database goes away, the run ends with that error. A failed run never replaces earlier evidence.

The write checks access, the grant and at least one counted request again, in the same transaction, and the grant's retention sets the expiry. The provider, credential reference and region in the grant request must match the adapter configuration.

Nothing here can reach a provider yet. The application never issues a grant or injects a transport, every shipped credential is `needed`, the credential registry has no eBay provider, and the eBay adapter's own approval gate refuses. Turning a source on needs all of these, each approved separately:

1. a terms and privacy review for that provider, including its storage limit
2. a provider, read-only capability and active credential reference in the registry, with an expiry
3. a grant issued by an internal operator (at most 7 days, retention at most 30 days)
4. a reviewed transport that reads the secret outside this repository
5. a scheduled `purge-expired`
6. a reviewed retry policy, if you want more than the default single attempt (the limit is 3)

## Using the evidence elsewhere

* `services/market_research/opportunity.py` passes stored evidence to `run_discovery`, which owns synthesis, Decimal economics and the TrustOS export. Costs come only from the operator; a missing one stays a named missing input. They are always marked as assumed and never cite stored evidence, whatever labels the request gives them. Malformed `scenario_overrides` are refused with 422. `POST /api/consulting-research/opportunity` serves it with the client-safe projection; `POST /api/consulting-research/proposal-draft` can cite the same review by subject. Both always answer `requires_review` and store nothing. `POST /api/consulting-research/proposals` saves that request for a person's review, and only an approved draft can be exported ([contract](ai/CONSULTING_RESEARCH_SURFACE.md#saved-proposals-review-and-client-export)).
* A subject can only be `ready` when its stored `consumer_report` candidate says `"reachable_buyer": true`. `false` blocks it, and anything else stays the gap `reachable_buyer_evidence_unavailable`. A request can't supply it.
* The collector appends one `research_evidence_collected` event per run, after the database commit, holding versions and hashes but no evidence. A crash between the two loses the event, not the evidence.

## Measuring

`python scripts/benchmarks/benchmark_market_evidence.py` runs the whole path on a throwaway local PostgreSQL with synthetic data.

## Rollback

Take a backup, then run `python scripts/identity_admin.py rollback --apply` twice (without `--apply` it only names the step). This deletes all grants, then all stored evidence. Reverting only the code is safe: the tables are ignored.

## Reuse decision (dlt, OpenLineage)

Reviewed by hand against the pinned dossiers in `docs/ai/source_dossiers/`. No dependency and no source was adopted.

* **dlt** `5a608086b7f7c6735968911138cb449472f7a259` (Apache-2.0): it owns its own pipeline state, retries and destination schema. Those would sit beside the grant check that must run before each request and beside the versioned tables here. Its value is many sources and schema drift; there is one source and a fixed schema. Look again at the third live source.
* **OpenLineage** `e7a768ffef28b2dd011e2376d4c63267316b6584` (Apache-2.0): `backend/observability/lineage_facets.py` already adapts the useful idea. The run ID, version and content hash in the event give the same trace without a second event path.
