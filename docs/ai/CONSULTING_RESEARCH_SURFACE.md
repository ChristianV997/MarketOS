# Consulting research surface

Canonical feature path: `frontend/src/features/consulting-research-surface/`.

This integration keeps one UI. Draft #314 supplied the state machine (loading, error, empty, blocked, stale, partial) and explicit conflict and missing-evidence rows. Draft #305's parallel `consulting-research-workbench` is not copied, so the two drafts do not both land. Leave #305 and #314 open until a merger closes them. Shell, Sidebar, and unrelated Phase 1 / Approval Ledger lanes stay untouched from this docs path unless a route mount is explicitly owned here.

Every adapted model sets `draft_only: true`, `live_validated: false`, and `launch_authorized: false`. Fixture evidence cannot compose to success.

## Mount

Route (Shell child in `frontend/src/main.tsx` only):

```tsx
{ path: "/operator/consulting-research", element: <ConsultingResearchSurfacePage /> }
```

Import `ConsultingResearchSurfacePage` from `frontend/src/features/consulting-research-surface/index.ts`. Do not edit `Shell.tsx` or `Sidebar.tsx` from this feature.

## Operator journey

1. Open `/operator/consulting-research`. The default mode is the **live authenticated boundary**.
2. Submit candidate/product query, category, geography, language, and buyer context. The client uses `frontend/src/lib/apiBase.ts` and `credentials: "same-origin"`. It does **not** accept a caller-supplied workspace id as authority and does not store bearer tokens.
3. Until a verified session provider and gated report route exist, the live panel stays `auth_required` / `unavailable` (see contract below). Failed live requests **never** silently fall back to fixture JSON.
4. Optionally enable **Demo/fixture — not live evidence** for local development. That path can load a fixture packet or a local JSON file (`market-research-service-v1` / `consulting-research-surface-v1`) in memory only (512 KiB cap). Reset demo returns to the fixture; Reset live clears the live request without entering demo mode.
5. Inspect sections, conflicts, missing fields, blockers, per-source status, and the client-safe export preview. No second scorer or economics authority is introduced in the UI.

## Live contract handoff (proposed)

| Item | Value |
|---|---|
| Endpoint | `POST /api/consulting-research/report` (`LIVE_RESEARCH_REPORT_ENDPOINT`) |
| Request version | `consulting-live-research-request-v1` |
| Response shapes | `market-research-service-v1` or `consulting-research-surface-v1` |
| Auth | Principal-gated; workspace from verified session (`backend/identity/http.py`) |
| Status today | Implemented (`api/routes/consulting_research.py`); answers 503 until sign-in and the evidence store are configured |

Setup: `docs/IDENTITY_DEPLOYMENT.md` and `docs/MARKET_EVIDENCE_STORE.md`.

## Saved proposals, review and client export

Backend implemented; tested with synthetic evidence on SQLite and a local PostgreSQL. No screen uses it yet, and it is not live validated.

Every call needs the operator's bearer token and `X-MarketOS-Workspace: <client workspace>`, which only picks among the operator's own client workspaces. The research is read from the operator's own internal workspace. Query parameters are refused. Responses are `Cache-Control: no-store`.

| Call | Body | Success |
|---|---|---|
| `POST /api/consulting-research/proposals` | exactly the `proposal-draft` body, `consulting-proposal-draft-request-v1` | `consulting-proposal-v1` |
| `GET /api/consulting-research/proposals/{proposal_id}` | none | `consulting-proposal-v1` |
| `POST /api/consulting-research/proposals/{proposal_id}/review` | `{"request_version": "consulting-proposal-review-request-v1", "review_digest": "...", "decision": "approve_for_export"}` or `"reject"`; no other field | `consulting-proposal-v1` |
| `GET /api/consulting-research/proposals/{proposal_id}/export` | none | `consulting-proposal-client-export-v2` |

`consulting-proposal-v1`:

```jsonc
{
  "schema": "consulting-proposal-v1",
  "proposal_id": "consulting-proposal-<24 hex>",  // same request, same ID
  "review_digest": "<sha256>",                    // send back the one the person read
  "draft": { },                                   // as in the proposal-draft response; its authority flags stay false
  "research": { },                                // as in the proposal-draft response, or null
  "client_document": { },                         // exactly what export would return; null while it can't be exported
  "review": { "status": "requires_review | approved_for_export | rejected | outdated", "human_approved": false,
              "reviewed_at": "...", "reviewed_by_submitter": true },  // last two only when approved or rejected
  "delivery": { "authority": "evaluation.companyos.approval_ledger", "request_type": "customer_message",
                "status": "blocked_by_policy", "external_action_performed": false }
}
```

`consulting-proposal-client-export-v2` is the only one of these that may go to a client. A screen must show `client_document` to the reviewer before asking for approval.

