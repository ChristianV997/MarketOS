# First supervised dropship test

Status: implemented and unit-tested in dry-run. Nothing here has been
live-validated against Meta, TikTok, Stripe or CJ. Do not switch any flag to
live without the owner's approval and a person watching.

**Test day spends only under a grant you write yourself.** A live launch needs
the risk gate's approval (`backend.risk.gate.live_action_approved`), which comes
from the grant file described in `docs/ai/LIVE_GRANT_DESIGN.md` (added by
PR 614). Without that change, or without a current file, approving a proposal
while Meta is live is refused with `live_action_not_approved`. The proposal stays
pending and nothing is created, not even dry-run campaigns. The rehearsal needs
no grant.

## Recommended setup

One product, one platform, $10 a day, every money step approved by hand. Set
the same values for the API and the orchestrator, and restart both after any
change: most are read at startup.

### Switches

| Setting | Rehearsal | Test day | Why |
|---|---|---|---|
| `DROPSHIP_PLATFORMS` | `meta` | `meta` | One platform keeps spend and attribution readable. |
| `DROPSHIP_REQUIRE_APPROVAL` | `true` | `true` | The top product is staged as a proposal, in dry-run too. |
| `DROPSHIP_BASE_DAILY_CAP` | `10` | `10` | Owner's rule: $10/day to start. |
| `DROPSHIP_PROFIT_BUDGET_SHARE` | `0.15` | `0.15` | Cap = max($10, 15% of realised net profit). |
| `DROPSHIP_MIN_INTERVAL_S` | `21600` | `21600` | The orchestrator considers a new cycle at most every 6h (default). |
| `META_DRY_RUN` | `true` | `false` | The switch that makes ads real. |
| `TIKTOK_DRY_RUN` | `true` | `true` | Not used in the first test. |
| `BUDGET_APPLY_LIVE` | `false` | `true` | Lets the worker pause losing campaigns and cut budgets. Every increase is refused whatever this says. |
| `CHECKOUT_DRY_RUN` | `false` | `false` | Dry-run checkout never creates an order, so the rehearsal needs real Stripe test-mode checkout. |
| `STORE_DRY_RUN` | `true` | `false` | Only a Shopify store uses it (the built-in product page is always real), but a live launch is refused until it is `false`. |
| `SUPPLIERS_DRY_RUN` | `false` | `false` | Real CJ quotes. A made-up quote has no real CJ product to order. |
| `SUPPLIER_ORDERS_DRY_RUN` | `false` | `false` | Sends the test order to CJ. With `true` the order never leaves MarketOS. |
| `FULFILLMENT_LIVE` | `true` | `true` | With `false` an order CJ refuses is not marked `FAILED` and stays `RECEIVED`. |
| `CJ_ORDER_SANDBOX` | `true` | `false` | See "CJ orders" below. |
| `CJ_PAY_TYPE` | `3` | `3` or `2` | See "CJ orders" below. |
| `ADLIB_DRY_RUN` | `true` | `false` | Real competitor ads. A real-money launch refuses made-up ones. |
| `ORCHESTRATOR_HANDLES_CYCLES` | `true` | `true` | Set on the API, so it does not run the same cycles as the orchestrator. |

### Credentials and addresses

