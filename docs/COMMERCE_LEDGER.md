# Commerce ledger

An event-sourced record of real commerce facts (orders, payments, refunds,
supplier costs, ad spend, attribution claims), and the derived numbers
(CAC, contribution profit, cash conversion cycle, profit-per-{order,
product, channel}) computed from replaying them. Defined in
`backend/ledger/`.

## Why it exists

Before this module, every profit/CAC calculation in MarketOS
(`backend.validation.margin_calculator.calculate_margin`,
`backend.metrics.attribution.reconcile_revenue`, and the `services.*`
wrappers around them) took **ad-hoc scalar inputs** — a revenue number, a
spend number — supplied by the caller. That's correct and sufficient when
you already have the numbers in hand (a one-off unit-economics check), but
there was no durable, replayable record of the underlying events those
numbers should come from. `backend/ledger/` is that record.

## Events, not a new log

`backend.ledger.events` defines nine event types — `OrderCreated`,
`PaymentCaptured`, `OrderCanceled`, `RefundIssued`, `ChargebackOpened`,
`SupplierCostObserved`, `FulfillmentCompleted`, `AdSpendObserved`,
`AttributionClaimObserved` — each a thin, never-raising wrapper around
`backend.orchestration.event_store.event_store.append()`, the same
durable JSONL log every dry-run/shadow gate in this repo already writes
to. There is no second event-store file: querying is done via
`event_store.events_of_type(event_type)`, filtered by each event's
`workspace_id`.

```python
from backend.ledger.events import record_order_created, record_payment_captured

record_order_created(ws.workspace_id, "order-123", product_name="Widget",
                      channel="meta", revenue=40.0)
record_payment_captured(ws.workspace_id, "order-123", amount=40.0)
```

## Projections: replay, don't duplicate

`backend.ledger.projections.compute_projection(workspace_id) ->
LedgerSnapshot` replays every event for that workspace into:

- `recognized_revenue`, `cash_collected`, `gross_profit`, `contribution_profit`, `contribution_margin`
- `cac_blended`, `cac_by_channel`
- `profit_per_order`, `profit_per_product`, `profit_per_channel`, `revenue_by_channel`
- `cash_conversion_cycle_days` — a **deliberately simplified proxy**
  (average days between order creation and payment capture), not the
  full DIO+DSO-DPO formula, since this ledger doesn't track
  inventory-holding or accounts-payable events. Documented here, not
  silently overstated.

Never raises: an empty or missing event history for a workspace simply
yields an all-zero `LedgerSnapshot`.

## Composition with existing calculators — additive, not a rewrite

`backend/ledger/` does not reimplement margin or attribution math.
Instead, `services.unit_economics.analyzer.from_ledger()` and
`services.ecommerce_operator.contribution_profit.from_ledger()` are new,
additive entry points alongside each module's existing direct-input
function:

```python
from services.unit_economics.analyzer import from_ledger

result, envelope = from_ledger(
    "Widget", workspace=ws, supplier_cost=10.0, retail_price=40.0,
)
```

`from_ledger` derives `monthly_ad_spend`/`expected_monthly_revenue` from
`compute_projection(workspace.workspace_id)` and passes them into the
same `backend.validation.margin_calculator.calculate_margin` every other
call path already uses — falling back to `calculate_margin`'s own
defaults (`monthly_ad_spend=500.0`, `expected_monthly_revenue=5000.0`)
when the ledger has no recorded events yet, so an empty ledger degrades
gracefully instead of producing a zero-CAC/zero-revenue nonsense result.

### Product-period contribution: require reviewed source evidence

The existing `ecommerce-operator` CLI/API reads the legacy workspace-wide
ledger through `from_ledger(envelope)`. It now reports raw all-time workspace
observations (including known ad spend), **not** verified product contribution
or a scale recommendation. Legacy rows lack complete scope, currency, source
transaction IDs and payment-fee evidence. Two identical refunds might be
retries or distinct partial refunds; a sum of legacy rows cannot decide which.
`cash_collected` already subtracts refunds and chargebacks and must never be
reused as gross receipts to subtract them again.

For an internally reviewed statement, call the existing Python service
`reconcile_contribution_profit` with an explicit `ContributionScope`
(workspace, product, currency, timezone and ISO inclusive start/exclusive end
dates, tax-exclusive basis). Every numeric input, including explicit zero,
requires a same-scope `ScopedContributionEvidence` with a reviewed
`EvidenceRef` and a traceable document reference. Fields are
`campaign_revenue`, `ground_truth_revenue` (gross captured payments before
refunds), `actual_spend`, `actual_orders` (retained paid orders), `refunds`,
`chargebacks`, `supplier_costs`, `payment_fees`, and
`other_variable_costs`. Use `reconcile_reviewed_statement(envelope, statement)`
for the equivalent structured mapping; each evidence entry contains
`scope` and an `EvidenceRef.to_dict()` value as `reference`.

