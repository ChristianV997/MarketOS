# Private managed review intake

This is a local advisory bridge, not an approval grant, provider integration,
public API, execution queue, or alternate ledger. The typed campaign entrypoint
recomputes PR #528's recommendation from reviewed canonical facts (#529); the
sales entrypoint replays all server-supplied bounded inbox history using #530.
An optional expected review ID prevents a stale selected review from silently
becoming a different draft after new incoming events. Campaign receipt expiry
is capped by budget freshness, reviewed period age, and every evidence expiry,
including the independently reviewed campaign coverage proof. Actionable
campaigns also require reviewed mature capture-cohort coverage; the receipt
records the exclusive UTC cutoff and measurement basis and expires no later
than that cutoff plus its policy freshness limit.
The explicit lazy dependencies fail closed on main before the reviewed lanes
land. Callers must bind verified identity/workspace and trusted source inputs.
Only an internal-operator membership in the internal workspace type may stage
these receipts; an identically named role in a client-service workspace is
not internal runtime authority.

It projects existing CompanyOS ApprovalRequest and ExecutionDecisionResult
contracts plus a non-dispatchable CockpitAction. The new ad-budget-change policy
is explicitly blocked in current mode. No actual budget is granted; the
Governor receives no currency-mismatched cap or spend. Receipt details carry
only safe aliases, hashes, bounded proposal amounts and non-authorizing mode;
no customer message body, contact data, secret or raw provider payload.

Optional receipt persistence is only through the injected local canonical
EventRepository. Repeated exact review intents replay the same event and
conflicting bodies fail closed. Default is no persistence. The cockpit registry
is intentionally not written: its older approval and dispatch mechanisms do
not implement identity-bound durable claims. No result may be used as a grant.

Run standalone tests on main. Run composed integration with #528, #529, #530
and #534 plus MARKETOS_REQUIRE_MANAGED_REVIEW_COMPOSITION=1 and
MARKETOS_REQUIRE_CAMPAIGN_ECONOMICS_TEST=1; dependency tests must not skip in
that composition. Provider authorization, transactional compare-and-set and
account-binding resolvers remain prerequisites for future supervised execution.
