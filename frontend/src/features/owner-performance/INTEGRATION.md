# Owner performance dashboard (frontend slice)

Status: implemented, contract-tested, adapter-tested, unavailable until the operator asks for it. The backend serves the report from `api/routes/owner_reports.py`; canonical events are not requested in the owner view.

Pinned contract: PR #368 `owner-performance-report-v1` at `339f58e95f94b1f64d4afa7a978592196a221592`.
Canonical endpoint: `GET /api/owner/performance` (consumed through `fetchOwnerPerformanceReport` and `useOwnerPerformance` without workspace selector).

## What the UI shows
- **Period, currency, evidence classes, confidence**: displayed strictly as reported by the canonical contract.
- **Amounts strictly from server**: Revenue, refunds, product cost, shipping, fees, ad spend, contribution, realized profit are shown only when provided by the contract. The frontend never calculates competing scores or recomputes profit.
- **Missing amounts vs. explicit zero**:
  - Unavailable amounts stay `"Unavailable"` with missing reasons and explicitly declare `"Not zero"`.
  - Explicit zeros come strictly from `report.explicit_zeros` where amount is `"0"`.
- **Campaign table & attribution safety**:
  - Campaign rows preserve incoming server order without client sorting or re-ranking.
  - Lift text is strictly `"Not claimed. Causal lift is unsupported."`.
  - Causal attribution is strictly `"not claimed"`.
  - No platform connection or ad spend authority is claimed.
- **Fixture evidence**:
  - If `evidence_classes` or any metric includes `"fixture"`, a prominent banner warns: `"Fixture evidence is present. Do not treat these amounts as live results."`.
- **States covered**:
  - `loading`: accessible loading status note.
  - `auth`: `role="alert"` notification when HTTP 401/403 is received, stating authentication is required.
  - `unavailable`: fail-closed message stating `"The server has no owner performance report to show. It needs operator sign-in and a configured event source."`.
  - `empty`: accessible note `"No in-period lines. Empty is not zero revenue."`.
  - `stale`: cached report timestamp banner with note that data may be stale.
  - `error`: `role="alert"` for unrecoverable errors or contract rejection.
- **Charts and mobile accessibility**:
  - Recharts bar chart includes SVG pattern fills (`spend-stripes` and `revenue-dots`) with contrasting borders, ensuring metrics are distinguishable without color alone.
  - Full accessible table alternative is rendered with `<caption>`, `<th scope="col">`, `<th scope="row">`, and keyboard navigation (`ArrowDown`, `ArrowUp`, `Home`, `End`).
  - Mobile responsive down to 375px with single-column metric card grid and horizontal scroll container for table.

## Canonical event activity
The dashboard now contains an activity/freshness panel and a pure adapter for the existing `GET /api/events` response. The adapter uses a bounded first page (`limit=10`, `offset=0`), preserves each `event_id`, server response order, event `source`, read-only/advisory/dry-run qualifiers, and `authority_flags`, and labels freshness as applying only to that returned page. The current query service defaults to ascending event order, so offset 0 is the oldest page, not the newest activity. It adds no route, store, cursor, sorting, or financial calculation.

The route is bound to the signed-in operator's workspace. The owner dashboard does not yet call `fetchEvents`/`useEventRecords` so its panel remains `unavailable`. The adapter distinguishes an empty configured page from source warnings/unavailability; source labels are never promoted to live validation, and fixture/manual labels remain explicit.

## Backend dependency
`GET /api/owner/performance` builds the report from the signed-in operator's canonical events (last 30 days, USD, unless `period_start`, `period_end` or `currency` say otherwise). It needs `MARKETOS_EVENT_READ_JSONL_PATH`; without a readable source it answers 503, never an empty report. `event_coverage` lists what was left out. The page still asks only when the operator clicks, and fails closed on 401/403, 404/503 and contract violations.

## Integration boundaries
Do not edit `frontend/src/main.tsx`, `frontend/src/components/layout/Shell.tsx`, or `Sidebar` in this lane (owned by PR #370 / shell lanes). The dashboard exports `<OwnerPerformanceDashboard />` ready for mounting inside any view.
