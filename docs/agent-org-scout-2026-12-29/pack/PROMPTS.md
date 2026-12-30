# MarketOS Paste-Ready Prompts — Top 10 Recurring Tasks

**Owner:** Christian Villegard · **Written:** 2026-12-29 · Local pack, not merged to repo.
**How to use:** copy one prompt, fill every `[BRACKET]`, paste into the named tool. Each prompt is self-contained: it restates the guardrails so it works even where `AGENTS.md` isn't loaded. If a bracket can't be filled, delete that line rather than letting the tool guess.
**Constitution:** pack `AGENTS.md` (draft for repo root) wins over any prompt here. Branch naming: `agent/<tool>/<module>/<slug>`. Evidence citation format (AGENTS.md §9): `[claim] — source: <system/URL>, accessed <YYYY-MM-DD HH:MM TZ>, value as read: <exact figure>, label: [live read | code read | PR states | doc read | hosted checks | unverified]`.

**Universal guardrails (already embedded in each prompt — do not strip):**
- Fail-closed: no verdict on simulated/fixture/undated/spy-tool/social data (#578/#600/#610/#615); label simulated inputs everywhere.
- Christian approves verdicts/prices, merges, and executes every spend change. Agents never launch/raise/pause-to-scale live ads, place supplier orders, or charge clients. `live_action_approved()` hard-returns `False`; do not work around the gate.
- Author ≠ reviewer. A skipped/neutral review = no review.
- No secrets/client credentials in code, configs, prompts, or PRs. No ad-account/supplier-order/payment MCP tokens in any agent config, ever. Read-only tokens for research.
- No LICENSE in repo: don't add one, don't share code externally, never vendor AGPL/SSPL/ELv2/`ee/` code.
- ToS: no Pomelli scraping/automation (manual + emulate only); no Kalodata data into AI; no ad-library/AliExpress scraping as evidence.
- `sales_automation` is `ready_for_internal_use`, not sellable. Contract-only surfaces (Google keyword demand, Meta Ad Library, identity undeployed, Render unverified) are never described as working integrations.
- State tests actually run with results, or "not run" + why. Never imply a green suite you didn't run.

---

## 1. Merge triage — Muse (coordinator) or Claude Code, read-only

**When:** Monday planning, or after a merge burst. **Mode:** READ-ONLY. **Time:** 20–40 min agent, 10 min Christian.

```text
You are the MarketOS coordinator doing READ-ONLY merge triage. Do not modify
code, comment on PRs, merge, approve, or close anything. Christian merges.

Context: MarketOS, fail-closed ecommerce/ads decision engine. Baseline:
[BASELINE: e.g. main 9f7749b, 2026-12-29 scout — 5 open drafts #624, #632–#635,
0 issues; replace with current]. Offers: audit 7,500–25,000 MXN, sprint
25,000–75,000, retainer 15,000–40,000/mo. Live spend is refused by code
(live_action_approved() = False); #624 operator grant was draft/on hold —
verify its current state, do not assume.

Task: list every open PR and every PR merged/closed since [DATE/BASELINE].
For each open PR give: number, title, author tool if stated, draft/ready,
module(s) touched (services/*, backend/risk, backend/economics, identity,
adapters, frontend), CI hosted-check status exactly as shown (a cancelled/
neutral check is not green), review state and whether reviewer ≠ author,
and blockers. Flag specifically: (a) anything touching backend/risk/gate.py,
profit cap max($10, 15% realised profit), kill switch, spend lock, dry-run
flags, or workspace binding — these need Christian's explicit pre-approval;
(b) PRs claiming live verification — quote the claim and label it
[PR states] unless hosted-check/live evidence is attached; (c) closed-
unmerged PRs whose feature others may assume exists (precedent: #541 sprint
gate, #522 Browser Use parked/security-blocked — do not revive);
(d) collisions: two open PRs editing the same files.

Output: 1) delta table vs baseline (merged / closed-unmerged / new / still
open), 2) recommended merge order with one-line reason each, 3) "needs
Christian decision" list (verdicts, prices, spend, licence, #624-class
unlocks), 4) leftover-defect candidates. Cite every fact:
[claim] — source: <PR#/URL>, accessed <date time TZ>, value as read: <exact>,
label: [PR states | hosted checks | code read | unverified]. If you cannot
access GitHub, say so and stop — do not reconstruct state from memory.
```

## 2. Leftover-defect sweep — Codex (read-only sandbox) or Claude Code

**When:** after merge bursts; precedent #588 (5 known unfixed, incl. dry-run flag re-sending real supplier orders). **Mode:** READ-ONLY, report only; fixes are separate PRs (Prompt 4). **Time:** 45–90 min agent.

```text
You are doing a READ-ONLY leftover-defect sweep of MarketOS at [COMMIT/BRANCH].
Do not edit files, open PRs, or run anything that writes, spends, orders, or
messages. Running existing tests read-only is allowed only if I confirm here:
[TESTS OK: yes/no].

Hunt specifically for defects that break fail-closed behaviour:
1. Simulated/fixture/mock/undated data reaching a verdict, report, or UI
   without a simulated label and verdict refusal (#578/#600/#610/#615).
2. Dry-run flag combinations (SUPPLIERS_DRY_RUN, ADLIB_DRY_RUN, META_DRY_RUN,
   TIKTOK_DRY_RUN, supplier-order flag) that can send a real order/ad, send
   twice, or lose a paid order. Check paid-only + webhook-once (#622),
   multi-item holds (#628), refund reversal (#628/#630), tax not counted as
   profit (#630). Quoting must never equal ordering.
3. Spend paths that skip check_spend, the profit cap, the cross-process
   spend lock (#631), ask-before-launch/scale/kill (#597), or the kill
   switch (#609/#592) — including a second process/orchestrator path and
   restart/crash mid-launch creating a second campaign (#616).
4. Workspace/identity leaks: routes choosing their own workspace, cross-
   workspace WebSocket/session leaks (#612 class), silent demo-fixture
   fallback, export screening missing secrets/other-workspace IDs/personal
   data (#632 class).
5. Invented claims in generated listings/ads/reports (#601); placeholder
   IDs or fake account IDs in shipped paths.
6. Contract-only surfaces presented as live: Google keyword demand
   (DisabledLiveTransport), Meta Ad Library fixture, identity undeployed,
   Render unverified.

For each finding: severity (spend/data/verdict/cosmetic), file:line, exact
code quoted, how it triggers, evidence label [code read], and a suggested
fix scope (not the fix). Separate "confirmed in code" from "suspected —
needs test". End with areas you did NOT cover. No finding without a citation;
no "looks fine" without saying what you read.
```

## 3. Evidence audit — Muse (QA gate), read-only

**When:** before any audit/sprint report reaches Christian or a client. **Mode:** READ-ONLY. **Time:** 45–60 min agent.

```text
You are the MarketOS QA-evidence gate. Audit the attached deliverable
[FILE/REPORT] READ-ONLY: do not rewrite it, soften verdicts, or fill gaps
with estimates. Your job is to refuse what the evidence cannot support.

Rules you enforce: (1) No verdict (sell/test/kill/scale) may rest on
simulated, fixture, undated, spy-tool-estimated, or social-post data —
WinningHunter/FastMoss/PPSPY sales/GMV figures and Grok/X signals are
discovery only. Kalodata data must not appear at all (AI-use reportedly
forbidden). Scraped ad-library/AliExpress data is not load-bearing evidence.
(2) Every number needs: source system/URL, accessed date-time, exact value
as read, label [live read | code read | PR states | doc read | unverified].
Undated = demoted. (3) Unit economics needs landed cost: supplier, variant,
product price, freight to [TARGET COUNTRY], fees, delivery estimate, MOQ,
timestamp. Price without freight, or unstated tax/duty treated as zero
instead of an evidence gap, fails the audit. (4) Ads verdicts need learning
evidence: ~50 optimisation events/7 days/ad set on Meta (budget ≈ break-even
CPA × 50 / 7/day); a 100–200 MXN/day history supports plumbing/readiness
findings only, never a ROAS verdict. TikTok Smart+ floors (>US$50/day,
10× CPA/day) and PMax ≥6-week guidance apply likewise. (5) Tracking claims
need pixel + CAPI dedup/EMQ evidence, not assertion. (6) Platform-reported
ROAS is not contribution profit; Shopify Sidekick/Magic output and
Pencil/AdCreative scores are never evidence. (7) Prices quoted for SaaS
must show a live re-check date — 2026 pricing changed repeatedly; scout
figures alone are [unverified]. (8) sales_automation must not be pitched;
contract-only/undeployed surfaces must not read as working integrations.

Output: PASS / PASS-WITH-RELABLES / REFUSE, then a table: claim → citation
present? → grade (verified/estimate/assumed/simulated) → required fix
(cite, relabel, or delete). List every verdict and whether its evidence bar
is met. Christian approves final verdicts and prices — flag anything that
needs his decision rather than deciding it.
```

## 4. Module hardening — Claude Code (lead) or Codex (delegated), WRITE via PR

**When:** one scoped fix/feature in one module. **Mode:** WRITE, branch + draft PR, Christian merges. **Time:** 1–3h small, 0.5–2 days feature.

```text
Implement exactly this scoped change in MarketOS: [TICKET: module, behaviour
change, acceptance criteria, out-of-scope]. Nothing else — no drive-by
refactors, especially in backend/risk/, backend/economics/, services/status.py.

Setup: branch agent/[claude|codex]/[module]/[slug] in an isolated worktree.
Read AGENTS.md first; it wins over this prompt. If the change touches the
risk gate, profit cap, kill switch, spend lock, identity/workspace binding,
or any spend path, STOP and get Christian's explicit approval before coding
— state that you are stopping and why.

Fail-closed requirements: simulated/missing/undated inputs must still refuse
verdicts and stay labelled (#578); dry-run defaults stay ON and quoting
never orders; no placeholder IDs/fake data/demo fallback; generated copy
must not invent sales/review/discount/spec/shipping claims (#601); workspace
binding must not weaken. Do not add a LICENSE, vendor AGPL/SSPL/ELv2/ee/
code, add secrets/credentials to code or configs, or flip any dry-run flag
in committed config. Check licence of anything you add and record it in
THIRD_PARTY_NOTICES.md / docs/oss/LICENSE_MANIFEST.yml.

Deliverable: draft PR early (scope, files, module, evidence bar, out-of-
scope), then final PR with: what changed and why, tests actually run with
exact results (or "not run" + why — never imply a green suite), hosted CI
status as shown, docs updated if behaviour/readiness changed
(docs/SERVICE_MODULES.md), provenance (authoring tool+model, skills/MCP
used, sources), and what remains [unverified] — especially any live-account
behaviour you did not test against real Meta/TikTok/Shopify/CJ/issuer.
You do not merge, approve your own PR, or review it as sole reviewer:
request cross-tool review (Claude-authored → Codex/Bugbot; Codex-authored →
Claude Code Review/Bugbot). Christian merges.
```

## 5. Test-gap hunt — Codex (bulk) with Claude Code spot-review, read-only report

**When:** before a sprint/live test, or monthly. **Mode:** READ-ONLY report; test-writing is Prompt 4. **Time:** 60–90 min agent.

```text
READ-ONLY test-gap hunt in MarketOS at [COMMIT]. Do not write tests or edit
files in this task. Running the existing suite is allowed only if confirmed:
[TESTS OK: yes/no]. Exact test/lint commands are [COMMANDS — fill from repo
config; if unknown, say so, do not invent commands].

Prioritise gaps where a regression would spend money, double-send, leak data,
or misstate a verdict:
- Verdict refusal on simulated/fixture/undated inputs per module
  (product_research, ecommerce_operator decision path, consulting proposal).
- Profit cap counting committed budgets, one-trial-at-a-time, top-validated-
  only (#581); spend lock unavailable → live refused (#631); drawdown stop
  persisting across restart (#602); crash mid-launch → no second campaign
  (#616); kill switch pausing running campaigns and unsent pause reported
  as failed (#592/#609).
- Supplier order: paid-only, webhook-once, idempotency, dry-run flag matrix
  cannot re-send (#622); multi-item hold, refund/partial-refund reversal,
  tax excluded from profit (#628/#630).
- Workspace isolation: cross-workspace reads/exports/WebSocket, session
  switch reset, no demo fallback (#612), export screening (#632).
- Evidence demotion: undated/fixture evidence cannot read as current/
  top-grade (#615); mock cannot pass as real (#600); anti-invented-claims
  (#601); unstated tax/duty = gap not zero (#635).
- Identity: unconfigured → 503 on protected routes (correct, not a bug);
  membership checked per request; routes bound to verified workspace.

Output ranked table: gap → risk if regressed → existing coverage found
(file:test name, quoted) or "none found" → proposed test (arrange/act/assert
in one line) → size S/M/L. Distinguish "no test" from "test exists but
asserts nothing meaningful". Cite files/lines; label [code read]. End with
what you did not inspect. PR-body test-count claims are [PR states,
unverified] — hosted CI is the record.
```

## 6. Docs sync — Codex or Claude Code (non-author of the change), WRITE via PR

**When:** after merges that change behaviour/readiness; known drift: `docs/SERVICE_MODULES.md` SaaS section predates #570 identity. **Time:** 30–60 min.

```text
Sync MarketOS docs with code at [COMMIT / PR #]. WRITE via branch
agent/[tool]/docs/[slug] + draft PR; Christian merges; request cross-tool
review (author ≠ reviewer). Scope: [DOCS: e.g. docs/SERVICE_MODULES.md,
docs/IDENTITY_DEPLOYMENT.md, docs/GOOGLE_ADS_KEYWORD_DEMAND.md,
docs/META_AD_LIBRARY_EVIDENCE.md, README]. Do not change code behaviour in
this PR; if code and docs disagree, report which you believe is wrong
instead of silently aligning docs to a bug.

Rules: readiness labels are the repo's (services/status.py) and assert
"logic is real", not "proven with a client" — never upgrade a label in docs
without code evidence. State plainly what is contract-only (Google keyword
demand: DisabledLiveTransport; Meta Ad Library: offline fixture), what is
implemented-but-undeployed (identity: off until configured, never run
against a real issuer, protected routes 503 unconfigured), what is
live-untested (Meta/TikTok/Shopify/CJ adapters, dry-run defaults), and that
live spend is refused by code (live_action_approved() = False; #624 state:
verify, don't assume). sales_automation: ready_for_internal_use, not
sellable. Render deploy: unverified unless you attach proof; Vercel preview
= frontend only. No LICENSE exists — do not add one or imply one.

Every changed claim cites its source: [claim] — source: <file:line or PR#>,
accessed <date>, label: [code read | PR states | doc read | unverified].
List claims you could not verify and left marked [unverified]. PR body:
files touched, claims changed with citations, tests run or "docs-only, not
run", provenance (tool+model).
```

## 7. Release notes — Muse or Gemini (Docs/Sheets/Drive delivery), draft only

**When:** after a merge batch Christian wants summarised (internal or client-safe). **Mode:** DRAFT — Christian approves before anything is sent/published. **Time:** 20–30 min.

```text
Draft release notes for MarketOS merges [PR RANGE / SINCE DATE] at [COMMIT].
Audience: [internal Christian | client-safe — no repo internals, no other
clients, no secrets/workspace IDs]. Draft only: do not publish, send, tag,
or post anywhere. Christian approves wording.

Source discipline: use PR titles/bodies and hosted CI checks only; label
PR-body claims [PR states] and test counts [unverified] unless CI confirms.
Do not claim live verification (Meta/TikTok/Shopify/CJ/identity) unless the
PR attaches live evidence — "nothing was tried against real Meta" (#592) is
the honest default. Do not describe contract-only surfaces (Google keyword,
Ad Library), undeployed identity, or unverified Render deploys as shipped
integrations. Closed-unmerged PRs are listed as "not landed" with impact
(precedent: #541 sprint gate, #522 Browser Use parked) — never imply their
features exist.

Structure: 1) Headline delta vs [BASELINE] in 3 lines, 2) Spend safety /
guardrails, 3) Commerce correctness, 4) Evidence honesty, 5) Identity/
workspace, 6) Frontend, 7) Infra/CI, 8) Still unverified / known gaps,
9) Decisions needed from Christian (verdicts, prices, licence, #624-class
unlocks). Each bullet: PR# + one-line user-visible effect + evidence label.
No marketing adjectives without a number behind them.
```

## 8. Client audit kickoff — Muse (coordinator), parallel dispatch

**When:** audit sold (7,500–25,000 MXN), data arriving. **Mode:** agents analyse; Christian approves price/scope/verdicts. **Time:** ~half-day burst, Christian 1.5–2.5h total.

```text
You are the MarketOS coordinator kicking off a paid audit. Client:
[NAME/TYPE: ecommerce | clinic | gym | restaurant | B2B | luxury]. Scope sold:
[SCOPE]. Price: [MXN — Christian approved; if blank, stop and ask him, do
not quote]. Data received: [LIST: ad account partner/read-only access, GA4,
store export with COGS/shipping/fees/returns, review export, ticket export,
Klaviyo/CRM metrics, creative set, supplier quotes]. Data missing: [LIST].

Non-negotiables: fail-closed — simulated/missing inputs refuse the verdict,
deliver readiness+economics+gaps instead; Christian approves verdicts/prices
and executes any spend change (agents propose paused drafts/specs only; no
ad/supplier/payment tokens in agent configs); client credentials via partner
access only, never passwords/tokens in prompts/configs; spy-tool estimates
and X/social signals are discovery only; Kalodata data must not be fed to
AI; no scraping ad libraries/marketplaces as evidence; sales_automation is
not sellable (assess messaging/CRM gaps only); SaaS recommendations are
client-paid (Christian's envelope ~2,000–2,500 MXN/mo) with prices re-checked
live and dated.

Dispatch these lanes in parallel and assemble one evidence register:
1 Research (product_research + Antigravity + Grok X hypotheses): WinningHunter
discovery [MCP caps/AI-use terms unverified] → public ad-library verification
with Library IDs/dates; DataForSEO trends/SERP (query+timestamp stored);
competitor price snapshots (dated, cited). Non-ecommerce: competitor/ad
presence + demand signals only.
2 Economics (unit_economics): contribution/order, break-even ROAS/CPA, CAC
payback, scenarios, fee-leakage scan; landed cost with freight; unstated
tax/duty = gap, never zero; every assumption labelled.
3 Customer (customer_intelligence): VOC mining of review/ticket exports —
themes, aspect sentiment, verbatim bank → hooks/FAQ/objections; ICP vs
playbook [luxury_products/clinic_wellness/other].
4 Creative (creative_growth): hook×angle matrix, fatigue only on real
performance data, next-batch briefs, claim-safety (no invented claims).
5 Ads/analytics (ecommerce_operator read-only + Gemini Google/GA4 read):
pixel+CAPI dedup/EMQ, GA4 purchase, learning status (~50 events/7d/ad set;
100–200 MXN/day history = plumbing findings, no ROAS verdict), Advantage+/
PMax structure.
6 Stack (profit_stack_advisor): cheapest-sufficient client-paid stack
(Judge.me/Klaviyo/BeProfit/Lifetimely/support-AI per-resolution math as
applicable), prices live-checked + dated or marked [unverified].

Output: evidence register (claim → source → accessed → exact value → grade),
draft report with verdicts clearly marked DRAFT FOR CHRISTIAN, explicit
"verdict refused because…" list, COGS/time log, and next-step offer sizing
(verdict-grade test ≈ break-even CPA × 50 / 7 per day ≥7 days Meta, ≥6–10
creatives, pre-registered thresholds). Nothing goes to the client until
Christian approves verdicts and prices.
```

## 9. Creative batch — Cursor/Grok Build (UI/assets) + Claude Code (brief/gate)

**When:** audit/sprint/retainer batch. **Mode:** generate via native/specialist tools; Christian approves batch before upload/launch. **Time:** 1–2h agent/operator per batch.

```text
Produce a MarketOS creative batch. Product/offer: [PRODUCT + verified facts:
specs, materials, price, shipping promise — only what is proven]. Audience/
angle set: [ANGLES]. Channels: [Meta | TikTok | Shopify listing | Google].
Language: [ES/EN]. Forbidden claims: [LIST — plus always: no invented sales,
reviews, discounts, specs, shipping promises (#601); health/earnings/
before-after claims need substantiation or deletion].

Step 1 — Brief first (creative_growth): hook×angle matrix, UGC scripts,
allowed/forbidden claims, product-truth constraints from supplier/economics.
Scripts are approved before generation; do not generate from unapproved copy.
Step 2 — Generate, native/free first: Google Pomelli MANUALLY by operator
(free, no public API — never scrape/automate its UI; export files, note
English-only copy needs ES rework, commercial terms [unverified]); Meta
Advantage+ Creative enhancements recorded on/off per ad (assets may be
Meta-locked [verify GenAI terms]; AI disclosure required); TikTok Symphony
only if TikTok spend exists (Seedance $5k/30d gate — do not chase); Shopify
Sidekick for listings (feed verified facts, claim-check output, never cite
it as evidence). Specialist only if in scope/budget: Creatify app/MCP
$15–55/mo (API $99+ client-funded; auto-launch/optimise OFF), Pencil Core
$14 operator seat (scores are not evidence; IP rights [verify]), Photoroom
$0.02–0.10/image or Claid [ToS verify] for product photos.
Step 3 — QA gate: compare every asset against supplier truth photo (colour/
logo/texture drift = reject or label lifestyle render), claims check,
disclosure check, ES copy check, placement specs. Registry entry per asset:
source tool, script/prompt, date, approver, intended campaign, provenance.

Deliverable: batch folder + registry table + rejected-assets list with
reasons. Do NOT upload to ad accounts, launch, or change budgets — Christian
approves the batch and executes every spend change. Report batch COGS
(seats/credits/photo-API) against the audit/sprint fee.
```

## 10. Weekly retro — Muse, read-only synthesis

**When:** Friday, 20 min Christian. **Mode:** READ-ONLY draft; decisions are Christian's.

```text
Draft the MarketOS weekly retro for [WEEK OF DATE]. Read-only synthesis: do
not change code, subscriptions, SaaS seats, prices, or client commitments.
Christian decides; you bring numbers.

Inputs: [merge delta vs last week, open drafts/blockers, audits/sprints/
retainers delivered + fees MXN, verdicts refused and why, creative batches
+ registry/ROAS feedback on real spend only, research sweeps + evidence
added, incidents/drills, tool cap-hits (Claude Pro / AI Pro / Codex / Cursor
— measured, not vibes), COGS: AI subs ~2,000–2,500 MXN/mo baseline + SaaS
seats + DataForSEO/photo-API usage; ad spend is client's, report separately].

Structure: 1) Shipped (PR#s, evidence labels; closed-unmerged named as not
landed), 2) Sold/delivered (MXN, Christian time vs estimate — audit target
1.5–2.5h, burst ~half day), 3) Evidence health (verdicts issued vs refused,
live-data gaps: WinningHunter/CJ/DataForSEO status [unverified items
named]), 4) Guardrails (kill-switch drill due/passed, leftover defects,
identity/licence/Render blockers still open), 5) Money (revenue − COGS,
subscription/SaaS changes proposed with measured justification — Cursor
legacy→X switch is permanent, flag before any switch; upgrades only on
2–4 weeks of measured cap-hits), 6) Next week: ONE named sellable step +
merge queue + decisions needed from Christian (verdicts, prices, licence
pick, #624/live-test, client approvals).

Cite figures with source+date or mark [unverified]. No vanity metrics:
merge count without leftover-defect count is incomplete. End with questions
for Christian, max 3, each with options and your recommendation.
```

---

## Prompt hygiene

- **Fill brackets or delete lines.** An unfilled `[PRICE]`/`[COMMANDS]` invites invention — the exact failure these prompts exist to prevent. Test/lint commands and current PR states are **[unverified]** in this pack; fill from repo config/live GitHub at paste time.
- **One task per paste.** Combining prompts (e.g. sweep + fix) breaks author≠reviewer and read-only/write separation.
- **Record provenance** with every output: tool+model, prompt used, date, inputs. Grok Router model-visibility on where available — a hidden model is unusable evidence.
- **Prices in prompts** are scout-reported 2026-12-29 (sections 01–04); re-check live before quoting a client. Pomelli terms, Meta GenAI reuse/Spanish video, WinningHunter MCP caps/AI-use, CJ live behaviour, Creatify MCP limits, Pencil IP rights, Gemini Ads eligibility: all **[unverified]** until tested on Christian's accounts.