| Setting | Value |
|---|---|
| `PUBLIC_BASE_URL` | Public `https://` address of the API, which serves the product pages. |
| `STRIPE_SECRET_KEY` | Test key (`sk_test_...`) for the rehearsal, live key on test day. |
| `STRIPE_WEBHOOK_SECRET` | Signing secret of the Stripe webhook that posts to `{PUBLIC_BASE_URL}/webhooks/stripe`. Test and live mode have different ones. Without it every paid order is refused (503) and never recorded. Events: `checkout.session.completed`, `checkout.session.async_payment_succeeded`, `charge.refunded`, `charge.dispute.created`, `payment_intent.payment_failed`. |
| `CJ_EMAIL`, `CJ_API_KEY` | CJ account email and API key. Both are needed. |
| `META_ACCESS_TOKEN`, `META_AD_ACCOUNT_ID` | Test day only. The account id goes in without `act_`. Without both, Meta stays in dry-run. |
| `META_PAGE_ID`, `META_PIXEL_ID` | Numbers from your Facebook Page and your pixel in Events Manager. A live Meta launch is refused without both. With the pixel set, the product page loads it (page view, product view, checkout start, and purchase on the return from a checkout made with a live Stripe key; a rehearsal reports none). The page has no cookie consent banner. |
| `META_AD_IMAGE_URL` | Optional `https://` picture for the ads. The product page has no picture of its own, so without this Meta has none to use. |

### Sign-in

Every route below needs a signed-in operator and answers 503 until sign-in is
set up. Follow `docs/IDENTITY_DEPLOYMENT.md`: set `MARKETOS_IDENTITY_ISSUER`,
`MARKETOS_IDENTITY_AUTHORIZED_PARTIES`, `MARKETOS_IDENTITY_JWKS_FILE` and
`DATABASE_URL`, create the `internal` workspace and add yourself as
`internal_operator`.

### Where data is kept

| Data | Location |
|---|---|
| Orders, customers | `data/marketos.db`, **relative to the working directory**. No setting changes it. Start the API and the orchestrator from the same directory, or they use two different order databases. |
| Proposals, launches, product catalog, campaign metrics | `MARKETOS_STATE_DIR` (default `state`, also relative). Must be the same directory for both processes. |
| Runtime state | `STATE_PATH` (default `state/state.db`). It does not follow `MARKETOS_STATE_DIR`. |

On a host that is rebuilt on deploy, keep both `data/` and the state directory
on a persistent disk.

### CJ orders

With `CJ_ORDER_SANDBOX=true` and `CJ_PAY_TYPE=3` (the defaults) **CJ never
ships anything**, even if a real customer has paid. That is right for the
rehearsal only. Before taking real orders set `CJ_ORDER_SANDBOX=false`, and
choose one:

- `CJ_PAY_TYPE=3`: MarketOS creates the order unpaid. A person must pay it in
  CJ, or it never ships. This keeps every money step in a person's hands.
- `CJ_PAY_TYPE=2`: CJ takes the cost from the CJ balance automatically.

`live_problems` in the proposals list (below) shows what still blocks a
real-money launch, including `stripe_webhook_secret_missing`,
`stripe_test_key` and `cj_orders_sandboxed`. The last two are expected during
the rehearsal. It does not flag unpaid CJ orders.

Backstop outside MarketOS: set an account spending limit in Meta Ads Manager
(for example $20) so a bug cannot spend past it.

## Picking and approving a product

There is no screen for this yet; use the HTTP routes. `$URL` is the API
address and `$TOKEN` the operator's session token.

```sh
# Pick 1 to 10 products. The best fully validated one becomes a proposal.
curl -X POST "$URL/api/dropship/proposals" -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" -d '{"products": ["Desk Lamp"]}'

# Pending proposals, what blocks a launch, and today's cap.
curl "$URL/api/dropship/proposals" -H "Authorization: Bearer $TOKEN"

# Approve or reject one.
curl -X POST "$URL/api/dropship/proposals/PROPOSAL_ID/approve" -H "Authorization: Bearer $TOKEN"
curl -X POST "$URL/api/dropship/proposals/PROPOSAL_ID/reject" -H "Authorization: Bearer $TOKEN"
```

- These answer HTTP 200 even when nothing happened: read `status` and `reason`.
- Approving validates the product again. `refused` means nothing launched and
  the proposal is still pending.
- Approving twice launches once. A proposal expires after 24 hours.
- If the server stops in the middle of a launch, the proposal stays
  `launching` and blocks other approvals. Look in Ads Manager for a campaign
  first; after an hour the reject request clears it.
