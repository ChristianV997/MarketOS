---
name: trend-scout-brief
description: "Use when scouting product/category trends or demand signals for MarketOS product research — Grok X search, spy tools, ad libraries, DataForSEO trends/SERP, marketplace signals. Trigger on: 'trend scout', 'what's trending', 'find product candidates', 'demand signal check', weekly scouting, or before a product enters supplier verification / unit economics."
---

# Trend Scout Brief — MarketOS

Scouting generates hypotheses, never verdicts. X chatter, spy-tool estimates, and
trend curves choose what to investigate; supplier quotes, citable ad-library records,
and live economics decide what to sell. This brief keeps that line bright so discovery
speed never launders into audit evidence.

## Trigger conditions

- New product/category candidates needed for `product_research` or a client sprint.
- A candidate someone found (X post, spy tool, marketplace) needs a signal check
  before supplier/economics work is spent on it.
- Scheduled scouting (weekly) for a niche, client vertical, or the luxury brand.
- A claim like "this is trending / selling well" needs grading before it travels.

## Inputs required

1. Scouting scope: niche/category, target market/country, language, price band,
   exclusions (restricted categories, brand/trademark risks, client conflicts).
2. Sources available and their terms: Grok `x_search`/web search, WinningHunter/
   FastMoss/PiPiAds (MCP/API where subscribed), official ad libraries, DataForSEO,
   marketplace bestseller pages. Record which are actually subscribed/accessible —
   do not cite a tool you did not query.
3. Budget for paid data calls (e.g. DataForSEO pay-as-you-go tasks) pre-approved by
   Christian; scout within it, report spend.
4. Known candidates to check, if any, with where they were first seen.

Terms guardrails before querying: Kalodata data must not be fed to AI tools
(reportedly forbidden — disqualifying until cleared in writing); no ad-library or
marketplace scraping as evidence; pytrends is unofficial, breaks, rescales 0–100 per
request — prototype only, never cited as primary evidence.

## Signal grading (label every signal)

| Grade | Signal | What it can support |
|---|---|---|
| S1 — citable | Official ad-library record (advertiser, creative, first/last seen, Library ID/URL, access timestamp); DataForSEO Trends/SERP query with parameters + timestamp | "Advertiser X has run this since <date>"; "search interest moved like this for these exact query terms" |
| S2 — directional | Marketplace bestseller/ranking pages read manually, Exploding Topics catalogue, Similarweb free estimates | "Worth investigating" — labelled estimate, dated |
| S3 — discovery-only | Spy-tool estimated sales/GMV/revenue/store revenue, X/social posts and sentiment, creator hype, vendor "winning product" lists | Hypothesis only. Never a finding, never a number in an audit |

Longevity rule: an ad still running after N days supports "someone keeps paying to
run this." It does not support ROAS, sales volume, or profitability. Write exactly that.

Coverage honesty: official Meta/TikTok/Google ad-library commercial coverage is
essentially EU/EEA (+Brazil/UK for Meta); US/MX commercial ads are largely absent.
Absence in the library is not evidence of absence in the market — say so in the brief.
MarketOS's own Ad Library/Google keyword adapters are contract/fixture-only; their
output is not a signal at all until live transport exists.

## Procedure

1. **Frame hypotheses.** From scope, list candidate products/angles and the question
   each signal must answer (demand? saturation? price point? creative format?).
2. **Query discovery sources** (S3): Grok X search for real-time chatter/sentiment
   with cited posts (handle, date, URL); spy tools for ads/stores running. Capture
   artefact + timestamp for everything you will mention. Manipulable and skewed is
   the default assumption for social data.
3. **Corroborate upward.** For each surviving candidate, seek S1: official ad-library
   records (longevity, advertiser count = saturation signal), DataForSEO trend/SERP
   query (exact terms, geo, date range recorded; cents per task — log cost).
   A candidate with only S3 stays a hypothesis, however exciting.
4. **Saturation + price read.** Count distinct advertisers/sellers found (with
   coverage caveat), observed price points as read (dated), creative formats in use.
   Observed prices are S1/S2 facts about listings, not about sales.
