# First supervised dropship test

Status: implemented and unit-tested in dry-run. Nothing here has been
live-validated against Meta, TikTok, Stripe or CJ. Do not switch any flag to
live without the owner's approval and a person watching.

## Recommended setup

One product, one platform, $10 a day, every money step approved by hand.

| Setting | Value | Why |
|---|---|---|
| `DROPSHIP_PLATFORMS` | `meta` | One platform keeps spend and attribution readable. Meta's lifetime insights give exact per-campaign spend; the TikTok path is less tested. |
| `META_DRY_RUN` | `false` only on test day | Everything else stays dry until the rehearsal passes. |
| `TIKTOK_DRY_RUN` | `true` | Not used in the first test. |
| `DROPSHIP_BASE_DAILY_CAP` | `10` | Owner's rule: $10/day to start. |
| `DROPSHIP_PROFIT_BUDGET_SHARE` | `0.15` | Cap grows only with realised profit: max($10, 15% of net profit). |
| `DROPSHIP_REQUIRE_APPROVAL` | `true` | A real-money launch is staged as a proposal; nothing spends until an operator approves it through the commerce execution sign-in. |
| `BUDGET_APPLY_LIVE` | `true` on test day | Lets the worker pause losing campaigns and cut budgets. The actuator refuses every increase whatever this flag says. |
| `PUBLIC_BASE_URL` | public `https://` store URL | Ads must point at a real landing page with Stripe checkout. |
| `CJ_ORDER_SANDBOX` / `CJ_PAY_TYPE` | `true` / `3` for the rehearsal | Orders are created but not paid; switch only once the flow is proven. |
| `DROPSHIP_MIN_INTERVAL_S` | `21600` (default) | The orchestrator considers a new cycle at most every 6h; a launch still needs a fully validated top product and no trial in progress. |

Live launches also need the risk gate's live-action approval, which main
keeps off (`backend.risk.gate.live_action_approved`). Until that approval step
exists, an approved proposal creates its campaigns in dry-run only.

Backstop outside MarketOS: set an account spending limit in Meta Ads Manager
(for example $20) so a bug cannot spend past it.

## How the money rules work now

- **Launch**: only the top-ranked product that is fully validated (live trend
  or operator pick, live competition data, live supplier quote, all three
  supplier fields) is launched, and only when no other trial is running.
- **Daily cap**: the gate counts the larger of the last 24h of spend and the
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

1. Rehearsal, no ad spend: Stripe test mode, CJ sandbox, Meta dry-run. Pick
   one product in onboarding step 4, approve the proposal, place a test
   order, check that the order reaches CJ with the three supplier fields.
2. Test day: set `META_DRY_RUN=false`, keep everything else, approve the
   proposal, and watch the first 72h. Check the campaign's spend in Ads
   Manager against `state/campaign_metrics.jsonl`.

## Still open

- Live calls to Meta (insights, pause, ad set budget) and TikTok are not yet
  tested against real accounts.
- Orders carry no per-campaign UTM, so with two campaigns on one product,
  sales are split by spend share.
- Only CJ supports live ordering; other suppliers are quote-only.
