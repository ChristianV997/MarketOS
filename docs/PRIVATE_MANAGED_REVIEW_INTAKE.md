# Private managed review intake

This is a local advisory bridge, not an approval grant, provider integration,
public API, execution queue, or alternate ledger. The typed campaign entrypoint
recomputes PR #528's recommendation from reviewed canonical facts (#529); the
sales entrypoint replays all server-supplied bounded inbox history using #530.
An optional expected review ID prevents a stale selected review from silently
becoming a different draft after new incoming events. Campaign receipt expiry
is capped by budget freshness, reviewed period age, and every evidence expiry,
including the independently reviewed campaign coverage proof and every
event row's evidence reference. Actionable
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

A sales draft is refused while any conversation of the same lead is waiting on a
human handoff, including a draft in a newer conversation; only the handoff itself
can be staged. The simulated Governor is asked about the reviewed action:
`scale_ad_budget` for an increase, `reduce_ad_budget` for a cut, `crm_mutation`
for a handoff and `send_sales_outreach` for a draft. A cut needs approval like an
increase does, but is not held by budget or quota limits, since it spends nothing.
It cannot carry new spend, and TrustOS, workspace and runaway blockers still
apply. The ledger keeps `ad_budget_change` blocked for review records in both
directions; this advisory check does not touch the automatic cut and kill paths.

A retried receipt goes through the repository append, so a journal that was
removed or changed by another writer raises `EventRepositoryStorageError` rather
than reporting success from memory. After a failed write the instance stays
blocked until an operator reviews the file and reopens it. UNC and device paths
(`\\server\share`, `//server/share`), and paths that resolve to one, are refused
for review receipts. Network filesystems mounted under an ordinary path are not
detected, so the operator must choose a local disk.

Run standalone tests on main. Run composed integration with #528, #529, #530
and #534 plus MARKETOS_REQUIRE_MANAGED_REVIEW_COMPOSITION=1 and
MARKETOS_REQUIRE_CAMPAIGN_ECONOMICS_TEST=1; dependency tests must not skip in
that composition. Provider authorization, transactional compare-and-set and
account-binding resolvers remain prerequisites for future supervised execution.

## Local campaign disposition and observed-state receipts

The typed local campaign entrypoints also support a terminal human checklist
disposition (`record_campaign_review_disposition`) and one independently
reviewed post-disposition state observation (`record_campaign_budget_observation`).
They require the exact persisted original review, same verified internal actor,
current typed source recomputation and unexpired review. The disposition is
only `selected_for_manual_review` or `declined`, never an approval. The canonical
receipt slot is keyed by workspace, campaign aliases and original budget
snapshot commitment, rather than the time-specific review ID or proposal.
A later review of the same observation cannot create a second disposition
by changing policy or proposed amount. Selection also checks the local replay
for newer reviewed budget snapshots or observed-state receipts for the same
campaign. Capture time, not review time, determines freshness; conflicting
equal-time commitments fail closed. A later review of old evidence cannot
revive it. A selection is also refused when another recorded review of the
campaign has a later cohort cutoff, or has different source evidence at the
same budget capture and cutoff (corrected costs or late refunds do not change
the budget snapshot). Neither such proposal can be selected; capture and review
a newer budget snapshot with the current evidence. Exact historical retries use the prefix before the existing
disposition and are idempotent; competing
choices, actor, review or other content are conflicts. This is a local single
writer, not a provider lock, multi-writer CAS, or an external execution queue.
Unrecorded external evidence is not visible to this local check.

A separately authorized human may perform work in their provider console
outside this system. No MarketOS receipt grants that authority. To record
subsequent campaign state, the observer must provide a distinct, freshly
reviewed `ReviewedCampaignBudget` and whole-campaign coverage reference,
captured after disposition and within original review expiry. The existing
campaign validator rechecks complete mature cohort controls, exact account,
campaign, currency, budget hash and coverage; stale, mismatched, over-cap or
unverified evidence produces no observation receipt. An in-policy independently
reviewed budget may match or differ from the proposal. The event records
`matching_proposal` or `different_observed_budget` with both amounts and hashes
of evidence references, not raw provider or document data. Neither proves who
changed the budget, execution of the proposal, additional profit or causality.
No new provider calls, HTTP controls, mutable approval store or sales outcome
claim is introduced. Sales would need independently observed outgoing or paid
facts and explicit correlation, not a human "done" flag.