- The orchestrator's own cycle also stages proposals, for products it found.

## How the money rules work now

- **Launch**: only the top-ranked product that is fully validated (live trend
  or operator pick, live competition data, live supplier quote, all three
  supplier fields) is launched, and only when no other trial is running.
- **Daily cap**: it covers every ad launch, not only dropship. The gate counts the larger of the last 24h of spend and the
  daily budgets of real campaigns still running, so a campaign launched
  yesterday still uses today's cap.
- **Measurement**: spend comes from the platform's lifetime totals, logged as
  the increase since the last read (no double counting). Sales come from real
  paid orders for that store product since launch, split across its
  campaigns by spend share. Placeholder spend is never recorded.
- **Kill**: no sale after max($15, gross profit per sale) spent, or the 72h
  trial ends with ROAS below breakeven (at least 1.0).
- **Boost**: ROAS at least max(1.5, 1.2 × breakeven) with 2+ sales is
  recommended ×1.3 (at most once every 24h, inside the daily cap, best winner
  first). Like every budget increase on main, it is held for review and never
  sent to the platform automatically.

Breakeven ROAS = retail price ÷ (retail − landed cost − payment fees), taken
from the validated supplier quote at launch.

## Order of the test

1. **Rehearsal, no ad spend.** Use the rehearsal column. Pick a product,
   approve its proposal, and check that the campaign id starts with `dry`.
   Restart the orchestrator: it reads the product catalog only at startup, and
   without the new product it cannot order it from CJ. (The order-side fixes remove this step.) Buy the product on its
   page (`page_url` in the approval's answer) with a Stripe test
   card and a US address, and check that the sandbox order in CJ has the
   customer name, shipping method and ship-from country.
2. **Start clean.** Stop both processes and move `data/marketos.db` away, so a
   new one is created. Otherwise the test orders count as profit and can raise
   the daily cap. Dry-run launches can stay: they are ignored once Meta is live.
3. **Test day.** Set the test-day column and the live Stripe values, restart
   both, and check that `live_problems` is empty. Pick the product again
   (rehearsal proposals are replaced), approve it, and restart the orchestrator.
   Just before approving, write `/etc/marketos/live_grant.json` as root, for
   `meta` only, with `max_daily_budget` 10 and the shortest `expires_at` that
   covers the launch. The app must not be able to write it. It covers creating
   ads for as long as it is valid, so delete it as soon as the launch is done:
   pauses and budget cuts never need it.
4. **Turn the ads on by hand.** The campaign, ad set and ads are all created
   **paused**, and nothing in MarketOS activates them. Switch on all three in
   Ads Manager. The 72h trial counts from the approval, not from this moment.
5. **Watch the first 72h.** Compare the spend in Ads Manager with
   `campaign_metrics.jsonl` in the state directory.

**To stop spending, pause the campaigns in Ads Manager.** That is the only step
that stops them whatever state MarketOS is in.

Creating the file `KILL_SWITCH` in the state directory blocks new launches (both
processes see it). Holding real supplier orders needs the order-side fixes. It
pauses campaigns already running only with the ad-safety fixes (PR 592), only
while the orchestrator is running, and only if Meta is live and accepts the
pause; check Ads Manager afterwards. A campaign paused this way is still judged
and still counts against the daily cap.

The worker also pauses campaigns the kill rule catches, with
`BUDGET_APPLY_LIVE=true`.

## Still open

- The live-action approval step (see the top) does not exist.
- The Page, pixel and ad creative have not been tried against a real Meta
  account. The purchase event comes from the buyer's browser, so it can miss
  sales; orders and profit are counted from the Stripe webhook only.
- The product page shows no product picture.
- Live calls to Meta (insights, pause, ad set budget) and TikTok are not yet
  tested against real accounts.
- Orders carry no per-campaign UTM, so with two campaigns on one product,
  sales are split by spend share.
- Only CJ supports live ordering; other suppliers are quote-only.