These references are **operator attestations**, not automatic verification of
source files. The operator must independently reconcile complete source
transactions, resolve duplicated IDs and ensure refund/chargeback categories
are disjoint. Evidence for payment receipts must be independent of platform
claims. Known raw figures remain observations; incomplete evidence yields
null dependent metrics and a blocked decision, never simulated zero profit.

The canonical economics kernel computes net receipts (gross captures less
refunds and chargebacks) and net contribution (net receipts less all direct
variable costs and ad spend). Margin uses net receipts; zero denominators are
unknown. Platform claims are capped to gross captures and any difference is
unattributed gross revenue. This is **not** causal ad attribution. The scale
decision uses the scoped aggregate capped gross ROAS plus net contribution,
never caller-reported ROAS (the CLI `--roas` flag and API `roas` parameter are
optional, ignored, and reported in `warnings` when supplied). A positive scale proposal is incremental spend and must fit the remaining
experiment budget; reaching a configured test-spend threshold blocks further
scale even at high ROAS. Invalid thresholds or risk-gate responses block.
Non-USD proposed scale amounts require a reviewed FX step before the existing
USD risk gate. All decisions remain advisory;
there is no live write or new source-ingestion authority.

## What this deliberately does not do

- No new persistence primitive: projections use
  `backend.core.persistence.state_path()`/`save_json_atomic()` for any
  cached snapshot, the same idiom `PatternStore`/`CalibrationStore`/
  `WorkspaceRegistry` already use — no separate database.
- No canonical bounded-context restructuring — this ledger lives under
  `backend/ledger/`, not a new `commerce/` or `orders/` top-level package;
  see `docs/MARKETOS_MODULAR_ARCHITECTURE.md`'s directory map.
- No real payment/order integration wiring yet — nothing in
  `backend/integrations/*` calls `backend.ledger.events` automatically.
  Recording real webhook-sourced events (Shopify order/payment webhooks,
  TikTok/Meta spend ingestion) into this ledger is future, explicitly
  scoped work, not part of this phase.
- No changes to the two-audit-logs-on-purpose fork
  (`backend/events/log.py` vs `backend/orchestration/event_store.py`) —
  still out of scope, per `docs/COMMERCIAL_RUN_ENVELOPE.md`.

### Reviewed canonical event reconciliation (offline)

Use `services.ecommerce_operator.reviewed_events.reconcile_reviewed_events`
with an existing `CommercialRunEnvelope`, `ContributionScope`, canonical
`Event` rows, and separate `ReviewedEventSource` receipts per role. This is
an additive read-only adapter into the reviewed statement service, not an
event store or payment connector. To preview without writing the experiment
artifact, use `build_reviewed_event_statement(scope, events, source_reviews)`.

Mandatory roles: payments, refunds, chargebacks, payment_fees,
supplier_costs, other_variable_costs, spend and claims. Every role requires
a source-document `EvidenceRef`, an independent human-reviewed control
`EvidenceRef`, an expected unique row count, expected tax-exclusive
`Money` total in the exact scope currency, and the sorted tuple of
`(event.event_id, event.replay_hash())` values. Zero-row sources require
explicit reviewed count and amount of zero. Bind the independent review's
`snapshot_hash` with `source_review_hash(role, review)`; review date must
not predate the end of the scoped period. Source and review documents
must be independently traceable; the hash binds the supplied records, not
the truth of the external source document. A reviewer must independently
resolve source completeness and ensure refunds and settled chargebacks
are disjoint. Neither manual import alone nor fixture/simulated events
can self-certify reviewed coverage.

Canonical monetary row payloads contain `product_name`, `amount`,
`currency`, `tax_basis` and row `evidence_ref` for the same source
document. Merchant captures, refunds, settled chargebacks, and fee events
carry provider, merchant account reference, order ID, transaction ID,
and succeeded status; fees and reversals carry the linked capture
transaction ID. Cost rows require order ID and cost ID with explicit
coverage per captured order, including zero if reviewed. Ad-spend and
platform claim rows require platform, ad-account reference, campaign ID,
and distinct spend/claim IDs. Claims also carry an explicit merchant
order ID. Identical event retries deduplicate; conflicting row identities,
duplicate source transactions, foreign scope, orphan capture links,
unsettled payments, and missing fee/cost coverage block profit. Captures
for the same namespaced business order from different provider/account
identities also block reviewed contribution: two processor-local transaction
IDs may mirror one economic payment. Select and independently reconcile one
primary source before measurement; a real multi-processor split tender
requires a future explicit proof contract. Distinct independently reviewed
captures from one processor/account continue to count one retained order. The
retained-paid-order count is unique captured order IDs with positive
net cash after joined reversals; it does not assert fully paid invoices,
fulfillment or future refund immunity.

