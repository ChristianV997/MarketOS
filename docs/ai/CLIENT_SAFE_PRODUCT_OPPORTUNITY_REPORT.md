# Client-Safe Product Opportunity Report

`services.client_safe_product_opportunity_report` is a route-neutral adapter
for client-facing review of the existing offline discovery path. It does not
rank candidates or calculate economics.

## Callable path

```python
from services.client_safe_product_opportunity_report import (
    build_client_safe_product_opportunity_report,
)

report = build_client_safe_product_opportunity_report(
    "evaluate",
    sanitized_discovery_payload,
    workspace=resolved_server_workspace,
    registry=workspace_registry,
)
json_body = report.to_dict()
markdown_body = report.markdown
```

The `workspace` argument must be an existing `ClientWorkspace` resolved by a
server-side identity/membership boundary, and `registry` must be the existing
`WorkspaceRegistry`. A payload `workspace_id` is checked for consistency but
never selects a workspace.

## Projection contract

The report preserves canonical candidate order and identity, evidence
references grouped as marketplace, supplier, and consumer-attention metadata,
evidence class, freshness as an evidence-age label, blockers, conflicts,
unknowns, assumptions, per-currency boundaries, and the read model's bounded
evidence-coverage metadata. Coverage is passed through an explicit pillar and
field allowlist; its evidence references are capped and never recalculated.
Missing amounts remain
missing; explicit zero values remain explicit values. Currency conversion is
never inferred or performed.

The returned JSON and markdown are copies of one validated snapshot. The export
envelope is produced only by
`evaluation.trustos.client_workspace_isolation.export_client_evidence` and uses
its existing metadata allowlist, so candidate names and categories are not
copied into it. Every client-visible key and value is also checked for another
registered workspace id, secret-shaped text (including AWS access key ids),
absolute filesystem paths, source-code syntax, and the TrustOS export markers
for internal notes, agent instructions and session/cookie assignments; any
match rejects the report. Every field other than candidate id, name and category
also passes the full TrustOS leakage screen. The single generic TrustOS words are
not applied to product text, so names such as "Cookie cutter set" or "Token
holder" pass. A product slug such as `token-holder` stays in the report and is
carried in the envelope as an opaque `candidate_ref`. This is a substring
screen, not proof that text is free of internal content. The projection excludes raw reports,
prompts, formulas, heuristics, source code, raw provider payloads,
credentials, filesystem paths, and cross-workspace data. It is deterministic,
bounded, offline, read-only, and not evidence of supplier verification, legal
clearance, launch readiness, spend approval, publishing, outreach, orders,
payments, or live validation.