| Field | Source |
|---|---|
| `schema`, `notice` | fixed text |
| `workspace_id` | the verified client workspace |
| `proposal_id` | the saved request |
| `scope`, `inclusions`, `exclusions`, `assumptions` | the draft: the operator's scope and the offer catalog |
| `price` | `economics.package_price` (or `service_fee`) of the saved request, with its own currency or `pricing_currency`: `{"status": "stated", "amount", "currency", "basis"}`. Otherwise `{"status": "unknown"}`. A catalog planning band is never shown |
| `research_evidence_modes` | stored modes, for example `["manual"]`; show it, because manual evidence is not live proof |
| `research` | `null` without a research subject, else the fields below |
| `client_export` | the draft's TrustOS envelope |
| `document_sha256` | hash of the other fields |

| `research` field | Source |
|---|---|
| `basis` | fixed text |
| `evidence[]`: `area`, `evidence_label` (`manual`, `fixture`, `live`, `derived`, `unknown`), `status`, `observed_on` | the market research report over the stored evidence |
| `assessment`: `marketplace_opportunity`, `supplier_feasibility`, `consumer_attention`, `market_saturation` | the stored scores, `"unknown"` when the evidence carries none |
| `assessment`: `recommendation`, `combined_score`, `evidence_grade` | canonical opportunity synthesis; all `"unknown"` unless all three scores are stored |
| `risks`, `conflicting_fields` | the report's codes |
| `customer_pain_points`, `customer_objections` | stored consumer wording, unchanged, at most 10 each; entries over 240 characters are left out |
| `marketplace_price_range` | lowest and highest stored listing price, `"unknown"` unless those listings name one currency |
| `unit_economics`: `status`, `basis`, `currency`, `unit_price`, `unknown_costs`, `scenarios.{downside,base,upside}` with `net_sales_per_unit`, `contribution_before_acquisition`, `contribution_after_acquisition`, `break_even_roas` | the operator's stated costs through the Decimal economics kernel. If any cost is unknown, `status` is `incomplete` and every result is `"unknown"` |

Numbers are decimal strings. The document leaves out IDs, digests, source references, supplier and seller names, operator summaries and notes, the product query, single product cost amounts and the consultant's delivery costs.

An unstated `tax_rate` (for a price that does not include tax) or `duty_rate` is listed in `unknown_costs`. The operator-only review from `/opportunity` still counts them as zero when the subject has a geography; send `"0"` when the rate really is zero.

| Status | `detail` | Meaning |
|---|---|---|
| 401, 403 | `{"code"}` | not signed in, or not an operator of that client workspace |
| 404 | `"proposal_not_found"` | unknown ID, or not this operator's |
| 404 | `"review_unavailable"` | the evidence behind it is gone, expired or matches more than one subject |
| 409 | `{"code": "proposal_not_ready", "blockers"}` | approving a draft that is not `draft_ready` |
| 409 | `{"code": "proposal_not_client_safe", "blockers"}` | the export boundary refuses the wording; `research_findings_not_client_safe` points at the stored evidence |
| 409 | `{"code": "proposal_changed", "blockers"}` | the draft is not the one reviewed; read it again and review it again |
| 409 | `{"code": "proposal_not_reviewed" or "proposal_review_rejected", "blockers"}` | export without a current approval |
| 409 | `{"code": "proposal_already_rejected", "blockers"}` | a rejected draft needs a change before it can be approved |
| 422 | `"invalid_research_request"` or `{"code", "reason"}` | malformed request |
| 503 | `"proposal_unavailable"`, `"review_unavailable"` or `{"code"}` | storage or sign-in unavailable |

* A draft and its client document are rebuilt from current evidence on every call. New evidence, evidence that turned stale, a changed linked report or any change to the document's content makes an approval `outdated`.
* An approval can be withdrawn with `reject`. The submitter may approve their own proposal; `reviewed_by_submitter` says so.
* Approval covers the document's content only. It is not a quote, contract, invoice or authority to work, and nothing is sent.
* Requests and reviews are files in the client workspace's artifact folder under `MARKETOS_STATE_DIR`, with the reviewer's identity. That directory must survive restarts and be shared by all API processes.

## Evidence

Classes are `observed`, `manual`, `fixture`, `derived`, `assumed`, and `unavailable`. `live` and `live_validated` become `unavailable`. Fixture packets compose to `blocked`, `stale`, `partial`, `empty`, or `unavailable`, never `success`. `launchAuthorized` is always false. Missing fields and conflict notes are listed from the packet. Export omits prompts, formulas, source code, credentials, raw payloads, hidden heuristics, and cross-client data.

## Safety boundaries

- No upload endpoint, localStorage/sessionStorage persistence of reports or tokens, or provider credentials in the browser.
- No approve / spend / publish / launch controls.
- Demo/fixture is explicit opt-in only and never substitutes for a failed live request.
- Canonical offline producer remains `services.market_research` / `scripts/market_research_report.py` until the live route exists.
