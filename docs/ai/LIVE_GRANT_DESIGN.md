# Live ad spend: grant design (proposal, not built)

Status: options for the owner to decide. Nothing here is implemented.

## Where `main` stands (bfc518f)

- `/tiktok/launch` refuses unless the TikTok adapter is in dry run; `/commerce/*` refuses live dispatch
  (`backend/commerce/live_authority.py`); `backend/optimization/budget_actuator.py` allows only pauses and
  non-increases. No mounted route was found that performs a live launch.
- `backend/launch/orchestrator.py` (`launch_product`, `launch_product_tx`) decides "live" from the adapter's
  dry-run flag alone. Its only API-side caller chain goes through `backend/dropship`, which no mounted route uses.
- The approval ledger (`evaluation/companyos/approval_ledger.py`) is offline policy evidence. By its own contract
  it cannot grant or restore a live approval.
- Drafts #581, #592 and #593 add launch paths, a daily cap and a dropship approval step. They were not reviewed here.

So before those drafts make a launch reachable, one thing must answer "may this money move?".

## Rules any option should keep

1. Checked where money moves (campaign create, budget raise, resume), not only in the route.
2. Never needed to pause, stop-loss or use the kill switch.
3. Bound to the verified workspace, platform, action and a maximum daily and total amount.
4. Expires, can be revoked, and records who granted it from a verified principal, never from a request field.
5. Missing store, unreadable record or any error means refused. An environment flag alone never authorizes.

## Options

| | A. Flags plus cap | B. Grant store in Postgres (recommended) | C. Operator-issued grant file |
|---|---|---|---|
| Authority | env switches and the daily cap | a row written by a signed-in operator | a file written by a host command |
| Who and when recorded | no | yes | host user only |
| Revoke, expire | redeploy | per grant | delete or edit the file |
| Needs | nothing new | identity database (already required for sign-in) | filesystem access |
| Effort | smallest | medium: table, migration, two routes, one check | small |
| Weakness | fails rules 3 and 4 | more code | fails rule 4 for multi-user use |

With B, the ledger stays policy evidence: it says which actions need a human, and the grant store records that a
human said yes. The ledger's refusal to grant does not change. A single `require_grant(...)` call in the launch,
budget-raise and resume paths is the only new gate.

C is a reasonable stopgap for one supervised test run by the owner on their own host.

## Decisions needed

1. A, B or C (or C now, B before a second operator).
2. Single use per launch, or a time window with a total amount cap.
3. Who may grant: `internal_operator`, or a new permission held by fewer people.
4. Whether a grant and the launch may come from the same person.
5. Whether #581, #592 and #593 wait for this, or merge with launches still off.
