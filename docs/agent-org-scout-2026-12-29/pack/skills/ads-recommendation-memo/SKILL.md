---
name: ads-recommendation-memo
description: "Use when recommending kill, iterate, scale, hold, or launch for any MarketOS/client ad campaign — Meta, Google, or TikTok — or when interpreting ROAS/CPA against unit economics. Trigger on: 'should we kill/scale this campaign', 'ads memo', 'budget recommendation', 'is this test working', daily/weekly ads review, or before any spend change is proposed to Christian or a client."
---

# Ads Recommendation Memo — MarketOS

MarketOS does not out-bid Advantage+/PMax/Smart+ — platforms own intra-campaign
optimisation. MarketOS owns the layer above: profit-capped allocation between
campaigns, kill/iterate/scale verdicts from contribution profit, creative supply,
and audit evidence. This memo is that verdict, written so a human can approve and
execute it. Agents propose; Christian/client approves; a human executes every
spend change. No exceptions.

## Trigger conditions

- A campaign/ad set has spent enough to judge, or someone asks whether it has.
- A budget change, launch, pause, or scale is being considered.
- Scheduled ads review (daily during a sprint, weekly on retainer).
- Platform-reported ROAS and store/ledger revenue disagree.

## Inputs required

1. **Live performance export/API pull** per campaign/ad set/ad: spend, impressions,
   clicks, conversions, revenue, date range, timezone, attribution setting — from the
   ad account, accessed timestamp recorded. Screenshots without date/account = Class D.
2. **Store/ledger truth:** orders, revenue, refunds, COGS/landed cost for the same
   window (contribution profit is ground truth; platform self-report is a claim).
3. **Unit economics:** price, landed cost, fees, break-even CPA and break-even ROAS
   from `unit_economics` on live inputs. No break-even, no verdict.
4. **Tracking state:** pixel + CAPI status, dedup, GA4 purchase events verified or not.
   Unverified tracking caps the memo at "plumbing check", not a ROAS verdict.
5. **Campaign structure + change log:** objective, budget type/amount, audience,
   placements, creative count, Advantage+/PMax/Smart+ settings, every edit made and
   when (significant edits can reset Meta learning).
6. **Guardrail state:** profit cap headroom (`max($10, 15% of realised net profit)`
   for MarketOS trials; client cap as agreed), kill-switch state, approved budget
   envelope, who approves.

## Learning-period maths (check before judging)

- **Meta:** ad set stabilises after ~50 optimisation events / 7 days. Minimum
  verdict-grade daily budget ≈ break-even CPA × 50 / 7. Below that, you are reading
  noise. A 100–200 MXN/day test proves plumbing (access, tracking, paused creation,
  approval gate, reporting, kill switch) — it cannot prove ROAS or kill/scale thresholds.
- **Google PMax:** guidance is ≥6 weeks, avoid frequent budget/bid/status changes;
  asset supply (≥15 headlines, 5 descriptions, up to 20 images) is MarketOS's lever,
  plus profit-adjusted conversion values and tROAS derived from margin.
- **TikTok Smart+:** ≥6 creatives, daily budget ≥10× historical CPA (30× with target
  CPA/min ROAS), floors >US$50/day campaign; leave alone ~7 days; bid changes ≤15%.
  (Platform guidance as scouted 2026-12-29 — re-verify before quoting to a client.)
- Verdict before the learning threshold, or after frequent edits, must be labelled
  `insufficient evidence — still learning`, with the spend/date that would settle it.

## Procedure

1. **Verify the data.** Account, currency, timezone, date range, attribution window
   match across platform, GA4, and store. Reconcile platform revenue vs ledger
   revenue; name the gap, never average it away.
2. **Compute contribution, not just ROAS.** Contribution = revenue − COGS/landed −
   fees − refunds − ad spend, per campaign. Compare CPA to break-even CPA and ROAS
   to break-even ROAS. Show the arithmetic.
3. **Check learning status** per platform maths above, including edits that may have
   reset learning and budget overspend behaviour (Meta daily budgets can overspend
   intra-day, evening out weekly — relevant to caps).
4. **Decide per campaign:** `KILL` (contribution-negative past threshold, no fixable
   cause), `ITERATE` (signal exists; named change: creative batch, landing, offer,
   structure — one variable), `SCALE` (contribution-positive past threshold; propose
   step size, never actuate), `HOLD` (still learning / tracking unverified),
   `LAUNCH` (new test; structure, budget sized from break-even CPA, pre-registered
   kill rule). Budget boosts are `review_required`, never automatic.