5. **Risk screen.** Trademark/brand, restricted category, shipping fragility/weight,
   seasonality, claim risk (health/earnings), supplier availability unknown until
   `supplier-quote-verification` runs.
6. **Rank for investigation, not for selling.** Order candidates by signal strength ×
   fit, each with the next evidence step that would kill or promote it (supplier
   quote, economics run, ad-library deep check). No sell/test verdict in this brief.
7. **Hand off** ranked candidates to `product_research` / `supplier-quote-verification`;
   brief itself goes through `evidence-gate-review` if any figure will be quoted onward.

## Output template (exact skeleton)

```markdown
# Trend Scout Brief — <niche/category> — <market>
- Date: <YYYY-MM-DD HH:MM TZ> | Scout agent: <tool/agent> | Scope: <…>
- Sources actually queried: <tool + query terms + date> | Data-call spend: <…>
- Coverage caveats: <ad-library geo limits, tool access limits>

## Candidates (ranked for investigation — not verdicts)
### 1. <product/category> — signal grade: S1 | S2 | S3-only
- Hypothesis: <why this might work, for whom, at what price band>
- Signals:
  - [claim] — source: <tool + record/post ID or URL>, accessed <YYYY-MM-DD HH:MM TZ>, value as read: <exact>, label: [live read | unverified], grade: S1|S2|S3
- Saturation: <advertisers/sellers found, coverage caveat> | Prices observed: <as read, dated>
- Risks: <trademark/restricted/shipping/claims/seasonality>
- Next evidence step: <supplier quote / economics / deeper check> — kills it if: <…>

## Rejected / parked
- <candidate — reason, signal grade>
## What this brief does NOT claim
- No sales, ROAS, or profitability figures are asserted. S3 signals are hypotheses.
## Hand-off
- To: product_research / supplier-quote-verification | Owner: <agent> | Christian decision: <none / approve data spend / approve investigation list>
```

## Guardrails (non-negotiable)

- **Spy and social data are discovery-only.** Estimated sales/GMV/revenue, store
  revenue models, and X posts never appear as findings or numbers in audits, pricing,
  or client material. Label grade S3 wherever mentioned internally.
- **No verdict on simulated/insufficient data.** This brief ranks investigation
  priority; sell/test/kill belongs to `product_research` + `unit_economics` on live
  supplier and demand evidence, approved by Christian.
- **Human approves spend.** Scouting never buys tools/subscriptions/data beyond the
  pre-approved cap, never launches ads or orders samples to "test demand".
- **Citation format:** `[claim] — source: <system/tool + account/object, or URL>, accessed <YYYY-MM-DD HH:MM TZ>, value as read: <exact figure/text>, label: [live read | code read | PR states | doc read | hosted checks | unverified]` — plus signal grade S1/S2/S3.
- **ToS:** no Kalodata-to-AI ingestion, no ad-library/marketplace scraping as
  evidence, no Pomelli automation. If a source's terms forbid the planned agent use,
  the answer is no.
- Author ≠ reviewer when brief figures feed a client deliverable.

## Failure / escalation path

- Only S3 signals exist for a candidate Christian/client wants to pursue → brief says
  so plainly, proposes the cheapest S1 corroboration + supplier quote, escalates the
  spend/time decision. Do not upgrade the grade under enthusiasm.
- Sources contradict (trend up, ad library empty; spy tool hot, SERP flat) → report
  both with grades and coverage caveats; contradiction is the finding.
- Paid source needed beyond cap (new spy subscription, DataForSEO top-up) → stop,
  escalate with cost and what it would settle; Christian approves purchases.
- Candidate raises trademark/restricted/compliance risk → park it, escalate before
  any supplier or creative work.

## Deployment note

Portable `SKILL.md` (frontmatter: `name` + `description` only, per scout §§06a/06b;
Grok is the natural X-scout seat, Codex/Claude/Antigravity run corroboration).
Deploy to `.claude/skills/trend-scout-brief/`, `.agents/skills/trend-scout-brief/`,
`.grok/skills/trend-scout-brief/`. Invocation syntax, Grok `x_search` parameters, and
spy-tool MCP availability/pricing are scout-reported 2026-12-29 — **[UNVERIFIED]** at
time of use; confirm access and terms before querying.