Platform claims are first capped independently per linked gross captured
order, then passed to the existing aggregate attribution helper. Raw
claims before and after the per-order cap remain labeled in reconciliation
diagnostics; a second, unrelated order cannot conceal overclaiming on
the first. Claims from more than one campaign on the same order are
reported as ambiguous—not independent campaign paid receipts, incremental
lift, or causal attribution. Optional reviewed `LeadQualified` facts
with a lead and conversation identifier can join an explicit payment
conversation correlation prior to capture; the system counts only
unambiguous reviewed links, never infers leads from PII, messages or a
booking. A missing lead source yields unknown linked-lead count, not
zero. A separate pure campaign-scoped preview requires an explicit
`campaign_key=(platform, ad_account_ref, campaign_id)` on every review
and independently reviewed row, including merchant and costs. Product
evidence alone cannot clear a campaign preview. All outputs are advisory,
and no production authority is conferred.

### Mature retained-payment cohort (separate from historical period flow)

The legacy reviewed manifests remain valid for historical, period-only
measurement. Their hashes are unchanged, and a reviewed period contribution
is not a claim that later refunds or costs are zero. Positive product scale
advice now requires an explicit reviewed cohort cutoff and an operator-set
integer `minimum_cohort_maturation_days` (1–365) in the existing kill
criteria. Historical-only profit can still be displayed and examined; it
cannot clear positive scale. All advice remains non-executing.

For post-period review, set `ReviewedEventSource.cohort_cutoff_at` to the
**same timezone-aware, exclusive instant** after the original local
period close on all five order-linked roles: refunds, chargebacks,
payment_fees, supplier_costs, other_variable_costs. The independently
reviewed source control must cover all linked facts through that cutoff,
including an explicitly reviewed zero count/amount for an empty source.
Every exact manifest hash includes the declared cutoff. The source
observation's `EvidenceRef.captured_at` must be at or after cutoff and the
separate control review's observation time at or after the source
observation. A cutoff or control review later than the current time is
refused, and scale advice re-checks the cutoff against the decision time.
The public adapters (`reconcile_contribution_profit`,
`reconcile_reviewed_statement`) accept no maturity or aggregation input;
only the reviewed-event path derives it from rows.
Source and review references explicitly labeled as
fixture/demo/simulated/assumed/modeled cannot become observed/verified
merely by setting a flag. These controls are externally reviewed
attestations, not automatic authentication of the underlying exports.

Capture, spend, platform-claim and lead rows stay in the original
end-exclusive accounting interval. Linked refunds, settled chargebacks,
payment fees and order-cost rows may occur after period close, strictly
before cutoff; post-period captures, orphan or foreign capture links,
partial/mismatched cutoff coverage and cutoff-boundary rows fail closed.
The separate observation/review timestamps are not transaction occurrence
times. The reducer never shifts the capture or spend period to match a
later export, and does not infer later refunds/costs as zero from an old
period-only export.

`reviewed_capture_cohort_through_cutoff` contribution totals (including
retained positive-net paid receipt-linked orders) represent the original
capture cohort net of reviewed linked debits up to the stated cutoff.
The nested `historical_period_flow` diagnostic preserves original
scoped-period totals and retained orders at close using the same
validated rows: it is not a complete business-wide accounting ledger.
Ordinary period-only reviews are labeled
`reviewed_historical_period_flow` with null cutoff and false cutoff
coverage. The pure statement preview includes a cutoff marker on mature
cohorts so generic historical statement consumers cannot relabel them.
An independent campaign reviewer must additionally enforce its own
maturation, freshness, campaign coverage, budget and approval policies.
No cutoff promises that future refunds will not arrive, confirms
incremental ad lift, or authorizes provider actions.

The reviewed-event reducer offers an explicit private in-process
`include_order_lineage=True` projection for authorized internal outcome
composition. It reuses the same fully validated capture/reversal reducer and
positive-net-capture status, includes the reviewed cohort cutoff and exact
canonical capture/reversal evidence references, and only binds a lead when
every capture explicitly has the same conversation and an independently
reviewed matching lead predates capture. Ambiguous or missing correlation
does not establish lineage. The normal contribution statement and diagnostics
are unchanged and never contain this opt-in private per-order projection.
It is not proof of full payment, fulfillment, message delivery, attribution,
or future retained revenue. Cross-workspace access and receipt allowlisting
remain the responsibility of the internal caller.
