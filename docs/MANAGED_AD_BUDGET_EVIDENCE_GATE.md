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

Future activation requires an authoritative client/workspace/account/campaign
scope resolver, verified currency/time-period aligned paid receipts, returns,
fees, variable costs, ad spend, explicit unknown attribution, duplicate/stale
record handling, sufficient samples and conversion latency. Product-level
profitability cannot substitute for campaign-level attribution. Reuse the
canonical economics kernel, event spine, Resource & Execution Governor and
Approval Ledger for bounded exact actions. Require authoritative approval and
a verified provider outcome before changing tracked budget state.
