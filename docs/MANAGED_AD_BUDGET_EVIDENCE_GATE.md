# Managed Ad Budget Evidence Gate

Automatic campaign-budget decisions are review-only until paid-sale economics
and authorization are bound to the same campaign. The legacy campaign log
aggregates unscoped spend and attributed/estimated revenue; revenue minus
advertising expense excludes COGS, payment fees, fulfillment and refunds.
It is not verified contribution profit and cannot justify a scale-up or pause.

- The production worker and dashboard use the existing budget scaling path,
  holding current budgets and requesting review. Raw diagnostic metrics
  remain visible; profit is unknown, not zero.
- Historical ROAS bands require explicit shadow simulation. Supplier
  reliability fixture inputs are keyed by campaign ID; no provider lookup.
- The direct and batch automatic actuator fail closed even with the global
  live flag or self-asserted approval metadata. Summaries label simulated
  budget deltas as proposals, not realized changes; the orchestrator does not
  optimistically mirror proposals onto campaign artifacts.

## Reviewed campaign advisory workflow

The existing `compute_scaling_decisions(reviewed_campaign=request)` accepts
a private `CampaignBudgetReviewRequest` instead of reading the unscoped
legacy metrics. Its scope extends the reviewed contribution contract with
platform and exact opaque `ad_account_ref`/`campaign_id` aliases. All rows
and each independent reviewed-event source manifest must bind that exact
scope, including currency, timezone, product, tax basis and local-date
period. Source and review artifacts must remain fresh. A verified current
daily budget receipt binds its hash to the scope, actual amount and timestamps;
operator caps are explicit same-currency planning constraints.

A provider campaign's daily budget can cover several products. Reviewed
product-period campaign-linked economics alone cannot establish whole-campaign
profitability. Before **any** adjustment, the budget snapshot must include
`campaign_products` and a distinct, fresh, human-confirmed
`coverage_reference` attesting the entire campaign product roster throughout
the measurement period and at the budget capture, not just products with
captured orders or selected rows. Its `campaign_coverage_hash` binds exact
scope, roster, budget amount and capture reference; the existing
`budget_snapshot_hash` then includes the coverage proof. Only a roster
containing exactly the measured product is supported by this one-product
calculation. Unknown, expired, mismatched, or multi-product coverage retains
reviewed product economics as diagnostics but holds the entire campaign
budget; even an otherwise profitable slice cannot request scale-up, nor can
an unprofitable slice request scale-down. A reviewed hash binds an operator
attestation; it does not independently fetch provider truth or authorization.

Once the canonical reviewed-event and realized-contribution dependencies
(PR #529) are present, the adapter consumes reconciled canonical facts, not
platform claims. It evaluates actual receipts after reversals and variable
costs, retains a count of receipt-linked orders with positive net captures,
requires a matured observation period and explicit minimum order/spend
samples. Elapsed calendar time is not proof of capture-cohort completeness.
Actionable recommendations require the canonical reviewed-event cutoff proof
from all five post-capture roles (refunds, chargebacks, payment fees, supplier
costs and other variable costs). The common exclusive cutoff covers linked
observations for the original capture cohort—including after the period end—
and must be independently reviewed after the cutoff. The cutoff must be at
least the operator's `maturation_days` past period close, not after review
time, and strictly newer than `max_cohort_age_hours` (default 24). Legacy
period-only evidence remains diagnostic; incomplete, too-early, stale, or
future cutoffs cannot request an adjustment. An observed cutoff does not
prove no future reversals. Result fields distinguish historical flow from
reviewed capture-cohort completeness and expose the cutoff/freshness so
private receipts cannot outlive the data. The adapter produces at most a bounded
increase/reduction or hold. A
positive proposal is a candidate for a controlled test, not proof of causal
lift or authorization. Review-only proposals are not written into the shared
unscoped scaling log, and direct/batch actuation remains blocked.

Standalone tests verify the unavailable-dependency hard gate; the composed
review tests (including positive and negative outcomes) must run with
`MARKETOS_REQUIRE_CAMPAIGN_ECONOMICS_TEST=1` after the reviewed-event lane is
composed, not skipped on integration verification.

Future live activation requires an authoritative client/workspace/account/campaign
scope resolver, verified currency/time-period aligned paid receipts, returns,
fees, variable costs, ad spend, explicit unknown attribution, duplicate/stale
record handling, sufficient samples and conversion latency. Product-level
profitability cannot substitute for campaign-level attribution. Reuse the
canonical economics kernel, event spine, Resource & Execution Governor and
Approval Ledger for bounded exact actions. Require authoritative approval and
a verified provider outcome before changing tracked budget state.
