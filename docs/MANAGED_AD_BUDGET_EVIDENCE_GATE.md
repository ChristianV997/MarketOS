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

Once the canonical reviewed-event and realized-contribution dependencies
(PR #529) are present, the adapter consumes reconciled canonical facts, not
platform claims. It evaluates actual receipts after reversals and variable
costs, retains a count of receipt-linked orders with positive net captures,
requires a matured observation period and explicit minimum order/spend
samples, and produces at most a bounded increase/reduction or hold. A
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