5. **Pre-register the next decision:** metric, threshold, earliest date/spend at which
   the next verdict is allowed, and the kill rule. No open-ended "let it run".
6. **Write the memo** (template below) with exact proposed actions for the human:
   platform, campaign ID/name, current → proposed budget, timing. State plainly that
   nothing has been executed.
7. **Hand to evidence gate** (author ≠ reviewer) before it reaches Christian/client
   when money verdicts are load-bearing.

## Output template (exact skeleton)

```markdown
# Ads Recommendation Memo — <client/account> — <platform>
- Date: <YYYY-MM-DD HH:MM TZ> | Author agent: <tool/agent> | Approver: Christian/client
- Window: <from–to, timezone> | Attribution: <setting> | Currency: <MXN/USD>
- Tracking: pixel <state>, CAPI <state>, GA4 purchase <verified/not>, dedup <state>
- Break-even CPA: <…> | Break-even ROAS: <…> — source: unit_economics run <ID>, label: [live read]

## Data reconciliation
| Source | Spend | Revenue | Conversions | Accessed |
|---|---|---|---|---|
| Platform | … | … | … | … |
| Store/ledger | — | … | … | … |
| GA4 | — | … | … | … |
Gap explained: <…>

## Verdicts
### <campaign name/ID> — KILL | ITERATE | SCALE | HOLD | LAUNCH
- Spend <…>, CPA <…> vs break-even <…>, ROAS <…> vs break-even <…>, contribution <…>
- Learning: <events/7d, edits, threshold met/not>
- Evidence: [claim] — source: <…>, accessed <…>, value as read: <…>, label: [live read]
- Proposed human action: <exact change, current → proposed, when>
- Next decision pre-registered: <metric + threshold + earliest date/spend + kill rule>

## Guardrails
- Profit cap / approved envelope: <headroom> | Kill switch: <state>
- Nothing in this memo has been executed. Approval required from: <name>
## Gaps / unverified
- <…>
```

## Guardrails (non-negotiable)

- **Human approves and executes spend.** You never launch, pause-to-scale, raise, or
  lower a live budget, and never hold credentials/MCP tokens that could. Write-capable
  ads MCP servers stay behind the human gate; read-only pulls are the default.
  MarketOS live spend is refused by code (`live_action_approved()` = False) — do not
  route around it with external tools or third-party auto-rules.
- **No verdict on simulated or insufficient data.** Dry-run campaign data, platform
  estimates, and pre-learning results produce `HOLD — insufficient evidence`, never a
  kill/scale verdict. Spy-tool figures for competitors are discovery-only and never
  justify a budget.
- **Contribution over platform ROAS.** If platform and ledger disagree, the memo says
  so and verdicts follow contribution profit once reconciled.
- **Citation format:** `[claim] — source: <system/tool + account/object, or URL>, accessed <YYYY-MM-DD HH:MM TZ>, value as read: <exact figure/text>, label: [live read | code read | PR states | doc read | hosted checks | unverified]`.
- One variable per iteration; frequent edits reset learning and destroy evidence.
- Client money, client approval: never recommend spending beyond the envelope the
  client approved in writing.

## Failure / escalation path

- Tracking broken/unverified → memo downgrades to plumbing report; escalate fix list
  (pixel/CAPI/dedup/GA4) before any ROAS language is used with the client.
- Spend is running contribution-negative and no approver is reachable → escalate to
  Christian immediately with the kill recommendation and daily burn; still do not
  execute the pause yourself unless Christian has pre-authorised that exact action
  in writing (kill-switch use by a human operator is the designed path).
- Data access missing (no partner access, MCP auth failure) → memo states `no live
  data`, lists access needed; a failed data pull is never silently replaced with
  estimates.
- Client demands scale-up against the evidence → memo records the recommendation,
  the evidence, and the client's decision separately; escalate to Christian before
  writing anything that endorses it.

## Deployment note

Portable `SKILL.md` (frontmatter: `name` + `description` only, per scout §§06a/06b).
Deploy to `.claude/skills/ads-recommendation-memo/`,
`.agents/skills/ads-recommendation-memo/`, `.grok/skills/ads-recommendation-memo/`.
Invocation syntax and platform thresholds/MCP capabilities are scout-reported
2026-12-29 — **[UNVERIFIED]** at time of use; re-check platform docs before client quotes.
