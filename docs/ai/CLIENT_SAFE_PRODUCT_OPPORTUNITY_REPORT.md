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

The returned JSON and markdown are the complete client-safe projection. The
TrustOS envelope carries only bounded evidence metadata under
`client_export.payload.evidence_required`; free-form display text such as a
candidate name is intentionally kept out of that envelope because the
canonical boundary rejects security words even when they are ordinary product
language. The complete projection is still checked locally for secret-shaped,
path-shaped, internal-field, and cross-workspace values before export.
The offline safety assertion `credentials_present: false` is projected as
`access_material_present: false` to avoid a forbidden TrustOS key. TrustOS
free-text rules are deliberately fail-closed for the metadata envelope;
ordinary display names containing words such as “cookie” or “token” remain
valid in the returned report but are not copied into that envelope. Candidate
IDs that collide with the canonical word-level filter remain unchanged in the
report and use a deterministic opaque `candidate_ref` in the envelope instead
of being rejected solely for that collision. Slash-
separated labels and SK-prefixed names can still be blocked by the local
path/key rules. An additional narrow check rejects underscore-form
provider keys. The projection excludes raw reports,
prompts, formulas, heuristics, source code, raw provider payloads,
credentials, filesystem paths, and cross-workspace data. It is deterministic,
bounded, offline, read-only, and not evidence of supplier verification, legal
clearance, launch readiness, spend approval, publishing, outreach, orders,
payments, or live validation.
