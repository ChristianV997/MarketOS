# MarketOS Agent-Org Workflows

**Owner:** Christian Villegard · **Written:** 2026-12-29 · **Status:** local operating pack, not merged to repo
**Sources:** `~/workspace/marketos-external-leverage-scout-2026-12-29.md` + `marketos-scout-sections/01–04` (accessed 2026-12-29), repo state §00 (main `9f7749b`, inspected 2026-12-29/30). Prices/API claims are scout-reported; items marked **[unverified]** must be re-checked live before client promises or spend.

---

## 0. Non-negotiables (every workflow inherits these)

1. **Fail-closed.** Audits refuse verdicts on simulated data (#578; extended #600/#601/#610/#615). `live_action_approved()` in `backend/risk/gate.py` hard-returns `False` today; the only unlock path, operator grant #624, is draft/on hold. No workflow below assumes live spend is possible until Christian merges/decides #624 *and* identity is configured against a real issuer.
2. **Christian approves verdicts and prices, and executes every spend change.** Agents propose, draft paused, and prepare evidence. No agent unpauses, raises a budget, places a supplier order, or sends client-facing verdicts. Budget boosts are `review_required`, never actuated (#581).
3. **Author ≠ reviewer.** The tool that wrote a PR/asset/report never reviews it. Cross-family review: Claude-authored → Codex/Bugbot review; Codex-authored → Claude Code review; UI → Antigravity browser QA.
4. **Evidence or it didn't happen.** Every number in a deliverable carries source + timestamp + query/URL/ID, or is labelled `assumed` / `simulated` / `unverified`. Spy-tool sales/GMV estimates are **discovery only**, never verdict inputs. Scraped ad-library/AliExpress data is never load-bearing (Meta Automated Data Collection Terms; scout 02 §2).
5. **Sales automation is not sellable.** `sales_automation` is `ready_for_internal_use`, simulation-only qualification, gated Chatwoot draft path. Never pitch it; audits may *assess* a client's messaging/CRM, not promise MarketOS will run it.
6. **Client-pays SaaS.** Christian's envelope is ~2,000–2,500 MXN/mo total AI subscriptions (~US$100–126). Anything ≥US$99/mo (Creatify API, Triple Whale $219+, Birch Pro $99, Prisync $99) is a client-funded line item or it doesn't happen. Audit 7,500–25,000 MXN · sprint 25,000–75,000 MXN · retainer 15,000–40,000 MXN/mo.
7. **No credentials in agent configs/workspaces.** Partner/role access only, per-client tokens, never in repo. **No ad-account, supplier-order, or payment MCP tokens in any agent config, ever** (per pack AGENTS.md §2.7) — read-only evidence pulls only; write-capable MCP (Meta Ads MCP can write) is not connected to agents. Christian executes in platform UI.
8. **Licence:** repo has **no LICENSE** (all rights reserved). Do not vendor AGPL/SSPL/ELv2/`ee/` code (Metabase, Twenty, ComfyUI GPL into distributed product, PostHog/Chatwoot `enterprise/`). MIT/Apache/BSD pieces run *beside*, not inside, unless Christian picks the licence (hybrid proprietary-kernel + Apache-2.0 surfaces recommended in scout).

### Tool roles (one accountable lead per artifact)

| Role | Tool | Owns | Never does |
|---|---|---|---|
| Coordinator / QA-evidence gate | **Muse** | Intake, task ledger, parallel dispatch, evidence audit, delivery assembly, weekly retro | Merge, spend, client verdict sign-off |
| Lead engineer / reviewer | **Claude Code** | Architecture, hard PRs, review of Codex PRs, evidence-gate logic (`backend/risk/`, `services/`) | Review own PRs; approve spend |
| Implementer / cross-reviewer | **Codex** | Well-scoped delegated tickets, bulk transforms, review of Claude PRs | UI steering line-by-line; self-review |
| Interactive / UI | **Cursor / Grok Build** | React/frontend, Design mode, Bugbot review. *Legacy Pro → X switch is permanent — don't switch casually* [scout 06a] | Backend guardrail changes without Claude review |
| Research / browser QA | **Antigravity** (Manager) | Parallel research fan-out, browser QA recordings/screenshots, Deep Research | Hold write-capable MCP in browser workspace |
| Google operator | **Gemini** (+ Google Ads/Analytics MCP, mostly read) | GA4/Google Ads evidence pulls, Docs/Sheets/Drive delivery | Execute budget changes without Christian confirming in-product |
| X scout | **Grok** | X trend/social hypotheses | Supply audit evidence (hypotheses only, corroborate) |
| Human | **Christian** | Verdicts, prices, merges, every spend execution, client presentation | — |

Shared context: canonical root `AGENTS.md`; `CLAUDE.md` = `@AGENTS.md` shim; no `GEMINI.md` (Antigravity combines both); skills authored once as `SKILL.md` → `.claude/skills/`, `.agents/skills/`, `.grok/skills/`; one `.mcp.json` (Claude+Grok), mirrored Antigravity config. Grok hooks: set `failClosed` explicitly (default fails open).

### Module map (repo labels, scout §00)

| Module | Label | Workflow use |
|---|---|---|
| `product_research` | `ready_for_client_service`, drops to `needs_live_data` on simulated inputs | Audit/sprint research; verdict withheld without live supplier+ad evidence |
| `unit_economics` | `ready_for_client_service` (pure math, `backend/economics/kernel.py`) | Break-even CAC/ROAS, scenarios; needs real cost inputs, incl. tax/duty (#635 draft: unstated = gap, not zero) |
| `ecommerce_operator` | readiness ready; contribution/decision `needs_live_data` | Kill/scale logic on real spend/order numbers only |
| `creative_growth` | `ready_for_client_service` | Briefs, hook×angle matrix, fatigue — **produces briefs, not assets** (assets: Workflow D) |
| `customer_intelligence` | `ready_for_client_service` | ICP/segments, 7 vertical playbooks (incl. luxury_products, clinic_wellness); dataset priors population **[unverified]** |
| `sales_automation` | `ready_for_internal_use` — **not sellable** | Internal only; gated Chatwoot human-review drafts |
| `digital_products` | `ready_for_client_service` | Offer/funnel plan; validation estimate is a labelled model |
| `profit_stack_advisor` | `ready_for_client_service` | Cheapest-sufficient stack (Shopify/Woo/Medusa; Stripe MX vs Mercado Pago MX); provider price freshness **[unverified]** |
| Consulting stack | `consulting_*`, `market_research*`, `supplier_logistics_research`, evidence register, proposal draft (`requires_review`; #632 approve/export still draft) | Audit spine: signed-in operator → verified workspace → stored evidence → review → economics → client-safe view → proposal |

Adapters: Meta/TikTok/Shopify/CJ = real transport, dry-run default, **live-untested** ("Nothing was tried against real Meta", #592). Google keyword demand + Meta Ad Library = **contract-only, no live transport** by decision. Identity (#570/#575/#579/#580/#623) implemented, **not deployed, never run against a real issuer**; unconfigured → protected routes 503. Render deploy **unverified** (Vercel previews pass, frontend only; compose stack boots in CI).

---

## A. Feature PR lifecycle across tools

**Trigger:** Christian approves a scoped ticket (feature, defect, hardening). **Cadence:** continuous; merge train paused ~28h at last inspection after ~114 merges/2 days — velocity is not the constraint, leftover defects are (#588 class; largely addressed #591/#622/#628/#630, live-untested).

| # | Step | Owner | Artifact | Gate |
|---|---|---|---|---|
| 1 | Intake: one-paragraph ticket — module, user-visible change, evidence bar, out-of-scope. Muse checks it doesn't duplicate an open draft (#624, #632–#635 at last inspection) or re-open a closed-unmerged path (#522 Browser Use parked, 186 pip-audit findings — do not revive; #541 sprint gate closed unmerged — re-verify before assuming it exists) | Muse + Christian | Ticket in ledger | **G1 Christian approves scope** |
| 2 | Plan (multi-module or guardrail-touching only): file map, test plan, fail-closed impact statement — "what happens when data is simulated/missing/credentials absent?" | Claude Code (lead) or Cursor Plan mode (UI) | Plan comment on ticket | Muse QA: plan names rollback |
| 3 | Implement in isolated worktree/branch. Delegated well-scoped → Codex; hard/architectural → Claude Code; UI/React → Cursor/Grok Build. One PR = one concern; no drive-by refactors in `backend/risk/`, `backend/economics/`, `services/status.py` | Author tool | Branch + commits | Hooks block `.env`/secret edits, spend-changing commands |
| 4 | Self-verification: run targeted tests + full suite if kernel/gate touched; paste **actual output**, not "tests pass". PR-body suite claims (~17.5k) are `[PR states, unverified]` until CI confirms | Author tool | Test output in PR body | CI: CodeQL, Semgrep, test, build 22.x/24.x, container-smoke, stack-boot, dependency-audit (Codacy cancelled repeatedly — don't cite it as green) |
| 5 | Cross-review by a different tool family + Bugbot where available. Reviewer checks: simulated-data paths refuse verdicts; dry-run flags cannot re-send real orders (paid-only + webhook-once, #622); spend paths call `check_spend`/lock (#631); no invented claims (#601); workspace binding (#579/#580/#634) | Non-author tool | Review comments, approve/request-changes | **G2 reviewer ≠ author, no unresolved blocking comments** |
| 6 | Browser QA for UI PRs: Antigravity drives the real surface, records screenshots; verify no silent demo-fixture fallback (#612), honest query-failure notices, session isolation | Antigravity | Screenshots/recording attached to PR | Muse QA gate: evidence attached, not described |
| 7 | Docs sync in same PR if behaviour changed (`docs/SERVICE_MODULES.md` already lags #570 — known drift; don't add more) | Author tool | Doc diff | Reviewer checks |
| 8 | Merge | **Christian only** | Merge commit | **G3 Christian merges.** No auto-merge, no agent merge, ever |
| 9 | Post-merge: Muse logs delta vs last baseline (what closed, what regressed, what's still `[unverified]`), updates leftover-defect list | Muse | Delta note | — |

**Time estimates:** small defect PR 1–3h agent wall-clock, Christian 10–20 min (scope + merge). Module feature 0.5–2 days agent, Christian 30–60 min. Guardrail/kernel change: add half-day review; never same-day merge without cross-review.
**Failure modes:** author self-review; PR body claiming live verification that never happened; contract-only surface described as working integration (Google keyword, Ad Library); merging #624-class spend unlock without the Workflow F drill first.

---

## B. Paid audit delivery with module agents (7,500–25,000 MXN)

**Shape:** parallel burst, ~half a day agent wall-clock, **Christian 1.5–2.5h total**. Sellable for ecommerce *and* any business running ads (service, clinic, gym, restaurant, B2B) — non-ecommerce audits lean on consulting stack + `customer_intelligence`/`unit_economics`/`creative_growth`; product-research/supplier modules are ecommerce-specific. **Refuse the verdict, not the audit:** if inputs are simulated/missing, deliver readiness + economics + evidence gaps, explicitly not a performance verdict.

### B0. Intake & data request (Day 0, Christian 30 min)
- Muse issues data request: ad account read-only/partner access (never client passwords/tokens in chat/config), GA4 access, store export (orders, COGS, shipping, fees, returns), review export (Judge.me/Okendo/Yotpo/Google), ticket export (Gorgias/Zendesk/HubSpot), Klaviyo/CRM flow metrics+screenshots, current creative set, supplier quotes if any.
- Confirm in writing: scope, price, what verdicts are/aren't possible with the data they'll actually provide, client-pays SaaS clause, AI-disclosure/claims rules.
- **Gate G1: Christian approves price + scope.** No agent quotes.

### B1. Parallel burst (half day; all lanes start together, Muse coordinates)

| Lane | Module / tool | Work | Artifact |
|---|---|---|---|
| 1 Research | `product_research` + Antigravity research + Grok X scout | Demand/saturation: WinningHunter discovery → public ad-library verification with Library IDs (Workflow E); DataForSEO trends/SERP; competitor price snapshots (dated, cited URLs) | Evidence register entries, provenance table |
| 2 Economics | `unit_economics` + Claude Code | Contribution margin/order, break-even ROAS = 1/contribution-margin%, break-even CPA, CAC payback, price-ladder scenarios, fee-leakage scan (review-app order cliffs, Klaviyo profile bloat, double-meter support AI). Tax/duty unstated = gap (#635), never zero | Economics model, every assumption labelled |
| 3 Customer | `customer_intelligence` + Muse subagents | VOC miner on review/ticket exports: aspect themes, sentiment by theme, verbatim bank → ad hooks/FAQ/objections; ICP/segment vs playbook (luxury/clinic/etc.) | VOC report + verbatim bank |
| 4 Creative | `creative_growth` + Cursor (assets per Workflow D if in scope) | Hook×angle matrix, fatigue read (only if real performance data), next-batch briefs, claim-safety check (#601) | Creative brief pack |
| 5 Ads/analytics | `ecommerce_operator` (read-only) + Gemini (Google Ads/GA4 MCP) + Meta MCP read | Tracking audit: pixel + Shopify native CAPI (Maximum) dedup/`event_id`, EMQ, GA4 purchase; learning status (~50 events/7d/ad set — verdict before that is not evidence); Advantage+/PMax structure; rule-frequency vs learning resets | Tracking + structure findings |
| 6 Stack | `profit_stack_advisor` + consulting stack | Cheapest-sufficient stack, client-pays recommendations with prices re-checked live (Judge.me $15 flat, Klaviyo $20–25, BeProfit free→Lifetimely $49, Gorgias/HubSpot/Fin per-resolution math — scout 04) | Stack recommendation, fee-leakage findings |
| 7 Digital/sales assess | `digital_products`; sales = assessment only | Offer/funnel gaps; messaging/CRM gap assessment (**not** a `sales_automation` pitch). Cold-outreach findings include deliverability: SPF/DKIM/DMARC, spam complaints <0.3% (aim <0.1%), never client's primary domain | Gap list |

### B2. QA-evidence gate (Muse, 45–60 min agent)
- Every number traced to source+timestamp or relabelled assumed/simulated/unverified. Spy estimates quarantined to "discovery" appendix. Sidekick/Magic output never cited as evidence. Pencil/AdCreative scores never presented as evidence.
- Verdict check: simulated inputs → `no_live_data` verdict withheld (#578). Small-budget history (100–200 MXN/day) → plumbing/readiness findings only; ROAS verdict refused (scout 03 §9).
- Cross-check economics inputs with client COGS/returns — garbage inputs are the #1 reliability risk, not the math.

### B3. Christian review & delivery (Christian 60–90 min)
- **Gate G2: Christian approves verdicts, prices, recommendations.** Agents' draft proposal (`consulting_proposal_draft`, `requires_review`) is not client-safe until he does.
- Delivery: report + evidence appendix + next-step offer (sprint/retainer) with honest sizing: verdict-grade test budget ≈ break-even CPA × 50 / 7 per day ≥7 days (Meta), ≥6–10 creatives, pre-registered kill/scale thresholds.
- Log: audit COGS (tool seats used, DataForSEO spend, photo-API pennies), time, verdicts refused and why — feeds Workflow G retro.

**Time:** agent burst ~4h wall-clock parallel; Muse QA ~1h; Christian 1.5–2.5h (intake 0.5h + review/delivery 1–2h). **COGS target:** free platform layers + ≤1 specialist seat month amortised; creative COGS well under one subscription slot (scout 01).

---

## C. Supervised sprint week (25,000–75,000 MXN)

**Preconditions (all must hold, else sell audit/readiness instead):**
- Audit done or equivalent evidence in hand; unit economics signed off by Christian.
- Sprint authorization gate re-verified in code (#541 closed unmerged — do not assume it landed).
- Client-funded test budget sized for learning (Meta ≈ CPA×50/7/day ≥7d; TikTok Smart+ floor >US$50/day, 10× CPA/day, ≥6 creatives — defer TikTok unless client pays and creative volume exists; PMax ≥6 weeks, don't promise channel-level control).
- Tracking verified: pixel + CAPI dedup, GA4 purchase, EMQ checked (Workflow B lane 5).
- If MarketOS code will touch spend: #624 grant decided, identity configured vs real issuer, Workflow F drill passed. **Until then, Christian executes in Ads Manager / official MCP under his own login (agency-operator model); agents prepare paused-draft specs only (no write tokens in agent configs).** Meta client-account API needs Advanced Access + Business Verification (weeks, **[unverified timeline]**) — partner role access is the sprint route.
- Pre-registered kill/iterate/scale thresholds from unit economics, signed by Christian + client before launch. No mid-flight edits (learning resets); budget steps ≤~20–30%.

| Day | Work | Owner | Gate/artifact |
|---|---|---|---|
| Mon | Kickoff: thresholds, budget envelope, profit cap `max($10, 15% realised net profit)` logic explained, one-trial-at-a-time (#581); creative batch finalised (Workflow D); listing/feed QA (Shopify Sidekick output claim-checked, never trusted) | Muse + Christian | **G1 Christian + client sign thresholds/budget** |
| Tue | Build paused: consolidated Advantage+ sales campaign (few ad sets), cost-cap/min-ROAS from margin (tight caps starve learning — set deliberately), exclusions = business rules only, Advantage+ Creative enhancements recorded on/off per ad; Google: PMax/Search via API `validate_only`/paused, profit-adjusted conversion values, tROAS from margin | Claude Code/Gemini propose; **Christian creates/unpauses** | **G2 Christian executes launch.** Account spend cap + daily alert set; rollback = pause, not delete |
| Wed–Thu | Observe, don't edit. Daily read: spend vs cap, events vs 50/week pace, EMQ/dedup, contribution reconciliation from store orders (ground truth, not platform self-report), creative fatigue signals | Muse + Gemini/Meta MCP read-only | Daily 15-min note; anomaly → Workflow F |
| Fri | Mid-point verdict check against pre-registered thresholds **only if evidence bar met**; else "insufficient evidence, continue/refuse" is the verdict. Creative iteration briefs for next batch; VOC from new reviews/tickets | Module agents parallel (½ day) | **G3 Christian approves any kill/scale/budget change and executes it** |
| Weekend | Campaigns run under caps/alerts; no agent edits; Christian on call for kill switch only | Christian | Spend alerts to phone **[unverified — no proven alerting today; set platform alerts manually]** |
| Next Mon | Sprint report: contribution profit, verdict per campaign (kill/iterate/scale) with evidence, creative-to-ROAS registry update, retainer offer (15,000–40,000 MXN/mo) only if sprint proved value | Muse assembles; Christian presents | **G4 Christian approves report + retainer price** |

**Retainer shape (after one proven sprint):** weekly cycle = Workflow G + one creative batch (D) + one research sweep (E) + verdict meeting. Autonomous ads/SaaS: **not yet, intentionally disabled** — never sell them.
**Time:** Christian ~4–6h across the week (kickoff, launch, daily skim, verdict, report); agents ~2–3 days cumulative. Ad spend and SaaS are client's.

---

## D. Creative pipeline — Pomelli / native tools / specialist APIs

**Principle:** MarketOS owns brief, claims gate, approval, asset registry with provenance/disclosure, creative-to-ROAS feedback. Generation is commodity: platform-native free first, one cheap specialist second, OSS internal later. Never build models/editors/brand-kit/copywriter (scout 01).

| Stage | Tool & route | Notes / guardrails | Time |
|---|---|---|---|
| 1. Brief | `creative_growth` (Claude Code/Muse): product truth, supplier/economics constraints, allowed/forbidden claims, hook×angle matrix, UGC scripts | Claim-safety (#601): no invented sales/review/discount claims. Script approved **before** generation | 30–60 min/batch |
| 2a. Brand/photoshoot (manual) | **Google Pomelli** — free, no public API, ~202 countries incl. Mexico, English-only **[output/commercial terms unverified]** | Operator-run only; **do not scrape/automate UI**. Export files → ingest with provenance. Spanish copy reworked by agent/human. Emulate Business DNA workflow in MarketOS; don't depend on Labs experiment surviving | 30–45 min/SKU set |
| 2b. Meta native | **Advantage+ Creative** (free with spend): backgrounds, expansion, text, video-from-static | Enhancements recorded on/off per ad; generated assets reportedly must stay on Meta **[verify GenAI terms]**; Spanish video availability **[unverified]**; AI disclosure required; daily overspend up to 75% possible — caps still Christian's | In Ads Manager at build |
| 2c. TikTok native | **Symphony Creative Studio** (free; credits by spend, amounts unpublished) | Only if TikTok spend exists. Seedance gate $5,000/30d or BytePlus tokens **[MX eligibility unverified]** — do not chase. Human approves script/avatar disclosure | Per batch |
| 2d. Shopify listing | **Sidekick/Magic** (included in plan; Basic $29/yr-billed–$39/mo) | MarketOS feeds verified facts, checks output; Sidekick generation via API **[unverified]** — assume admin UI. Client pays Shopify | 15 min/listing QA |
| 3a. UGC video specialist | **Creatify** app/MCP $15–55/mo (~$0.98/15s avatar video at Pro list); API $99+/mo **client-funded only** | Disable auto-launch/optimise agent. MCP commercial limits **[unverified]**. Export masters to registry | ~5 credits/video |
| 3b. Static/resize seat | **Pencil Core $14/mo** (no public API; Meta-partner status **[unverified]**) | Operator tool; scores are black box — never evidence; Core/Growth IP rights **[verify before client work]** | Per batch |
| 3c. Product photo API | **Photoroom** $0.02 cutout / $0.10 edit; **Claid** photoshoot/batch (ToS data-use **[verify]**) | Human compares output vs supplier truth photo (colour/logo/texture drift → returns); label lifestyle renders | Pennies/SKU; 500 SKUs ≈ $10–50 |
| 4. QA gate | Muse + Christian | Claims, disclosure, product truth, language (ES), placement specs; registry entry: source tool, prompt/script, date, approver, intended campaign | **Gate: Christian approves batch before any upload/launch** |
| 5. Feedback | `ecommerce_operator` + creative registry | CTR/ROAS per hook/angle/format from real spend only; fatigue → next batch brief. No spend = no fatigue verdict | Weekly (Workflow G) |

**Skip:** AdCreative.ai ($39+/20 downloads), Arcads (opaque/auto-renew), Firefly API (enterprise), Jasper/Copy.ai (duplicate of existing LLM subs), Runway/Pika as core. **Later:** diffusers (Apache-2.0) internal pipeline with logged seed/workflow/model hash; ComfyUI (GPL-3.0) prototyping only, never embedded in distributed product without licence review; check every model-weight licence separately.
**Batch economics:** free layers + Pencil Core *or* Creatify Standard + photo pennies = well under one subscription slot per audit. $55 tiers only during paid delivery.

---

## E. Research sweep — WinningHunter / DataForSEO / CJ

**Purpose:** feed `product_research` + evidence register with citable live inputs; the repo's #1 gap is live market data (Ad Library/Google keyword contract-only). **Rule: discovery ≠ evidence.** Sweep output is candidates + verified citations, or an explicit `no_live_data` refusal.

| Step | Tool | Method | Evidence standard |
|---|---|---|---|
| 1. Discover | **WinningHunter** Standard $79/mo (~$48 yearly after promo) **[MCP/API caps + AI-use/export terms unverified — trial-verify first]**; FastMoss only if TikTok Shop is a target channel; Grok X scout for social hypotheses | Ad/store/TikTok Shop candidates, angles. Basic tier reportedly omits ad DB — Standard is the seat | Estimates labelled `vendor estimate, discovery only`. **Kalodata: do not use** — terms reportedly forbid feeding data to AI without written consent |
| 2. Verify ads | Public Meta Ad Library / Google Ads Transparency / TikTok Creative Center (browser, Antigravity); Meta Ad Library API only for EU/UK/BR-delivered ads | Per-ad Library ID/URL, advertiser, first/last shown, access timestamp. Longevity = "someone keeps paying", **not** ROAS/sales | Citable. No scrapers (Apify etc.) as load-bearing inputs; no logged-in scraping, fake accounts, or access-control bypass |
| 3. Trend/keyword | **DataForSEO** pay-as-you-go ($50 top-up; Trends ~$0.0012–0.011/task) | Trends/SERP/keyword tasks per candidate; store query + timestamp + raw response | Citable, cents/audit. pytrends internal-only, never cited. Official Google Trends API alpha/invite-only — waitlist, don't pin |
| 4. Supplier quote | **CJ Dropshipping API 2.0** (free core; 1 QPS — cache/queue; token life 180d per current docs **[verify]**) | Product + freight to target country + fees + delivery estimate + MOQ + variant, timestamped, response ID filed. Quote ≠ order; ordering behind spend gate + idempotency + reconciliation | Verdict-grade only with freight included. "AliExpress price $X" without freight = simulated verdict, refuse. AliExpress Affiliate API = sanctioned research signal if approved **[approval/limits unverified]**; DSers/Zendrop/Spocket = client-store tools, quote evidence = captured price+shipping table |
| 5. Economics join | `unit_economics` | Landed cost → contribution, break-even CPA/ROAS, scenario table; unstated tax/duty = evidence gap | Christian approves verdict/price |
| 6. Register | Consulting evidence register + Muse QA | Provenance table per candidate: source, timestamp, query, grade (verified / estimate / assumed) | **Gate: Muse refuses verdict if any load-bearing input is estimate/simulated** |

**Cadence/time:** audit sweep 2–3h agent (parallel lanes), Christian 20 min verdict review. Retainer sweep weekly 1–1.5h. Indicative stack WinningHunter $79 + DataForSEO $10–50 usage + CJ $0 + Shopify $29–79 ≈ **US$120–210/mo** — above Christian's envelope, so this stack is justified only against paid audits/retainers, not bought speculatively. Similarweb free tier manually for big-competitor sizing, labelled estimate. Keepa €49/mo only if Amazon price-history audits become a product **[Amazon MX coverage unverified]**.

---

## F. Incident / kill-switch drill

**Current state (honest):** kill switch #609 + pause-running #592 merged; spend gate #602, ask-before-launch/scale/kill #597, cross-process spend lock #631, profit cap #581. Caveats from PRs: API-server halt blocks new spend only until restart (server-side halt offers no resume); separate orchestrator not stopped; live app has no sign-in so button reports "Not signed in" **[PR states]**; identity not deployed; no proven phone alerting; Render unverified. Live spend impossible today (`live_action_approved()` = False) — drill now, while failure is free.

### F1. Scheduled drill (monthly, and before any #624/live-test decision; 60–90 min)
1. **Tabletop (20 min, Muse facilitates, Christian decides):** scenarios — campaign overspending past cap; duplicate supplier order sent; webhook replay double-counts revenue; token leaked in agent workspace; client ad account policy strike; Render/host down mid-sprint. For each: who pauses what, where, in what order, who tells the client.
2. **Dry-run execution (30 min):** in rehearsal flow (#593): stage proposal → approval step → trigger kill switch → verify: new spend blocked, running (simulated) campaigns paused, unsent pause reported as **failed** not success (#592), drawdown stop persists across restart (#602), second campaign after crash refused (#616), spend lock refuses live if unavailable (#631).
3. **Platform-side check (15 min, Christian):** Ads Manager account spend cap set, daily alert fires to phone, pause path rehearsed in Meta/Google UI (rollback = pause, preserve evidence), CJ order list reconciled vs Shopify paid orders (#622 paid-only, webhook-once).
4. **Record:** drill log — what worked, what was `[unverified]`, defects filed as tickets (Workflow A). **Gate: no live test until drill passes with identity configured and sign-in working.**

### F2. Live incident (when live spend exists)
1. **Stop spend first, diagnose second.** Christian (or pre-authorised human) hits kill switch + pauses in platform UI. Agents never "fix forward" with budget edits.
2. Muse opens incident log: timestamp, campaigns/orders affected, spend at stop, evidence snapshots (platform + store + ledger). Preserve, don't delete.
3. Reconcile: ledger replay vs Shopify orders vs platform spend; supplier orders vs paid orders; refunds/partial refunds vs profit cap (#593/#630).
4. Client communication drafted by Muse, **sent only by Christian**: what happened, money impact, what's paused, next step. No minimising, no invented root cause.
5. Post-mortem within 48h: root cause, guardrail change as PR (Workflow A, cross-reviewed), drill re-run. If cause is agent/tool behaviour (auto-launch left on, write-MCP exposed, credentials in workspace) — that tool loses write access until re-gated.

**Hard rules:** deleting #624 grant file revokes live approval (≤24h window, platform+daily-budget limits, not workspace-bound **[PR states]** — know its limits before relying on it); token leak = rotate immediately + audit agent sessions; Hermes/OpenClaw-class host-execution layers never sit above MarketOS (scout 06c).

---

## G. Weekly ops cadence

**Principle:** automations start read-only/reporting; no auto-approve, no auto-fix-to-main, no auto-spend. Cap cloud-agent/automation billing per run. Christian's total: ~2–3h/week steady state, plus client delivery.

| When | Ritual | Owner | Artifact / gate |
|---|---|---|---|
| Mon 30 min | Week planning: merge queue triage (open drafts, leftover defects), client commitments, one named sellable step for the week | Muse prepares; Christian picks | Ledger updated; **Christian sets priorities** |
| Mon–Tue | Build block: PR lifecycle (A) — Claude/Codex/Cursor in parallel worktrees (Orca trial optional, MIT, with kill criteria; scout 06c) | Author tools + cross-review | PRs; Christian merges in batches |
| Tue 45 min | Research sweep (E) for pipeline/retainer clients; Grok X hypotheses corroborated or dropped | Antigravity + Muse | Evidence register additions |
| Wed 60–90 min | Creative batch (D) for active sprint/retainer; registry + fatigue read on real data only | Cursor/Creatify/Pomelli operator | **Christian approves batch** |
| Thu 45 min | Client/retainer verdict check: contribution reconciliation, kill/iterate/scale proposals vs thresholds, tracking health (CAPI/EMQ/GA4) | Muse + Gemini read-only | **Christian approves + executes any spend change** |
| Fri 30 min | Docs/evidence sync, release notes if merged, leftover-defect sweep, licence/identity/deploy blocker check (no LICENSE, identity undeployed, Render unverified — until they close, they stay on the board) | Codex/Claude (non-author review) | Delta note vs last week |
| Fri 20 min | Retro + numbers: revenue vs COGS (subs 2,000–2,500 MXN, SaaS seats, DataForSEO, ad spend is client's), cap-hits on Claude Pro/AI Pro (upgrade only on measured cap-hits over 2–4 weeks, not vibes), next week's one sellable step | Muse drafts; Christian decides | Retro note; **no subscription/SaaS change without Christian** |
| Monthly | Kill-switch drill (F1); stack cost audit (fee leakage on own subs + client stacks); price re-verification of any SaaS quoted to clients (2026 pricing changed repeatedly — scout 04); Shopify API version calendar check | All | Drill log; cost table |

**Schedules/automations (read-only first):** Codex scheduled tasks — daily PR/CI summary, drift checks; Cursor automations — PR/CI event reports (Bugbot review, no Autofix-to-main **[behaviour unverified]**); Muse — weekly delta/retro draft. Any automation that would write code, message clients, or touch spend needs Christian's explicit approval naming that automation, and author≠reviewer still applies to its output.

---

## Open verifications blocking client promises (carry into every workflow)

#624 grant decision · identity vs real issuer · first supervised live test · LICENSE pick · WinningHunter MCP caps/AI-use terms · CJ live quote vs checkout (MX/US freight, token life, webhook signing, order idempotency) · Meta Advanced Access timeline + GenAI asset-reuse/Spanish video · Pomelli commercial terms/Spanish quality · Creatify MCP commercial limits · Pencil IP rights · Claid ToS · Gemini Google Ads connected-app eligibility on Christian's account **[unverified]** · Render/production deploy proof · phone alerting proof. Until verified: label it, price around it, or refuse the verdict.
