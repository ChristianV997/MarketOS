# MarketOS External Leverage Scout — 2026-12-29

Deep scout of external projects, repositories, products, datasets, and AI tools that already do functions MarketOS is developing, per module/system, with the best pieces to leverage to complete, potentiate, and consolidate MarketOS. Includes Christian's paid AI stack (Codex, Claude, Antigravity/Gemini, Grok, Cursor) as an agent organization, and Hermes/Orca/Clawbot-type orchestration assessment.

**Method:** read-only repo audit anchored to 2026-12-27 assessment + nine parallel research tracks, web-verified 2026-12-29. Pricing/API/licence claims sourced in appendices; unverified items marked there. Nothing in the repo was modified; no code run.

---

## 1. Executive summary — top 10 leverage opportunities

Ranked by capability gain × reliability × integration ease × cost. He already pays for the AI stack — leverage that before buying SaaS.

1. **Use the paid AI stack as the org, with shared constitution.** Canonical root `AGENTS.md`; `CLAUDE.md` as `@AGENTS.md` shim; no `GEMINI.md` (Antigravity combines both); Grok/Cursor read both natively. Skills authored once as `SKILL.md`, deployed to `.claude/skills/`, `.agents/skills/`, `.grok/skills/`. One `.mcp.json` for Claude+Grok, mirrored Antigravity config. Roles: Claude Code lead engineer/reviewer, Codex delegated implementer + cross-reviewer, Cursor/Grok Build interactive/UI + Bugbot, Antigravity Manager parallel research + browser QA, Gemini Google operator, Grok X trend scout, Muse coordinator/QA-evidence gate. Author ≠ reviewer; Christian merges and executes all spend. Cost already sunk (~953 MXN/mo for Claude Pro + AI Pro + Grok Plus core).
2. **Platform-native creative first (free): Meta Advantage+ Creative, TikTok Symphony, Shopify Sidekick, Google Pomelli manually.** Pomelli verified: Google Labs/DeepMind public beta since 28 Oct 2025, free, no public API, ~202 countries incl. Mexico, Photoshoot/brand-agent/video formats. Use manually + emulate its Business DNA workflow; do not scrape/integrate. Don't build models, editors, brand-kit, or generic copywriters.
3. **Official ads MCP servers behind the human-approval gate.** Meta hosted MCP (can write — gate it), Google Ads/Analytics MCP (mostly read — best audit evidence), Google Ads API lowest access friction. Don't build bidding/audience optimization: Advantage+/PMax/Smart+ own it. MarketOS layer = profit-capped allocation between campaigns, kill/iterate/scale verdicts, creative supply, audit evidence.
4. **Audit-ready research stack ~US$120–210/mo:** WinningHunter (only spy tool selling MCP/API for agents; $49–249) + DataForSEO pay-as-you-go trends/SERP + CJ Dropshipping API (only real programmatic supplier, free core) + Shopify. Spy-tool sales figures are discovery only, never audit evidence. Kalodata reportedly forbids feeding data to AI — disqualifying for an agent org until cleared.
5. **Creatify + product-photo APIs for creative production.** Creatify $15–55/mo app (~$0.98/15s avatar video; API $99+/mo client-funded only); Photoroom/Claid $0.02–0.10/image. Pencil $14/mo operator seat, no API. Skip AdCreative.ai, Arcads, Firefly API (enterprise), Jasper/Copy.ai.
6. **GA4 free + Shopify native Meta CAPI free as default evidence stack.** Client-funded only: Birch $99/mo rules, Madgicx $45+, Triple Whale $219+, Stape $17–20. Reject Northbeam/Optmyzr/Smartly at audit scale. MMM libraries data-starved — skip.
7. **Recommend client-paid SaaS, sell agent analysis on exports.** Budget math: 2,000–2,500 MXN/mo ≈ US$100–126 — MarketOS cannot buy the stack. Judge.me $15/mo reviews default; Klaviyo $20–25 email; HubSpot free/Starter CRM; BeProfit/Lifetimely profit; Intelligems test design. Support AI per-resolution ($0.50–2.00) is client's bill. Build agent VOC miner on exports instead of VOC suites.
8. **Pydantic AI inside modules + Postgres idempotent jobs; Temporal at first paid sprint.** No crew framework as kernel (conflicts fail-closed). LangGraph library-only if checkpointed graph proven. Langfuse MIT-core observability free tier now.
9. **Buy the identity issuer, keep the verifier.** Clerk (free 50k, Pro $25) or WorkOS AuthKit (free 1M MAU). Billing: Stripe MX direct + Billing 0.7%; **Lemon Squeezy shuts down 2027-03-31 — do not build**; Polar MoR only for global digital. Deploy: Vercel Pro frontend + Railway backend/worker/Postgres.
10. **Orca as local dev cockpit trial; Hermes/OpenClaw never above MarketOS.** Orca (Stably AI, MIT) runs Claude Code/Codex/Grok in parallel worktrees — fits human-merges. Hermes Agent/OpenClaw default host execution, prompt injection out-of-scope, hundreds of advisories — inverse of fail-closed. Muse subagents stay coordinator; runtime stays repo-native.

**Licence decision is now blocking leverage:** MarketOS has no LICENSE (all rights reserved). Recommended hybrid: proprietary evidence kernel + Apache-2.0 open surfaces, or Apache-2.0 whole repo. Never vendor AGPL/SSPL/ELv2/`ee/` code (Metabase, Twenty, Inngest server, LangGraph server, ComfyUI GPL internal-only) into closed MarketOS. MIT/Apache/BSD pieces (Medusa, Saleor, Chatwoot core, diffusers, PostHog core) are licence-clean but mostly still not worth merging — run beside, not inside.

## 2. MarketOS current state (brief)

46 PRs merged since 2026-12-27, 5 open (all draft), 0 issues. #581 profit-capped launch merged, kill switch #609+#592, ask-before-launch/scale/kill #597, spend gate #602, cross-process spend lock #631. **Live spend still impossible by construction:** `live_action_approved()` hard-returns False; unlock #624 operator grant is draft/on hold for owner confirmation — single decision gating live test. 8 service modules, 6 `ready_for_client_service`, ecommerce operator `needs_live_data`, sales automation simulation-only. Adapters Meta/TikTok/Shopify/CJ real transport dry-run live-untested; Google keyword + Meta Ad Library contract-only. Identity implemented not deployed; no live verification anywhere; Render unverified. Ranked gaps: live market data feeds, live transport proof, messaging/CRM, creative production, attribution, IdP/billing, ops ceiling, distribution, licence, proof assets. Do NOT buy replacements for: economics math, profit-capped guardrails, evidence discipline — that's the moat. Full audit Appendix A.

## 3. Per-module external landscape

Detailed verified candidates, pricing, APIs, licences, routes per module are in Appendices B–G. Headlines:
- **Creative (B):** platform-native free layer → Creatify/photo APIs → emulate Pomelli/Pencil → OSS later (diffusers Apache-2.0 shipped, ComfyUI GPL internal).
- **Product/supplier/store (C):** WinningHunter/FastMoss MCP, DataForSEO, CJ API, stay Shopify, Medusa escape hatch only. Official ad-library APIs EU-centric; no scrapers as evidence.
- **Ads/analytics/SEO (D):** Advantage+/PMax/Smart+ own optimization; official MCPs gated; 100–200 MXN/day test proves plumbing only, not ROAS (learning thresholds spelled out).
- **Customer/sales/economics (E):** per-resolution support AI client-paid; Judge.me/Klaviyo/HubSpot defaults; cold outreach deliverability risk controls; Gumroad first digital product; Lemon Squeezy dead end.
- **Orchestration/infra/OSS (F):** Pydantic AI, Temporal later, Clerk/WorkOS, Stripe MX, Railway, Langfuse; no OSS merge; licence hybrid.
- **AI stack org (G–I):** Codex/Cursor (Cursor renamed Grok Build 30 Nov 2026; legacy Pro continues, switching permanent — don't switch casually), Claude/Antigravity/Grok roles, Hermes/Orca/OpenClaw verdicts. Gemini CLI stopped serving AI Pro June 2026 — build on Antigravity CLI. Grok hooks fail open unless `failClosed` — set it.

## 4. Integration roadmap

**Quick wins (days, ~$0):** AGENTS.md constitution + skills/MCP sharing across stack; Pomelli manual brand/photoshoot workflow for luxury client #1; Meta Advantage+ Creative + Symphony in sprint playbook; GA4+CAPI evidence checklist in audits; Google Ads MCP read-only evidence pulls; Orca trial with kill criteria; licence decision (hybrid Apache-2.0 surfaces).
**Medium (weeks, ~US$120–210/mo):** WinningHunter + DataForSEO + CJ API live quote test; Creatify + Photoroom/Claid creative pipeline with provenance/disclosure registry; Pydantic AI typed evidence outputs in 2 modules; Langfuse tracing; Clerk/WorkOS issuer wiring to existing RS256 verifier; Railway backend deploy (exit Render $0-limit trap); supervised Meta live test properly sized (budget ≈ CPA×50/7/day) after #624 decision.
**Strategic (months):** Temporal durable sprint workflows; Meta Advanced Access app review for client accounts; TikTok Upgraded Smart+ only (legacy ends 1 Jan 2027); read-only MarketOS MCP server as distribution surface; Stripe Billing retainers; Medusa escape hatch only if Shopify dependency bites.
**Stop building:** bidding engines, scrapers, estimated-sales engine, creative models/editors, helpdesk, review widgets, email sending/warmup, sequencer, checkout/MoR, LMS, price-testing engine, attribution pixel, profit-dashboard clone, OSS commerce fork, crew-framework kernel.
**Keep proprietary:** evidence kernel (refuse simulated verdicts), profit-capped guardrails/kill switch, kill/iterate/scale verdict logic, audit methodology, creative-to-ROAS feedback registry.

## 5. Risks

Licence (no LICENSE; AGPL/GPL vendoring traps; model-weight licences separate), ToS (ad-library/AliExpress scraping bans, Kalodata AI clause, cold-email spam ceilings, Meta app review), platform dependence (Shopify/Meta/Google/TikTok policy + Advantage+ black box, Cursor→Grok Build plan permanence, Lemon Squeezy shutdown, Jules shutdown 31 Dec 2026), data sharing (client credentials never in agent configs; partner access only; Hermes/OpenClaw host-execution + injection), cost creep (stack already ~2,000–2,500 MXN/mo; every SaaS above must be client-funded or replace a subscription; audit 7,500–25,000 MXN cannot carry Triple Whale/Northbeam-class tools), merge-velocity leftover defects, contract-without-transport overselling.

## 6. Sources

All sources with URLs and access date 2026-12-29 are in Appendices A–I below (section files in `workspace/marketos-scout-sections/`).

---
# Appendices — full scout sections



---

# MarketOS repo state — external-leverage scout section 00

**Repo:** github.com/ChristianV997/MarketOS · **Main:** `9f7749b` (merge of #631, 2026-12-28T22:33Z) · **Inspected:** 2026-12-30T02:45Z (29 Dec 20:45 CST) · **Baseline:** `marketos-org-readiness-assessment-2026-12-27.md` (main `24ca3c9`, inspected 2026-12-28T04:18Z; 8 open PRs, all draft; 0 open issues).
**Method:** read-only GitHub inspection (PR/issue/commit lists, PR bodies, check runs, file/dir contents). **Nothing modified, no code or tests run.**
**Evidence labels:** `[code read]` = read in current main · `[PR states]` = PR body claim, not independently verified · `[hosted checks]` = GitHub check conclusions · `[doc read]` = repo doc claim · `[unverified]` = cannot be settled read-only.

**Headline:** In the ~18h after the baseline, **46 PRs merged** and the repo crossed from "guardrails described" to "a supervised first dropship test is rehearsable in code" — profit-capped launch policy (#581), Meta campaign creation/stop-loss fixes (#592), rehearsal flow (#593), kill-switch UI + pause-running-campaigns (#609/#592), spend gate on direct launches (#602), ask-before-launch/scale/kill (#597), cross-process spend lock (#631). **But live spend is still impossible by construction:** `live_action_approved()` in `backend/risk/gate.py` hard-returns `False` `[code read]`, and the only proposed way to change that — operator grant file #624 — sits open, draft, explicitly "on hold for owner confirmation" `[PR states]`. No live account (Meta, Shopify, CJ, identity issuer) has been verified against reality; several PR bodies say so themselves. The gap vs mature external tools is therefore not analysis logic — it is live data, live transport proof, deployment, and distribution surfaces (CRM, messaging, creative production, attribution) that MarketOS deliberately stubs or refuses.

---

## 1. Delta since 2026-12-27 assessment

### Counts `[PR states / lists verified]`
- **Merged since baseline: 46.** Baseline's 8 open drafts all resolved: #581, #584, #585, #586, #587, #589, #590 merged; **#522 (Browser Use worker) closed unmerged** 2026-12-28T21:57Z, still security-blocked (186 pip-audit findings, "do not merge or deploy") — the worker path is now parked, not pending.
- **45 new PRs created** (#591–#635): 39 merged, 1 closed unmerged (**#614**, superseded by #623 same title), **5 open, all draft**: #624 live-spend grant (on hold), #632 consulting proposal review/export, #633 replay-store row cap, #634 workspace-settings/publish binding, #635 unstated tax/duty as missing.
- **Open issues: 0** (verified). Work remains PR-tracked.
- **No commits since 2026-12-28T22:33Z** — merge train paused ~28h at inspection (vs ~114 merges in the prior ~2 days). `[inference]` a deliberate pause or owner-confirmation wait (#624), not a stall signal by itself.
- **Hosted checks on #631:** 20 runs — CodeQL, Semgrep, semgrep-policy, test, build (22.x/24.x), container-smoke, stack-boot, dependency-audit, Scan, agentic-quality-gate success; Mergify neutral; **Codacy Security Scan cancelled again** `[hosted checks]`. PR-body local suite claims now ~17,500–17,673 passed `[PR states, unverified]`.

### Notable merges, grouped
**Spend safety / dropship launch path (the big move):**
- **#581 profit-capped launch — MERGED** 2026-12-28T08:36Z. Spend counted once (cursor increments, placeholder spend never logged); only top fully-validated product launches, one trial at a time, daily cap `max($10, 15% of realised net profit)` counting committed budgets of running campaigns; margin-aware pause rules; CJ orders carry required fields. New `backend/dropship/launch_policy.py`, `performance.py`, `backend/risk/profit_budget.py` `[PR states; gate.py code read confirms cap wiring]`. Live launches still need `live_action_approved`, which stays off; budget boosts `review_required`, never actuated.
- **#592 Meta creation + stop-losses — MERGED.** Campaigns created via ad account (still PAUSED), unsent pause reported as failed, stop-loss in every phase, kill switch pauses running dropship campaigns. Body is explicit: **"Nothing was tried against real Meta"**; pixel/Page gaps noted then, partly addressed by #627 (sends Facebook Page + Meta pixel with live ads, loads pixel on product page) `[PR states]`.
- **#593 first supervised test rehearsable — MERGED.** Dry-run stages a proposal, approval step, `POST /api/dropship/proposals`, partial refunds off profit behind cap, $10 cap covers every ad launch. "Test day still cannot spend: there is no live-approval step" `[PR states]`.
- **#609 kill switch on Risk page — MERGED** (this is the kill-switch PR; **#612 is not** — see below). One-press "Stop new spend", confirm to resume, server-side halt offers no resume. Caveats stated in PR: blocks new spend in API server only until restart; already-running campaigns keep spending (later changed by #592); separate orchestrator not stopped; live app has no sign-in so button reports "Not signed in" `[PR states]`.
- **#597** ask before launching/scaling/killing a campaign; **#602** direct ad launches behind spend gate, drawdown stop persists across restarts; **#616** no second campaign after restart/crash mid-launch; **#631** cross-process file lock so only one process spends under daily cap, live refused if lock unavailable `[PR states; gate.py code read]`.
- **#612 — MERGED, but it is frontend honesty, not kill switch:** WebSocket cross-workspace leak fix, removes silent demo-fixture fallback in Service Delivery Workbench ("No demo data was substituted"), session-switch resets, honest query-failure notices `[PR states]`.

**Commerce correctness (baseline #588 leftover defects largely addressed):**
- #591 paid orders not lost/cancelled by mistake/sent twice; #622 supplier order only for paid Shopify orders, each webhook accepted once; #628 multi-item Shopify orders held, cancelled/refunded reversed; #630 partly-refunded orders kept, early refunds counted, tax not counted as profit `[PR states]`. This closes most of #588's 5 known defects on paper; the dry-run-flag re-send path is mitigated by #622's paid-only + webhook-once, but no live order has tested any of it `[unverified]`.

**Evidence honesty:**
- #600 count each result once, mock data can't pass as real; #601 generated listings/ads can't invent sales/review/discount claims; #610 blocked/unverified reports don't read as ready; #615 undated/fixture evidence can't read as current/top-grade `[PR states]`. Extends #578's no-verdict-on-simulated-data rule.

**Identity/workspace:**
- #623 operator required for discovery, webhook signatures checked on raw bytes; #634 (open draft) would stop workspace settings/publish requests choosing the workspace `[PR states]`. Identity itself unchanged: implemented, not deployed (see §3).

**Frontend:** #617–#620, #625 Stitch command-center/CRM/services UI consolidation, session isolation; #594/#595/#608/#611/#613 reload/error/route-loading fixes `[PR states]`. Large UI surface now exists; its data is only as live as the API behind it.

**Infra/CI:** #586/#606/#607 compose stack persistence + CI stack-boot check; #603 tests off network; #621 packages held to tested patch series; #589/#626/#629 event/replay durability `[PR states; stack-boot hosted check success]`.

### Open drafts that matter for leverage decisions
- **#624 operator grant file for live ad spend — the single decision that unlocks live testing.** `/etc/marketos/live_grant.json` (app must not be able to write it) would approve Meta/TikTok writes within platform+daily-budget limits for ≤24h; deleting revokes. Limits stated: time window not single-use, not workspace-bound, per-write cap (cross-launch only where `check_spend` is called), weak writability check on Windows outside container `[PR states]`.
- **#632** proposal approve/reject/export with research findings + stated fee (operator may approve own draft; screened for secrets/other-workspace IDs, not personal data) `[PR states]`.
- **#635** unstated tax/duty → missing evidence gap instead of zero (research no longer `ready` until stated) `[PR states]`.

---

## 2. Module inventory

Readiness labels are the repo's own (`services/status.py`, 7 labels: `ready_for_dry_run`, `ready_for_internal_use`, `ready_for_client_service`, `needs_live_data`, `needs_credentials`, `future_saas`, `future_dao`) `[code read]`. Note the label logic: `commercial_status()` returns `ready_for_client_service` by default unless credentials/live-data flags say otherwise — it asserts "logic is real", **not** "proven with a client" `[code read]`. `docs/SERVICE_MODULES.md` is the master reference but its SaaS section predates #570 identity (still says "no login anywhere") `[doc read]`.

### 2a. `services/` — the 8 sellable modules
All 8 have CLI (`marketos/cli.py`), API (`api/routes/services.py`), markdown report persistence (`services/reporting/`), workspace-scoped envelopes `[doc read]`.

| Module | Purpose | Repo label | Real vs contract/simulated | External deps already wired | Gap an external tool could fill |
|---|---|---|---|---|---|
| `product_research` | Product/category opportunity audit: demand, saturation, supplier, landed cost, pricing, provenance table | `ready_for_client_service`, drops to `needs_live_data`/`no_live_data` verdict when inputs simulated (#578) `[doc+code read]` | Deterministic pipeline real; **inputs simulated by default** (`SUPPLIERS_DRY_RUN`, `ADLIB_DRY_RUN` defaults) and verdict withheld in that case | Supplier clients + ad-intelligence adapters exist behind dry-run flags; evidence import path (#582) | **Live demand/competitor data**: Meta Ad Library (no live transport, Mexico commercial ads not documented — `docs/META_AD_LIBRARY_EVIDENCE.md`), TikTok/Amazon/MercadoLibre trend feeds, keyword volume (Google adapter has no live socket). Biggest leverage gap in the whole repo |
| `unit_economics` | Margin, break-even CAC/ROAS, scenarios, verdict; ledger-derived variant | `ready_for_client_service` ("pure math") `[code read]` | Real deterministic math over supplied inputs; kernel in `backend/economics/kernel.py` | `backend/ledger` replay for spend/revenue derivation | Real cost inputs: live supplier quotes, shipping/tax/duty rates (#635), payment-fee schedules. Math needs no external tool; **input data does** |
| `ecommerce_operator` | Launch guard, contribution-profit reconciliation (ground truth, not platform self-report), kill/scale decisions | Readiness `ready_for_client_service`; contribution/decision `needs_live_data` `[doc read]` | Decision logic real; trustworthy only with real spend/order numbers fed in | Ledger-derived variant; Shopify order/webhook handling (#622/#628/#630) code-real, live-untested | **Attribution + store data pipelines**: Shopify/Woo order sync proof, Meta/TikTok spend pull proof, post-purchase survey/attribution (Triple Whale-class), returns data |
| `creative_growth` | Angles, hook×angle matrix, UGC briefs, calendar gaps, fatigue analysis, next batch | `ready_for_client_service` `[doc read]` | Plan generation real (keyword classifier over discovery signals, rotation pool); **produces briefs, not assets** | Claim-safety check (`#601` anti-invented-claims) | **Creative production**: image/video generation, UGC creator sourcing/marketplaces, creative analytics on live ads (fatigue needs real performance data) |
| `customer_intelligence` | ICP, segments, lead/publicity strategy, 7 vertical playbooks (incl. luxury_products, clinic_wellness) | `ready_for_client_service` `[doc read]` | Playbooks real; ICP priors from offline public datasets (Amazon Reviews 2023 / Olist) "when populated" — population state `[unverified]` | None live | **Audience/market data**: live ICP research, lead databases/enrichment, social listening, CRM to execute the playbook |
| `sales_automation` | Lead qualification (deterministic keyword/regex, no LLM), FAQ from supplied context, handoff scoring, follow-ups | `ready_for_internal_use` — explicitly not sellable `[doc read]` | **Simulation-only qualification**; optional gated Chatwoot path stages human-review draft, never autonomous message | Chatwoot adapter (`backend/integrations/chatwoot.py`), credential-gated | **The whole messaging layer**: WhatsApp Business API / Messenger / Instagram DM automation, LLM conversation, CRM (Twenty adapter deliberately deferred, AGPL), appointment booking. Widest gap of any module |
| `digital_products` | Offer/funnel/content plan for 10 product types + labelled validation estimate | `ready_for_client_service` `[doc read]` | Planning logic real; validation estimate is a model, labelled as such | Reuses creative_growth angles | **Delivery infrastructure**: course/ebook hosting, checkout, email funnel (none built; profit-stack advisor only recommends) |
| `profit_stack_advisor` | Cheapest-sufficient stack recommendation (Woo vs Shopify vs Medusa; Stripe MX vs Mercado Pago MX) with cost-governance rules | `ready_for_client_service` `[code+doc read]` | Real rule engine over `backend/providers`, `backend/costs`, `backend/stack_planner`; provider price data freshness `[unverified]` | Provider ports/adapters: Chatwoot, PostHog, Mautic, Activepieces, Hostinger `[doc read]` | Live pricing/fee data feeds; actual provisioning (it recommends, doesn't deploy) |

### 2b. Consulting stack (`services/`, beyond the 8)
`consulting_offers`, `consulting_engagement`, `consulting_economics`, `consulting_evidence_register`, `consulting_delivery`, `consulting_portfolio`, `consulting_proposal_draft`, plus `market_research`, `market_research_evidence`, `supplier_logistics_research`, `geographic_opportunity`, `opportunity_discovery`, `validation_experiments`, `research_query_plan`, `category_mapping`, `reporting` `[dir read]`. Chain as of #582/#632: signed-in operator → verified workspace → stored evidence → opportunity review → supplier economics → client-safe view → proposal draft (`requires_review`; #632 adds approve/export, still draft) `[PR states]`. Real spine, but evidence arrives **by import** — live research collection is blocked (no approved provider/transport) `[PR states]`. External fill: research/data providers feeding the evidence register; CRM/pipeline + invoicing for engagement management; e-signature/proposal delivery.

### 2c. Adapters / integrations
`backend/integrations/`: `meta_ads_client`, `tiktok_ads`, `shopify_client`, `woocommerce/`, `medusa`, `stripe_mx`, `mercado_pago_mx`, `chatwoot`, `mautic`, `postiz(+client)`, `n8n`, `activepieces`, `hostinger`, `supabase_client`, `posthog_backend`, `adobe_ajo`, `affiliate_networks`, `browser_use_worker`; `backend/adapters/`: trend adapters (TikTok organic, YouTube, Reddit, Amazon bestsellers, MercadoLibre, Alibaba) + `research/`; `backend/validation/suppliers.py`: CJ, Zendrop, Spocket, Printful, AutoDS `[dir read]`.

| Adapter | State | Evidence |
|---|---|---|
| Meta Ads (`meta_ads_client.py`) | Real SDK transport (`facebook-business`), dry-run unless `META_DRY_RUN=false` + credentials; creates PAUSED; page/pixel wiring #627; **never run against real Meta** | `[code read]` + #592 `[PR states]` |
| TikTok Ads (`tiktok_ads.py`) | Real official SDK transport, `TIKTOK_DRY_RUN=true` default; field-name live-path fixes made blind | `[code read]` |
| Shopify (`shopify_client.py` + commerce webhooks) | Thin client (API 2023-10, orders read); order/webhook/refund handling heavily hardened #591/#622/#628/#630; live-untested | `[code read]`, `[PR states]` |
| Suppliers incl. CJ (`suppliers.py`) | 5 clients, dry-run mock quotes by default; separate orders dry-run flag; CJ createOrderV2 payload incl. required fields, sandbox unless disabled; quoting ≠ ordering | `[code read]` |
| Google Ads keyword demand | **Contract only**: `DisabledLiveTransport`, no socket, NO-GO decision for Mexico live read, zero observations when blocked | `[doc read]` `docs/GOOGLE_ADS_KEYWORD_DEMAND.md` |
| Meta Ad Library evidence | **Offline contract/fixture only**, dry-run bridge, live transport not implemented; Mexico commercial scope undocumented | `[doc read]` |
| Stripe MX / Mercado Pago MX | Adapters exist; partial-refund-before-order handling #630; live state `[unverified]` | `[dir read]`, `[PR states]` |
| Chatwoot / Mautic / Postiz / n8n / Activepieces / Hostinger / PostHog | Provider ports+adapters per profit-stack Phase 2; credential-gated, live state `[unverified]` | `[doc read]` |
| Browser Use worker | **Parked**: #522 closed unmerged, 186 audit findings; non-dry-run refused | `[PR states]` |
| Trend adapters (TikTok/YouTube/Reddit/Amazon/MercadoLibre/Alibaba) | Exist; live data quality/freshness `[unverified]`, ToS posture is the risk | `[dir read]` |

Pattern: **transport code is increasingly real; credentials + live proof are what's missing.** The exceptions (Google keyword, Ad Library) are contract-only by explicit decision.

### 2d. Kernel / guardrails
- **Economics kernel** `backend/economics/kernel.py` (+ `ltv.py`, `supplier_feedback.py`): deterministic unit-economics; #635 would make unstated tax/duty an evidence gap `[dir read, PR states]`.
- **Risk gate** `backend/risk/gate.py` + `profit_budget.py` + `core/risk/global_risk_engine`: kill switch, daily cap, drawdown, profit-based cap `max($10, 15% realised profit)`, committed-budget counting, cross-process spend lock (#631), `live_action_approved()` hard-`False` `[code read]`. This is genuinely ahead of most external tools — mature ad platforms give budget caps, not profit-linked caps with fail-closed approval.
- **Decision/optimization** `backend/decision/`, `backend/optimization/`, `backend/dropship/` (launch policy, performance): allocator, kill/scale, one-trial-at-a-time; budget increases review-required, never actuated `[PR states]`.
- **Evidence discipline**: provenance tables, simulated-input labelling, no-verdict rule (#578), fixture/undated evidence demotion (#615), anti-invented-claims (#601), export screening. Also ahead of typical external tools.
- **Ledger/events/replay** `backend/ledger/`, `backend/events/`: contribution reconciliation from replayed commerce events; durability hardening ongoing (#589/#626/#629/#633) `[PR states]`.
- Gaps external tools fill here: none for logic; **observability/alerting in production** (error tracking, uptime, spend anomaly alerts to phone) and **managed Postgres/queue** instead of JSON state files + file locks (state-file architecture is the scaling ceiling: #633 notes a second process sharing one replay file still loses events `[PR states]`).

### 2e. Identity / workspace
`backend/identity/` (principal, roles, workspaces, operator_gates, repository, migrations) + `backend/workspaces/` (isolation, credential_scope, live_mode_checklist) `[dir read]`. RS256 verification vs local JWKS file (Clerk-shaped verifier), PostgreSQL workspaces, membership checked per request, routes gated/bound (#570/#575/#579/#580/#623) `[doc+PR states]`. **Not deployed, never run against a real issuer**; unconfigured → protected routes 503; no session revocation list `[doc read]`. External fill is obvious: a managed IdP (Clerk/Auth0/Supabase Auth — verifier already Clerk-shaped) + managed Postgres, instead of self-hosting JWKS files and migrations. Billing/multi-tenant onboarding: not built (`future_saas`) `[doc read]`.

---

## 3. Licence, identity/auth, live verification, deploy

- **Licence: none.** No `LICENSE`/`LICENCE` in root listing (only `THIRD_PARTY_NOTICES.md`, `docs/oss/LICENSE_MANIFEST.yml`) `[dir read, verified]`. Unchanged since November. Blocks sharing code with clients/partners and any open-source leverage play; MIT vs Apache-2.0 pick still Christian's.
- **Identity/auth:** implemented in code, **off until configured** (4 settings: issuer, authorized parties, JWKS file, `DATABASE_URL`), tested only with generated keys on throwaway Postgres `[doc read]`. Consequence: any live deployment today either has no operator identity (protected routes 503) or an unproven one. #634 (draft) closes remaining workspace-selection seams `[PR states]`.
- **Live-account verification: none, anywhere.** Meta: "Nothing was tried against real Meta" (#592). Dropship rehearsal: made-up data (#593). Identity: never real issuer. Google keyword + Ad Library: no live transport by design. Shopify/CJ/Stripe: code + fakes/fixtures, dry-run/sandbox defaults `[code/PR/doc read]`. First supervised live test is now *rehearsable* but still needs #624 grant decision + credentials + identity configured.
- **Deploy state:** `deploy/render/render.yaml` unchanged in substance — single Python service, MVP mode, public commerce off `[code read]`. **No Render success evidence in repo** `[unverified]` (failure notices through 27 Dec per memory; build-pipeline minutes warning). Positive evidence elsewhere: Vercel preview deploys pass `[hosted checks]`, compose stack boots in CI (#606, stack-boot check success on #631) `[hosted checks]`. So: containerized stack is CI-proven; no production deployment is proven.

---

## 4. Gap list ranked — where MarketOS is weakest vs mature external tools

1. **Live market/competitor data (research inputs).** Product research withholds verdicts without live supplier + ad evidence, and neither feed is live: Ad Library has no transport and weak Mexico scope, Google keyword is contract-only, trend adapters unverified. Mature tools (ad-spy, keyword, marketplace-data providers) sell exactly this. **Highest external leverage: a data provider/API feeding the evidence register.**
2. **Live transport proof (Meta/TikTok/Shopify/CJ).** Code is written and hardened blind; zero real-account runs. External leverage is not a tool but credentials + the #624 grant + one supervised test; until then every integration claim is `[unverified]`.
3. **Sales/messaging/CRM.** Qualification is a regex simulation; no WhatsApp/Messenger/DM automation, no CRM (Twenty deferred), no booking. Mature tools (WhatsApp BSPs, Chatwoot itself, GoHighLevel-class) are years ahead; MarketOS should integrate, not build.
4. **Creative production.** Briefs and matrices yes; assets no. Image/video generation + UGC marketplaces + creative-performance analytics are mature external categories that plug straight into `creative_growth` output.
5. **Attribution & store analytics.** Contribution reconciliation logic is strong, but it starves without proven order/spend pipelines and has no post-purchase/attribution layer vs Triple Whale-class tools.
6. **Identity, billing, multi-tenancy (SaaS shell).** Self-built verifier undeployed; no billing/onboarding. Managed IdP + Stripe billing + managed Postgres close this faster than building.
7. **Production operations.** JSON state files, file locks, single-process assumptions (#633), Render unverified, Codacy cancelled, no proven alerting. Managed hosting/observability (or fixing Render) beats more code.
8. **Distribution surfaces.** No email/SMS marketing engine (Mautic adapter only), no social publishing proof (Postiz adapter only), no SEO/content pipeline — all mature external categories; `digital_products`/`customer_intelligence` currently plan what they cannot execute.
9. **Licence/legal readiness.** No LICENSE; Postiz/Twenty legal deferrals already noted in-repo. Cheap to fix, blocks partnerships/open-source leverage until fixed.
10. **Proof assets.** No client, case study, or live result to sell against — external tools can't fix this; the luxury-brand pilot + first supervised test can.

**Where MarketOS is *not* weak** (don't buy replacements): unit-economics/contribution math, profit-capped spend guardrails with fail-closed approval, evidence/provenance discipline, consulting proposal chain, kill/scale decision logic. External leverage should feed these, not substitute them.

**Next assessment trigger:** #624 grant decision/merge, identity configured against a real issuer, first supervised live test, LICENSE landing, or a live data provider wired into the evidence register — whichever first.

*Sources: PR lists open/closed + bodies #522/#581/#592/#593/#609/#612/#614/#624/#631/#632–#635, check runs #631, issue list (0 open), commit list (main `9f7749b`), root/services/backend/integrations/adapters/identity/risk/dropship/commerce dir listings, `services/status.py`, `backend/risk/gate.py`, `backend/integrations/meta_ads_client.py`/`tiktok_ads.py`/`shopify_client.py`, `backend/validation/suppliers.py`, `docs/SERVICE_MODULES.md`, `docs/IDENTITY_DEPLOYMENT.md`, `docs/GOOGLE_ADS_KEYWORD_DEMAND.md`, `docs/META_AD_LIBRARY_EVIDENCE.md`, `deploy/render/render.yaml`, both 2026-12-26/27 baselines. Unverified: Render status, all live adapter behavior, dataset-prior population, PR-body test counts. Read-only; nothing modified, no code run.*


---

# 01 — Creative Growth Scout for MarketOS

**Access date:** 2026-12-29  
**Context:** MarketOS = autonomous dropshipping/ecommerce decision engine; creative-growth + listing generation modules; fail-closed evidence architecture; human approves spend. Budget context ~2,000–2,500 MXN/month AI subscriptions total; audits sell 7,500–25,000 MXN.  
**Method / honesty note:** Web search + secondary page reads checked Dec 2026 (many sources themselves checked vendor pages Nov–Dec 2026). No hands-on account testing, no live checkout. Prices are USD list unless stated; promos expire. Where vendor does not publish price/API, marked **unverified / not published** — do not budget on third-party estimates. FX conversion not asserted; judge USD tiers against the MXN envelope qualitatively ($14–55/mo = one slot; $99+/mo = likely blows the whole envelope; $249+/mo = audit-funded only).

## Executive take

Creative generation is now a commodity given away free inside the ad platforms and Shopify, and sold cheap ($10–55/mo) by specialists. MarketOS should **not** build image/video/avatar models, a Canva clone, a brand-kit designer, or a copywriter. Its defensible layer is what none of these provide: **evidence-gated creative briefs** (product truth, supplier/unit-economics constraints, claims allowed/forbidden), **human-approval workflow**, **cross-channel asset registry with provenance/disclosure**, and **creative-to-ROAS feedback** (which hook/angle/format actually sold, per product). Generate via platform-native free tools first, one cheap specialist API second, OSS only as an internal pipeline — never as a client-facing dependency without GPU/licence review.

---

## Top candidates in detail

### 1. Google Pomelli (Google Labs) — EMULATE + USE MANUALLY, do not integrate

- **What:** AI marketing tool from Google Labs + DeepMind for SMBs. Enter website → builds “Business DNA” (tone, fonts, colours, imagery) → campaign ideas → editable on-brand social/ad creatives. Added: Photoshoot (Feb 2026, product photo → studio/lifestyle via Nano Banana), Pomelli Agent / brand books / website creation (May 2026, reported), promo videos / highlight reels / motion images from photos/clips (7 Dec 2026). Can send assets to Google Ads / professional Instagram / Drive (reported).
- **Verified status Dec 2026:** Public beta / “early experiment” since 28 Oct 2025 (US, Canada, Australia, NZ). Expanded >170 countries Mar 2026; EU/UK/Iceland/Liechtenstein/Norway/Switzerland 21 Apr 2026; ~202 countries/territories counted Oct–Dec 2026, **including Mexico** (listed Oct 2026). English only, 18+, Google account (personal Gmail always works; Workspace may need admin). Sites blocking bots/captchas may fail crawl.
- **Pricing:** **Free, no paid plan published.** Cap “several hundred image and video generations” (exact number/period not published; may change).
- **API:** **No public API found** on official pages checked Dec 2026. No Zapier/Make listing found. Standalone web app.
- **Licence:** Proprietary SaaS experiment; output/commercial terms not verified here — check Pomelli terms before client use. Google warns AI may alter product colours/logos/textures.
- **Capability vs building:** Beats anything MarketOS would build for brand extraction + on-brand variants, for free. But English-only copy is a real limit for Spanish/MX clients, and no API = no automation, no evidence gate, no audit trail.
- **Integration route:** **Emulate** the workflow (Business DNA → campaign ideas → variants) inside MarketOS using its own LLM/image APIs; **use manually** as a free operator tool for audits/demos (Christian/operator runs Pomelli, exports, MarketOS ingests assets with provenance). Do not scrape/automate the UI — ToS/lock-in risk, experiment can be retired/merged.
- **Reliability/maturity:** Low-medium: actively shipped through Dec 2026, but Labs experiments change/close without paid-product notice.
- **Lock-in/ToS:** High if workflow depends on it; low if only exported files are ingested.
- **Cost vs budget:** $0 — perfect for audits. Hidden cost: operator time, English-only rework.
- **Human-approval fit:** Good manually (human sees every asset); bad programmatically (no gate hooks).
- **Verdict:** **Adopt as manual free tool + emulate pattern. Skip integration.**

### 2. Meta Advantage+ Creative / Ads Creative Studio — ADOPT (platform-native baseline)

- **What:** Generative creative inside Ads Manager: background generation, image expansion to placements, text/headline generation, music, and (GA 6 Oct 2026, Advertising Week NY) video generation from static images (multi-clip, animation, text overlay, music). Ads Creative Studio workspace for hooks/variations rolling out. Creative testing 2–5 versions.
- **Status/pricing:** Included with ad spend, **no separate fee**. Suggested start ≥$5 over six days (Meta). Daily budget may overspend up to 75% in a day, evening out weekly — relevant to guardrails.
- **API:** Marketing API exists for campaigns (v26.0 Jul 2026 reported); **generative-creative controls via API unverified here** — do not assume every enhancement is API-toggleable. Verify in Meta docs before promising automation.
- **Limits:** Starts from uploaded assets; cannot invent a consistent presenter/script; generated assets reportedly must stay on Meta platforms under Meta GenAI terms (no reuse on TikTok/website — verify current terms); video generation language/vertical restrictions reported (EN/FR/DE/IT/KO/JA/ZH; finance/pharma/health/special categories may be excluded — Spanish notably absent from that list, unverified for MX accounts); AI-content disclosure required (rule reported effective Mar 2026); opt-outs remembered since Mar 2026.
- **Capability vs building:** Free and distribution-native; MarketOS cannot beat its placement optimisation. It cannot do product truth, claims control, or cross-channel reuse.
- **Integration route:** **Integrate via Marketing API for campaign structure only; treat enhancements as operator-reviewed settings**, with MarketOS recording which enhancements were on/off per ad (evidence). Default recommendation in audits: test Advantage+ creative ON vs controlled creative, human approves.
- **Reliability:** High (core Meta product), but controls/placements change without notice (reported Aug 2026).
- **Lock-in/ToS:** High asset lock-in; disclosure + category restrictions.
- **Cost:** $0 + ad spend. Best ROI in cluster.
- **Guardrail fit:** Mixed — automation wants to spend/vary; MarketOS must keep budget caps, opt-out defaults for regulated claims, and human approval before launch. Never let “free creative” justify unapproved spend.
- **Verdict:** **Adopt as default Meta creative layer; do not rebuild.**

### 3. TikTok Symphony Creative Studio — ADOPT if/when TikTok spend exists, else SKIP

- **What:** TikTok’s AI creative suite: image generation, avatar videos, translate/dub, video editor (free, no credits); AI video generation + Symphony Agent (prompt → brief/storyboard/video) on weekly credits, 1 credit/second, refresh Mon 00:00 UTC, no rollover. Seedance video models added 2026 (Seedance 2.5 reported Aug 2026).
- **Status/pricing:** Studio **free for all advertisers** with TikTok for Business account. Credit allowance set by linked Ads Manager spend — **amounts not published**. Seedance requires **$5,000 USD ad spend in prior 30 days** OR BytePlus tokens (from 9 Nov 2026, outside North America; not sold US/Canada; token price not published — Mexico eligibility **unverified**).
- **API:** No public Symphony generation API verified here. TikTok Marketing API is separate (campaigns, not Symphony generation — unverified in this scout).
- **Capability vs building:** Native UGC/avatar/dubbing at $0 beats building; but the good video model is gated behind spend Christian does not yet have.
- **Integration route:** Manual/operator use inside TikTok; MarketOS supplies brief/script/claims and ingests performance. No API dependency.
- **Reliability:** Medium-high platform product; credit/access rules opaque and spend-tiered.
- **Lock-in:** Assets/avatars tied to TikTok; dubbing excluded in some US states (irrelevant MX, shows regulatory variance).
- **Cost:** $0 until spend gate; $5k/30d gate is ~far beyond current budget — do not chase it.
- **Guardrail fit:** Good if human approves script/avatar disclosure; bad if Agent auto-generates claims.
- **Verdict:** **Adopt opportunistically for TikTok clients; skip as core dependency.**

### 4. Shopify Magic / Sidekick — ADOPT for Shopify listings, do not rebuild listing copy

- **What:** Shopify’s built-in AI, now branded **Sidekick** (Magic name retired/redirected, reported Oct 2026): product descriptions, tone rewrite, product-photo editing/backgrounds, image generation (incl. transparent background reported Oct 2026), email subject lines, customer-reply drafts, store Q&A/analytics.
- **Pricing:** Included in every Shopify plan, no extra AI fee. Basic $29/mo billed yearly ($39 monthly), Grow $79 ($105), Advanced $299 ($399), Plus from $2,300/mo. 3-day trial then $1/mo ×3 reported Dec 2026. AI usage limits vary by plan, numbers not published (**unverified**).
- **API:** Shopify Admin APIs exist for products/listings; **Sidekick generation via API unverified** — assume admin-UI only. MarketOS integrates at product-data level, not Sidekick level.
- **Capability vs building:** For a Shopify store, listing copy/photo edits are already paid for. MarketOS value = feeding Sidekick/Shopify *verified* product facts (specs, supplier constraints, margin floor, forbidden claims) and checking output, not generating generic descriptions.
- **Integration route:** **Integrate** (Shopify connector/API for catalogue sync); emulate Sidekick prompts for non-Shopify channels.
- **Reliability:** High. **Lock-in:** Shopify-only; output quality/claims unchecked by Shopify.
- **Cost:** $0 marginal if client already on Shopify; $29–39/mo if MarketOS must carry a store — that alone is a large share of the AI envelope, so client-pays.
- **Guardrail fit:** Human approves listing before publish; MarketOS evidence gate must block invented specs/materials/shipping promises.
- **Verdict:** **Adopt/integrate. What NOT to build: another Shopify listing generator.**

### 5. Creatify — INTEGRATE (best specialist API economics for UGC video)

- **What:** URL/product → UGC-style avatar video ads, image ads, Ad Clone, Ad Agent (reported launch/optimise on Meta/TikTok/AppLovin — keep human approval), 100+ third-party models incl. Seedance/Veo/Kling (reported), MCP server.
- **Pricing (checked 11 Dec 2026):** Free 10 credits/mo watermarked; Standard $15/mo ($10 annual, 55 credits), Pro $55 ($38 annual; holiday promo $27 to 31 Dec 2026 reported), Ultra/Max $95 ($66), Business from $195 ($136). Pro 280 credits ≈ 56× 15-sec avatar videos (5 credits each) ≈ $0.98/video at list. Credits roll over one extra month.
- **API:** **Separate API plans: Starter $99/mo (500 API credits), Pro $299/mo (2,000)**, Enterprise custom/white-label. API credits separate balance (~5/video, ~0.5/image reported). MCP uses app credits, available incl. Free (reported) — MCP route may be cheaper than API for agent workflows; verify rate limits/ToS before relying on it commercially.
- **Capability vs building:** Avatar/UGC pipeline, model aggregation, templates — years of work to replicate; $15–55/mo app tier is audit-affordable.
- **Integration route:** Start **SaaS dependency via MCP/app** for audits; move to API only when a client pays (API $99/mo alone likely exceeds the 2,000–2,500 MXN envelope). MarketOS sends approved script/claims/product URL, receives asset, gates disclosure.
- **Reliability:** Medium; transparent pricing is a plus; model/credit rates change.
- **Lock-in/ToS:** Avatar likeness/voice rights, AI disclosure, platform ad policies; export masters to MarketOS registry.
- **Cost vs budget:** Standard/Pro fits one subscription slot; API does not (client-funded).
- **Guardrail fit:** Good — script-first workflow suits claim approval; disable any auto-launch/optimise agent.
- **Verdict:** **Integrate (app/MCP first). Rank #1 paid specialist.**

### 6. Pencil (trypencil.com, Brandtech Group) — INTEGRATE manually / EMULATE scoring; note: Meta-partner status unverified

- **What:** Generative ad platform aggregating models (OpenAI, Google, Anthropic, Adobe, Runway, Kling, MiniMax, ElevenLabs reported): copy/image/video/voice, brand kit, auto-resize to placements, predictive creative scores (trained on own ad data reported), launch/track to Meta/TikTok/Google/YouTube/LinkedIn/DV360. Scribble agent for briefs. SOC 2 Type II reported. Acquired by Brandtech 2023.
- **Meta partner?** **Unverified in sources read** — it connects to Meta ad accounts; do not claim Meta partnership/badge without checking Meta partner directory.
- **Pricing (checked 23 Dec 2026):** 6 free guided ads; Core $14/mo ($11 annual, 50 credits), Growth $55 ($44, 250 credits), Pro custom (unlimited, enterprise IP assignment/indemnity/no-training, managed creative team reported). Per-model credit rates: image ~0.4–2.4 credits, video ~0.7–5 credits/sec (10-sec Seedance ≈30 credits ≈ $8.40 Core). Unused generations do not roll over (reported).
- **API:** **No public API** found; Pro custom integrations only.
- **Capability vs building:** Multi-model + resize + scoring + launch in one seat for $14 is unbeatable to build; but no API = operator tool, not MarketOS backend. Scoring is a black box — MarketOS must not present Pencil scores as evidence; validate against real ROAS.
- **Integration route:** SaaS/operator; emulate brief→variants→score→resize workflow. Export assets + scores into MarketOS with provenance.
- **Reliability:** Medium-high (enterprise parent, big-brand logos reported). **Lock-in:** Brand kit/scores/history trapped; IP assignment only on Pro (verify Core/Growth output rights before client work).
- **Cost:** Core fits budget easily; Growth = one full slot.
- **Guardrail fit:** Launch-to-ad-account feature must stay human-approved; confirm what “launch” sets (budget/targeting unclear in sources).
- **Verdict:** **Adopt Core for audits; emulate. Skip building multi-model aggregator.**

### 7. Product photography: Photoroom / Claid.ai (Pebblely, Flair.ai as niches) — INTEGRATE API

- **Photoroom:** Background removal, AI backgrounds/scenes, fashion models, batch, brand library; video on higher tiers. Pro $12.99/mo or $7.50/mo billed yearly (8,000 AI credits, 1,000 exports), Max $20.99/yr-billed, Ultra $82.50/yr-billed (checked 26 Dec 2026; monthly prices higher). **API published: $0.02/image background removal, $0.10/image editing** (Nov 2026). Free: 25 exports/week, no commercial use reported.
- **Claid.ai:** AI photoshoots + enhancement, batch/API-first, 20+ API operations reported. Essentials $15/mo ($9 annual, 500 credits; standard photoshoot 4 credits, studio 10), Pro $49/$35 annual reported (sources conflict — verify), free trial 50 web + 50 API credits. API credits separate (1,000 for $59 reported Dec 2026). Note: one source flags terms/API data-use disagreement — read ToS before client images.
- **Pebblely:** Simplest scene generator; Lite $9/30 images, Basic $19/200, Pro $39/500; no free trial, no rollover, hi-res = 2 credits. API **unverified**.
- **Flair.ai:** Custom model trained on product, on-model/fashion, staging canvas; Free 5 images, Pro $10/$8 annual, Pro+ $35/$26 (80 images, company commercial licence), Scale $55/$38 (150 images, early API). Ad/instant generations count 4× quota. Commercial licence only from Pro+ reported — trap for cheap tier.
- **Capability vs building:** Cutout/scene/model photography at $0.02–0.30/image destroys any build case and any real photoshoot for dropshipping tests. Risk: AI scenes alter product (colour/logo/texture) → returns/refunds; MarketOS gate must compare against supplier truth photos and label lifestyle renders.
- **Integration route:** **API integrate Photoroom (cutout/edit) and/or Claid (photoshoot/batch)** — pay-per-image fits fail-closed, per-audit costing. Pebblely/Flair manual only.
- **Reliability:** Photoroom/Claid medium-high (enterprise customers reported for Photoroom). **Lock-in:** Low if masters exported; check training-on-uploads terms.
- **Cost:** API pennies per SKU; even 500 SKUs ≈ $10–50. Best unit economics in cluster.
- **Guardrail fit:** Excellent — deterministic input photo → output, human approves, provenance recorded.
- **Verdict:** **Integrate Photoroom/Claid API. Do not build background-removal/scene models.**

### 8. Open-source pipelines: ComfyUI + diffusers — VENDOR OSS only behind API, with licence care

- **ComfyUI:** Node-graph diffusion workflow engine + HTTP API; dominant local pipeline; models SDXL/FLUX/Qwen etc. **Licence GPL-3.0.** Very active: ~45.6 commits/week, ~153k stars (snapshot 26 Dec 2026). Needs GPU.
- **HuggingFace diffusers:** Python diffusion library, **Apache-2.0**, ~17.3 commits/week, ~35k stars (26 Dec 2026). InvokeAI also Apache-2.0 (canvas UI/API).
- **Model licences separate from code:** e.g. FLUX.1 Schnell Apache-2.0 reported safest; other checkpoints restrictive — check exact weights licence + output rights per model. Partner/API nodes inside ComfyUI call paid closed models (cost/ToS applies).
- **Capability vs building:** Gives MarketOS a controllable, versionable creative pipeline (product-in-scene, resize, upscale, template compositing) with no per-image SaaS fee — but GPU hosting, model ops, quality QA, and GPL obligations are real. Internal use of GPL code is generally fine; distributing modified ComfyUI or embedding it in a client product triggers copyleft — get advice before SaaS-embedding. Prefer diffusers (Apache-2.0) for anything shipped; ComfyUI as internal operator tool / workflow prototyping, workflows exported as JSON specs.
- **Integration route:** **Vendor OSS** (diffusers service) or **emulate** workflows; dataset = curated workflow templates per product category.
- **Reliability:** High activity, fragmented custom-node quality/security — pin versions, sandbox nodes.
- **Cost:** $0 licence; GPU compute unverified here (cloud GPU can exceed SaaS pennies/image at low volume). Only wins at volume or for privacy/control.
- **Guardrail fit:** Excellent control/provenance (seed, workflow, model hash recorded) — fits fail-closed evidence if MarketOS logs them.
- **Verdict:** **Adopt diffusers-based internal pipeline later; ComfyUI for prototyping. Skip at audit stage if SaaS API is cheaper.**

---

## Rest of cluster (verified enough to place, not top-8)

| Candidate | Status / pricing Dec 2026 | API | Place for MarketOS |
|---|---|---|---|
| **AdCreative.ai** | Starter $39/mo (20 download credits, 1 brand), Professional $249 (300), Ultimate $999; annual ~50% off; 7-day trial; Shopify plan $19/100 credits reported. Sources conflict on credit counts — verify. | Enterprise/selected only reported; no MCP | **Skip** — expensive per download ($1.95 Starter), scoring black box, Pencil/Creatify cheaper. Emulate scored-variant UX only. |
| **Arcads** | AI-actor UGC; credit plans 8k–192k/mo; **dollar prices in-app only** (third-party: Starter ~$110/mo monthly / $1,056/yr; ~$11 per talking-actor video); 72-hr $1 trial, card, auto-renew. $16M seed Dec 2025 reported. | Public API Pro+; MCP all plans; no completion webhooks (poll) | **Skip for now** — opaque pricing + auto-renew trap vs budget; revisit for funded UGC volume. Creatify transparent alternative. |
| **HeyGen** | Avatar presenter/dubbing; Free 3 watermarked videos/mo; Creator $29/mo ($24 annual), Pro $49, Business $149 reported. | Pay-as-you-go API credits, no sub required reported; per-second rates reported | **Integrate later** if presenter/Spanish dubbing needed; Creatify cheaper for ad UGC. Verify Spanish quality/likeness rights. |
| **Runway** | Gen-4.5 clips/editing; Free 125 one-time credits; Standard $15/mo ($12 annual, 625 credits ≈52s Gen-4.5), Pro $35/$28, Max $95/$76. | API $0.01/credit; Gen-4.5 ~$0.12/sec reported | **Skip as core** — cinematic clips, not ecommerce system; use per-project for hero video. |
| **Pika** | Clips/effects; Starter $10/mo ($8 annual, 600 credits, commercial licence), Creator $35, Fancy $95; free = credit packs, no commercial licence. API Club $10/mo reported. | Prepaid API separate from web credits | **Skip** — social effects, realism/commercial traps on free tier. |
| **Canva (Magic Studio → Canva AI/Cora)** | Free limited AI; Pro $18/mo ($144/yr), Business $25/user/mo ($250/yr) per Dec 2026 official-page reads (older $12–15 figures superseded). Brand kits, Magic Resize, templates. | **Connect/REST APIs; Autofill API** for brand templates: Pro/Teams/Business/Enterprise users (opened Sep 2026); service apps (Nov 2026, Business+) $0.10/page (10 credits × $0.01); private apps Enterprise-only; async job+poll | **Integrate Autofill** for templated listing/social variants if clients live in Canva; otherwise emulate template system. Do not build design editor. |
| **Adobe Firefly** | Consumer Standard $9.99/mo (2k credits), Pro $19.99 (4k), Pro Plus $49.99, Premium $199.99. Commercially-safe positioning/IP indemnity on eligible native outputs. | **Firefly Services API enterprise-only, no public price** (reported ~$1,000/mo entry, unverified); consumer credits cannot fund API | **Skip API** (sales-gated, budget-blowing); manual Firefly seat only if client demands IP indemnity. |
| **Copy: Jasper / Copy.ai** | Jasper Pro $69/seat/mo ($59 annual, 1 seat), Business custom 12-mo min, API Business-only. Copy.ai Chat $29/mo 5 seats, then Growth $1,000/mo workflow cliff; API Enterprise. | Gated/enterprise | **Skip both** — LLM copy is already in Christian’s AI subscriptions; MarketOS needs claim-constrained copy generation + character-limit validators, not another seat. |
| **Brand peers: Looka / Brandmark** | Looka logo $35 one-time / Premium $72, Brand Kit $96/yr; Brandmark $35/$95/$195 one-time (Dec 2026 reads; older $20 figures superseded). No public API either. | None | **Manual one-off** for a client logo if needed; Pomelli/Canva cover brand-kit pattern. Do not build logo generator. |

---

## Ranked recommendation for MarketOS creative module

1. **ADOPT platform-native free layers first** — Meta Advantage+ Creative, TikTok Symphony (when spend exists), Shopify Sidekick (Shopify clients), Pomelli manually. Cost $0 marginal; MarketOS adds brief, claims gate, approval, registry, ROAS feedback.
2. **INTEGRATE one UGC specialist** — Creatify app/MCP ($15–55/mo) for avatar video; API ($99+/mo) only client-funded. Pencil Core ($14/mo) as operator seat for static/resize/scoring experiments.
3. **INTEGRATE product-photo APIs** — Photoroom ($0.02–0.10/image) and/or Claid for catalogue-scale cutouts/scenes; human compares to truth photo before publish.
4. **INTEGRATE Canva Autofill** only where template volume justifies Business/service-app cost ($0.10/page + plan).
5. **EMULATE** Pomelli Business DNA, Pencil variant scoring, AdCreative scored banners — as MarketOS workflows/prompts/validators, not clones.
6. **VENDOR OSS later** — diffusers (Apache-2.0) service for repeatable compositing/upscale/resize with logged seeds/workflows; ComfyUI (GPL-3.0) internal prototyping only, never embedded in distributed product without licence review. Check every model-weight licence separately.
7. **SKIP** — AdCreative.ai, Arcads (opaque/auto-renew), Runway/Pika as core, Adobe Firefly API, Jasper/Copy.ai, Looka/Brandmark as systems, HeyGen until presenter need is proven.

### What NOT to build anymore
- Image/video/avatar/dubbing models; background removal; product-scene generation.
- Brand-kit/logo/design editor (Canva/Pomelli pattern); multi-model aggregator (Pencil/Creatify pattern).
- Generic listing/ad copywriter (Sidekick/LLM pattern) — build only claim-constrained generation + validators (character limits, forbidden claims, price/shipping truth).
- Creative “AI scores” presented as evidence — build the feedback loop that measures real CTR/ROAS per creative instead.
- Auto-launch/auto-spend agents — every external tool’s agent stays off; human approves spend, MarketOS records provenance, disclosure, enhancement settings, and asset masters outside any single platform.

### Budget fit (one audit at 7,500–25,000 MXN)
Free platform layers + Pencil Core $14 or Creatify Standard $15 + photo API pennies = creative COGS well under one subscription slot. Growth/Pro tiers ($55) only during paid client delivery. Anything $99+/mo (Creatify API, Arcads, AdCreative Professional, Firefly Services, Jasper Business) must be client-funded line item, never absorbed in the 2,000–2,500 MXN envelope.

### Open verifications before client promises
Pomelli output/commercial terms + Spanish quality; Meta GenAI asset-reuse/disclosure/Spanish video availability + API toggles; TikTok BytePlus token price/Mexico eligibility; Shopify Sidekick usage limits + API; Pencil Core/Growth IP rights + Meta partner status; Creatify MCP commercial limits; Claid ToS data use; Canva Autofill limits for signed-in-user apps; every OSS model-weight licence.

---

## Sources (accessed 2026-12-29)

- Pomelli: https://www.artificialintelligencetoolslist.com/ai-tools/pomelli ; https://designerbox.ai/blog/google-pomelli/ ; https://muzer.ai/company/pomelli ; https://adrender.app/guides/make-ads-with-google-pomelli ; https://www.overs.studio/guides/what-is-google-pomelli
- Meta Advantage+: https://aitoolsforsolos.com/best-ai-ad-creative-tools-for-meta-ads/ ; https://muzer.ai/company/meta-advantage ; https://themarketingopsmanager.com/blog/ai-facebook-ads-tools/
- TikTok Symphony: https://predis.ai/resources/tiktok-symphony-creative-studio/ ; https://swapbiswas.com/blog/tiktok-symphony/ ; https://badarmunir.com/insights/tiktok-symphony-seedance-access-credits-limits/
- Shopify Sidekick: https://bizstackpilot.com/ai-tools-shopify-sellers/ ; https://aiwithoutbs.net/reviews/shopify-magic ; https://aitoolsquare.com/e-commerce-and-retail/marketing-automation-and-personalization/shopify-magic-review/
- Creatify/Arcads/AdCreative: https://ferohq.com/guides/creatify-pricing/ ; https://gtm-directory.co/best/ai-ad-generator/ ; https://www.llms.blog/posts/11-an-ai-actor-or-180-a-human-the-ai-ad-creative-price-list-of-late-2026 ; https://www.m2toolkit.com/blog/best-ai-ad-generators
- Pencil: https://mostly.so/blog/pencil-ai ; https://www.generatecontent.ai/best-ai-tool-reviews/pencil ; https://adtestbench.com/tools/pencil/
- Product photo: https://promptworkhq.com/blog/ai-product-photography-pricing-december-2026-photoroom-pebblely-flair-ai-claid-productai-cost-per-image/ ; https://testedintelligence.com/best-ai-product-photography-tools-in-2026-5-tools-compared-on-price-credits-and-commercial-rights/ ; https://statwharf.com/best/ai-product-photography-generators/ ; https://www.drizzle.gg/compare/best-ai-product-photo-generators
- HeyGen/Runway/Pika: https://techpost.ai/best-ai-video-generators/ ; https://www.theaitoolaudit.com/2026/11/best-ai-video-generators-2026.html ; https://saaspicks.org/blog/best-text-to-video-ai-apis/
- Canva API: https://shareglint.com/en/canva-autofill-api ; https://www.imejis.io/blogs/comparisons/canva-api-vs-template-image-apis ; https://aidtoolstack.com/blog/canva-connect-api-autofill-designs ; https://freshsynapse.com/articles/canva-ai-vs-adobe-firefly-2026-11-27/
- Adobe Firefly: https://framesfield.com/specs/adobe-firefly-4 ; https://www.thellmwiki.com/ai-apis/image-generation-apis/adobe-firefly-api.html ; https://www.francisokafor.com/tools/adobe-firefly
- OSS: https://evidaxis.org/alternatives/e_126THNX952P/ ; https://hub.iflow.bot/blog/how-to-choose-an-ai-image-generator ; https://awesomeosai.com/self-hosted/image-generation
- Copy/brand: https://toolverdict.org/guides/ai-writing-tools-2026-jasper-copyai-writesonic-cost/ ; https://aboutmartech.com/blog/jasper-vs-writer-vs-copy-ai/ ; https://aibotradar.com/guides/creators/best-ai-logo-makers/ ; https://www.aiwizard.ai/compare/looka-vs-brandmark


---

# 02 — Product Research + Supplier + Dropshipping Operations

**Scout date / access date for all sources: 2026-12-29.** Prices are USD/month billed monthly unless stated; several Dec-2026 comparison sites re-read vendor pricing pages on the dates noted in Sources — where only third-party reports exist, marked **[unverified / third-party]**. No live account was tested; no API key was exercised. This is a desk scout, not a live verification.

**MarketOS fit lens (given):** dropshipping/ecommerce decision engine — product research/trend discovery, supplier discovery/quotes incl. CJ, Shopify operator; fail-closed evidence architecture (audits refuse simulated verdicts); human approves spend. Every recommendation below is judged on: *can an agent cite it as live evidence in a paid audit, with source + timestamp + query, and can a human re-check it?* Estimated sales/GMV/revenue from spy tools fails that test by construction — it is a model output, not an observation.

## Executive verdict

1. **Research: buy signal access, don't build scrapers.** The only sanctioned, citable ad evidence is (a) official ad-library APIs — but Meta/TikTok/Google commercial coverage is essentially EU/EEA (+Brazil/UK for Meta), so US/MX commercial ads are *not* in the official API; and (b) human/agent browsing of the public libraries with per-ad Library IDs cited. Spy SaaS (Minea/PiPiAds/Kalodata/FastMoss/WinningHunter) is useful for *discovery* (finding candidates/angles), never as audit evidence of sales. WinningHunter and FastMoss are the only ones found selling MCP/API access designed for agent use; Kalodata's terms reportedly *forbid* feeding its data to AI systems without written consent — disqualifying for an agent org until cleared in writing.
2. **Supplier: CJ Dropshipping API is the one real programmatic supplier.** Free core, documented REST API 2.0, per-order product+shipping. Everything else (Zendrop, Spocket, AutoDS, DSers, Modalyst, Syncee) is a Shopify/Wix app for a human merchant, with no public developer API found — integrate via the store, not via MarketOS code, or emulate the workflow (quote capture with timestamp) rather than the platform.
3. **Store ops: stay on Shopify; do not vendor an OSS commerce engine.** Shopify Basic ($29/mo yearly / $39 monthly) + free Flow + GraphQL Admin API + Sidekick/Magic included beats self-hosting Medusa/Saleor/Vendure/Bagisto for a decision engine whose value is verdicts, not checkout. OSS engines are all actively maintained and permissively licensed (except Vendure GPLv3) — but vendoring one means owning payments, tax, fraud, PCI-adjacent ops and hosting for zero audit advantage. Revisit only if a client demands non-Shopify deployment; then Medusa (MIT, TypeScript) is the pick.
4. **Trend signals: DataForSEO pay-as-you-go is the agent-grade route** ($50 top-up, ~$0.0012–0.011/task); pytrends is free but unofficial/ToS-risky and breakage-prone; official Google Trends API is still alpha/invite-only; Exploding Topics API is priced for research teams ($1,000+/mo add-on), Glimpse API is sales-gated.
5. **Datasets: Keepa (history) over Rainforest (live scrape) if Amazon evidence is ever needed;** McAuley Amazon Reviews 2023 is research-only/no commercial licence — do not build client deliverables on it.

---

## 1. Product research / ad-spy SaaS

Common pattern (verified across Dec-2026 pricing reads): entry ~$39–49/mo, no public API on entry plans, sales/GMV/revenue figures are vendor estimates from scraped public signals. None publishes accuracy/error bars. **Evidence grade for audits: DISCOVERY ONLY** — cite the underlying ad/store/product page you then verify, not the spy tool's estimate.

| Tool | Capability | Price (Dec 2026 reads) | API/MCP | Reliability / notes |
|---|---|---|---|---|
| **WinningHunter** | Meta+TikTok+Pinterest ads, store revenue estimates, TikTok Shop module, Magic AI search | Basic $49, Standard $79 (ads unlock here; Basic omits ad DB per one review), Enterprise $249; yearly Basic $30/mo, Standard ~$48/mo after promo year | **MCP + API included, capped per month (100/mo on Basic per SpyBox read)** — only ad-spy found with agent access in-plan | Vendor pages disagree on Enterprise price/trial/currency (SpyBox, 24 Dec) — verify at checkout. Best single-seat fit for agent org. |
| **Minea** | Meta ads, products, shops, influencer placements; TikTok ads listed "coming soon" on pricing page (one source says FB/TikTok/Pinterest in FAQ — conflicting) | Free Lite; Starter $49, Premium $99 (shops), Business $199 (was $399); yearly $34/$69/$139 | No public API found **[unverified]** | Clean pricing, free tier for evaluation. Human UI only → agent use = browser, slow, ToS of Minea itself applies. |
| **PiPiAds** | TikTok-first ad library + Facebook ads + TikTok Shop products/stores, rankings | Basic $49 (30,000 credits; ad detail = 20 credits), Advanced $99, Flexible from $180, Enterprise $900; 50%-off yearly promo to 31 Dec 2026 ($294/yr Basic) | API sold through sales, no MCP named **[third-party]** | Credit metering punishes agent-scale browsing. Perpetual "flash sale" countdown observed Sep+Oct 2026 — treat list price as $49. |
| **Kalodata** | TikTok Shop products/shops/creators/videos/lives, estimated sales/GMV; claims 500M+ products, 24+ markets | **Not published** (pricing → signup); third-party ~$45.90 Starter / ~$99.90 Pro; 7-day trial, no card | Not confirmed; **terms clause 14.6 reportedly forbids uploading data into AI systems via prompts/APIs/RAG or training/evaluating models without written consent** | The AI-use prohibition is the headline: an agent org feeding Kalodata exports to LLMs would breach terms as reported. Do not adopt without written consent. Estimates, not observed sales. |
| **FastMoss** | TikTok Shop rankings: products, shops, creators, lives; 20 markets claimed | Global $49/$89/$139 (first month $29/$53/$99); region-dependent | **API/MCP/CLI on Ultimate / via contact; MCP from $16/mo per pricing copy** | Closest Kalodata substitute *with* agent access. Vendor's own pages contradict on trial length and competitor prices — verify claims, cite nothing from its marketing. |
| **Sell The Trend** | Product research + store intelligence + fulfilment/automation suite; FB ads, TikTok from Pro | Essential $49.97, Pro $99.97, Pro+ $299.97; yearly ~$32.97/$66.64/$199.97; 14-day trial (payment method required). Older $29.97 figure still circulating — stale. | No public API found **[unverified]** | Suite overlap with supplier apps; research depth secondary. Skip unless fulfilment bundle wanted. |
| **Dropship.io** | Shopify + TikTok Shop store/product database, FB ads | Basic $39, Premium $99; 7-day trial | No public API found **[unverified]** | Trial-and-decide tool; fine for a one-off human sprint. |
| **PPSPY** | Shopify store/sales-estimate tracking over time, theme/apps/ads | $39–$299; trial, no card | No public API found **[unverified]** | "Estimated sales over time" = modelled. Discovery only. |
| **ShopHunter** | Shopify store revenue estimates, FB ad insights | **Not published** (third-party $50–$75, $1 3-day trial — stale/unverified) | No public API found **[unverified]** | Hidden pricing + estimate-only = weakest audit fit. Skip. |
| **Niche Scraper** | AliExpress + Shopify products, TikTok/FB ads, curated picks, video maker | Free plan; PRO $49.95 (single plan, per its FAQ) | No public API found **[unverified]** | Dated positioning; curated picks are opinions, not evidence. Skip. |
| **Similarweb** | Modelled website traffic/engagement, competitor sizing | Free checker/extension; paid self-serve from ~$125/mo **[third-party]**; **API not published — sales-quoted, data-credit metered, OEM licence separate** (AWS listing cited: $10,000/12mo, 50k credits/mo for a subset) | Yes, enterprise | Traffic is modelled, never measured; only the site owner has real numbers. Useful to size a *big* competitor in an audit narrative if labelled "Similarweb estimate, accessed [date]" — never as a verdict input. API cost unjustifiable at MarketOS scale; use free tier manually. |

**Better/adjacent finds:** EchoTik (TikTok Shop, API calls bundled: 10k in Pro at $14.9/user/mo yearly **[third-party]**) and Tabcut OpenAPI pay-per-use ($0.10/10 requests/API **[third-party]**) — cheaper programmatic TikTok Shop data than Kalodata/FastMoss if TikTok Shop becomes a real channel; verify ToS AI-use clause before adopting either. Koala Inspector (free; Premium $22/mo) for one-store-at-a-time human inspection. Store Leads ($75/mo, web app + API) if Shopify store *lists* (lead gen for audits) matter more than spy data.

**Integration route:** SaaS seat for a human/agent-browser discovery step → candidates handed to evidence step (public ad library ID, live store page, supplier quote). If programmatic: WinningHunter MCP/API (ads+stores) or FastMoss MCP/API (TikTok Shop) — both need a live trial to verify caps, export rights, and AI-use terms before any client audit depends on them.

## 2. Ad libraries as signal sources (the evidence layer)

| Source | Official API coverage | Access | Cost | What it proves |
|---|---|---|---|---|
| **Meta Ad Library API** (`ads_archive`, Graph API) | Political/social-issue ads worldwide; **all ads only where delivered in EU/UK (+Brazil per several Dec-2026 reads)**. US/MX-only commercial ads are **not** returned. | Developer app + identity confirmation + platform terms | Free, rate-limited | Ad existence, creative snapshot URL, first/last shown, EU reach/spend where disclosed. Longevity = weak-but-real signal an advertiser kept paying. |
| **TikTok Commercial Content API** | **EEA only** (excl. UK/Switzerland per one read); media, first/last shown, reach; **no ad copy** | By application (research client key/secret) | Free after approval | Same longevity logic for EEA TikTok ads. |
| **TikTok Creative Center / Top Ads** | Curated top ads by industry/country; no keyword/brand search; no start date | Public web UI; internal endpoint unofficial | Free (UI) | Creative inspiration/angles only; cannot prove longevity or a specific competitor's activity. |
| **Google Ads Transparency Center** | Search/YouTube/Display/Shopping/Maps/Play ads by advertiser/domain, first/last shown | Public web UI; API in extended beta for verified researchers/journalists **[third-party, mid-2026]** — no general API | Free (UI) | Competitor presence + longevity on Google surfaces, citable per advertiser page. |

**ToS / scraping risk (important):**
- Meta's Automated Data Collection Terms (effective Oct 2024): no automated collection (scrapers/bots/crawlers) without Meta's express written permission; Meta may revoke access and demand deletion. Single-ad creative download for analysis is explicitly permitted in API docs; batch download is not.
- Counterpoint: *Meta v. Bright Data* (N.D. Cal., Jan 2024) held Meta's terms did not prohibit **logged-out** scraping of public data in that case; Meta dropped it. That is a narrow US contract ruling, not a licence — it does not protect logged-in scraping, fake accounts, bypassing access controls, non-US jurisdictions, or a business whose audit product *depends* on continued scraping access.
- Third-party scraper APIs exist (Apify actors ~$1.30–5.80/1,000 ads across Meta/TikTok/Google per Nov-2026 reads; GGL API credit packs from $2) — they transfer the *technical* burden, not the *terms* risk, and their output is still scraped data a client could challenge. **Recommendation: do not make scraped ad data a load-bearing audit input.** Use official API where coverage fits (EU-facing clients), public-library browsing with cited Library IDs/advertiser URLs elsewhere, and spy SaaS strictly for discovery. If a future client explicitly wants US ad-library bulk data, that's a legal-review + written-risk-acceptance conversation, not an engineering default.
- Same logic for TikTok Creative Center's unofficial internal endpoint and Google Transparency scraping: public UI ≠ API permission.

**Evidence-architecture fit:** Ad-library records are the strongest *citable* demand signal available: advertiser, creative, first/last seen, Library ID/URL, access timestamp. Longevity (still running after N days) supports "someone keeps paying for this" — it does **not** support ROAS, sales, or profitability claims. Audits should say exactly that; fail-closed means refusing the stronger claim.

## 3. Trend signals

| Source | Price | API | Verdict |
|---|---|---|---|
| **DataForSEO** (Google Trends + SERP + Labs/Amazon etc.) | Pay-as-you-go, **$50 minimum top-up**, no subscription; Trends tasks ~$0.0027 standard / $0.011 live (≤5 keywords/task); own Trends API explore $0.0012/task | REST + open-source MCP | **Recommended default.** Cheap enough that an audit's trend evidence costs cents; citable query+timestamp; one balance covers SERP/keyword/Amazon checks too. Note: non-SERP prices rose 20% on 1 Jul 2026 per one read — re-check rates at top-up. |
| **Google Trends official API** | Alpha, invite-only (announced Jul 2025; still application-gated Dec 2026), pricing unpublished | REST (testers) | Apply/waitlist; do not pin production to it. Consistently-scaled series would be ideal audit evidence if/when GA. |
| **pytrends** | Free, MIT, Python library | Unofficial (scrapes Trends endpoints) | Prototype/internal only. Breaks periodically; commercial ToS risk; relative 0–100 index rescaled per request makes cross-audit comparison invalid. Never cite as primary evidence. |
| **Exploding Topics** (Semrush-owned) | App $39/$99/$249 (reportedly billed annually); **API is a Business-plan add-on: 1,000 req $1,000/mo, 5,000 $2,000, 25,000 $4,000** | REST, curated topics only, no custom keyword/geo | Good human discovery catalogue (trending products/startups); API economics absurd for agent use. Optional $39 seat for a human researcher; skip API. |
| **Glimpse** | Free ~10 searches/mo; paid from $99/mo; no public pricing page | REST documented, **priced by enquiry/sales**; MCP by email | Absolute-volume overlay is genuinely useful in an audit chart, but sales-gated API + $99 seat for a browser overlay loses to DataForSEO. Revisit if a client wants volume estimates labelled as such. |
| SerpApi (alternative) | $25/mo 1,000 searches; Trends endpoint included | REST + MCP | Viable if SERP scraping breadth matters; DataForSEO cheaper per task. |

## 4. Supplier / dropshipping platforms

| Platform | Model | Price (Dec 2026 reads) | Public API? | Fit |
|---|---|---|---|---|
| **CJ Dropshipping** | Supplier + sourcing + warehousing + fulfilment; US/EU/Asia warehouses | **Core free ($0/mo)**, pay product+shipping per order; optional memberships $15.99/$19.99/$59.99; stocked orders add inbound/outbound/stocking fees | **Yes — Open API 2.0**, documented: API key → access token (180-day life per current docs; older docs said 15 days — handle refresh either way), `CJ-Access-Token` header, **1 QPS** rate limit, product/list/query, freight, order, tracking, webhooks (openId-signed) | **The programmatic supplier.** Only route where MarketOS can fetch a live quote (product + freight to destination) with timestamp and cite it in unit economics. 1 QPS forces caching/queueing — fine for audits, not for bulk catalogue sync. Per-order shipping decides margin; quote must include freight + fees, never product price alone. Human approves any order placement; API order creation must sit behind the same spend gate as ads (note prior defect class: dry-run flags re-sending real orders — idempotency keys + order-state reconciliation are mandatory). |
| **DSers** | AliExpress/1688 ordering automation for your store | Free Basic (3 stores, 3,000 products, manual pricing, tracking sync 7 days); Advanced $19.90 (auto price/stock sync), Pro $49.90 | No public developer API found **[unverified]** — Shopify/Woo app | Cheapest AliExpress automation *inside a client's store*. MarketOS role: recommend/configure, read results via Shopify — not integrate directly. |
| **AutoDS** | Multi-supplier import + monitoring + auto-ordering | Import $26.90, Starter $39.90, Advanced $66.90; **auto-ordering +$9.90/mo add-on**, product-finding hub +$14.97, etc. | No public API found **[unverified]** | Add-on pricing makes headline misleading; multi-channel (eBay etc.) is its edge. Client-store tool, not MarketOS infrastructure. |
| **Zendrop** | Supplier + US fulfilment + branding | Free browse-only; Beginner $29, Pro $49 ($399/yr), Plus $79 ($549/yr) — Shopify listing bills by linked products, differs from website | No public API found **[unverified]** | One-counter fulfilment for US-focused clients. Quote evidence = captured catalogue price + shipping table, timestamped; no API quote. |
| **Spocket** | US/EU supplier marketplace, branded invoicing | Starter $39.99 (25 unique products, no premium), Pro $59.99, Empire $99.99, Unicorn $299.99; Shopify rating notably low (3.5/617 in one Dec read) | No public API found **[unverified]** | Fast-shipping positioning; tiny Starter cap. Client-store option; verify supplier quality per product — marketplace ≠ vetted. |
| **Modalyst** (Wix-owned) | Branded/niche supplier marketplace + AliExpress connection | Hobby free (25 products), Start Up $35 (250), Pro $90 / $67 yearly | No public API found; CSV export route for non-Wix/Shopify **[unverified]** | Niche/branded angle; Wix gravity. Skip for MarketOS core. |
| **Syncee** | Supplier marketplace (US/UK/EU claimed 12,000+ suppliers), wholesale + dropship | Free (25 products), Basic $39.99 (100), Pro $59.99 (250), Business $99.99 | No public API found **[unverified]** | Broad catalogue, per-product caps bite. Client-store option only. |
| **AliExpress** | Marketplace; DS (dropshipping) API + Affiliate/Portals API via Alibaba Open Platform | No membership fee; APIs free but **approval-gated** (affiliate account / approved dropshipper, signed requests, app key); production call limits unpublished | **Yes, gated** — affiliate product/hot-product query (keywords, category, price range, ship-to, delivery window; 30-day sales volume, commission, promotion link); DS API product/freight/order for approved dropshippers | Apply for affiliate API as a *research* signal (hot products, price bands) — sanctioned and citable. DS API approval is the long pole; DSers is the pragmatic bridge meanwhile. **Scraping AliExpress: aggressively bot-defended; ToS-prohibited; vendor scrapers exist (~$0.01/item actors) but same risk-transfer problem as ad libraries — do not build on it.** |
| **Alibaba** | Bulk/white-label manufacturing, MOQs | Free buyer membership; supplier quotes negotiated | No open product/quote API for buyers found **[unverified]** | Right route when a validated product graduates to private label — human negotiation, samples, QC. Evidence = written supplier quote (PDF/chat) filed in audit, not an API call. |
| **Faire** | Wholesale marketplace for independent retailers/brands | **[unverified — no pricing/API facts confirmed in this scout]** | **[unverified]** | Relevant to luxury/retail wholesale more than dropshipping. Do not quote terms until verified directly; likely human marketplace, not an API supplier. |

**Supplier evidence rule for audits:** a unit-economics verdict needs, per product: supplier, variant, product price, freight to target country, delivery estimate, fees, MOQ, timestamp, and source (CJ API response ID / captured quote). "AliExpress price $X" without freight is a simulated verdict — refuse it, per MarketOS's own gate.

## 5. Store operations — Shopify vs OSS

**Shopify (recommended substrate):**
- Plans: Starter $5/mo; Basic $29/mo yearly ($39 monthly), Grow $79/$105, Advanced $299/$399, Plus from $2,300/mo (3-yr) / $2,500 (1-yr). Magic + Sidekick included on every plan — no separate AI subscription.
- **Sidekick/Magic:** admin-native AI (product copy, image edit, email, analytics Q&A, multi-step admin tasks, builds Flow automations). Limits: Shopify data only (no Klaviyo/Gorgias/etc.), can hallucinate numbers/specs. For MarketOS: a *competitor/complement* — clients already have it free, so MarketOS must sell cross-platform evidence/verdicts Sidekick cannot produce, not "AI writes your listing." Never cite Sidekick output as evidence.
- **Flow:** free app on Basic/Grow/Advanced/Plus; triggers/conditions/actions over orders, inventory, fulfilment, returns; **Send HTTP request requires Grow+** (Basic cannot call MarketOS from Flow); Run-code step is sandboxed JS, no fetch. Use Flow for in-store automation; MarketOS integrates via API/webhooks, not Flow, on Basic stores.
- **GraphQL Admin API:** primary (REST legacy since Oct 2024; new public apps GraphQL-only since Apr 2025); cost-point rate limits 100 pts/s standard, 200 Advanced, 1,000 Plus; bulk operations + webhooks on all paid plans; webhooks not guaranteed (8 retries/4h, then subscription deleted) → reconciliation job mandatory. Quarterly API versions, ≥12-month support → pin + calendar upgrades.
- **Hydrogen:** React headless storefront toolkit on Storefront/Customer Account APIs, Oxygen hosting included; still requires a paid plan; checkout stays Shopify's. Only for clients needing custom storefronts — irrelevant to audit/sprint verdicts; do not build MarketOS surfaces on it by default.

**OSS commerce engines (all actively maintained; last commits 28–29 Dec 2026 per repo-data reads):**

| Engine | Stack / API | Licence | Stars (Dec 2026) | Cloud/hosting | Vendoring verdict |
|---|---|---|---|---|---|
| **Medusa** | TypeScript/Node, REST, modular | **MIT core**; RBAC/SSO/audit = Enterprise commercial | ~37.9k | Medusa Cloud from $29/mo + usage; self-host ~$59/mo infra before eng time **[third-party]** | Only credible vendor candidate *if* non-Shopify deployment is ever sold: MIT, TS matches MarketOS, v2.23.x current. Still: you own checkout/payments/tax/hosting/upgrades (v2.23 moved Express 5/React 19 — breaking-change cadence is real). |
| **Saleor** | Python/Django, GraphQL-only | **BSD-3-Clause** core (Paper storefront FSL-1.1-ALv2, source-available) | ~23.7k | Saleor Cloud Select $1,599/mo **[third-party]** | Permissive licence, wrong stack, cloud priced for established brands. No. |
| **Vendure** | TypeScript/NestJS, GraphQL | **GPLv3 + plugin exception**; commercial licence on paid plans (from €199/mo **[third-party]**) | ~8.7k | Vendure Cloud available | GPL distribution obligations if MarketOS ships builds to clients; pay for commercial licence or avoid. No advantage over Medusa. |
| **Bagisto** | PHP/Laravel, REST+GraphQL (separate pkg) | **MIT**; marketplace module sold separately | ~28.7k | Hosting from $25/mo **[third-party]** | Full app incl. storefront/admin; PHP stack mismatch; marketplace module is the interesting piece for multi-vendor, still not worth adopting the platform. No. |

**Decision:** Shopify dependency is a feature for the audit/sprint/retainer offers (clients are there; Flow/Sidekick free; API mature). Vendoring any OSS engine now would convert a decision engine into a commerce-platform maintainer. Keep Medusa noted as the escape hatch; revisit only on a signed non-Shopify client requirement.

## 6. Datasets / Amazon data

| Source | Price | What it is | Verdict |
|---|---|---|---|
| **Keepa API** | €49/mo (20 tokens/min), €459 (250), €2,499 (2,000), €11,099 (10,000), prepaid EUR; 1 token/product, history to 2011, 11 marketplaces | Stored price/sales-rank/offer/Buy Box history database; hosted MCP in API plans | Best Amazon *evidence* (history, not a scrape of today). Only buy if Amazon-channel audits become a product; €49 tier is ample for audit-scale lookups. Sales rank ≠ sales — label it. |
| **Rainforest API** (Traject Data; joining ScraperAPI per its site) | Hobbyist $23/mo billed annually (500 credits) / ~$18–23 after Dec-2026 20% cut **[conflicting reads]**, Starter $83→$66 (10,000), Production $375 (250,000); 1 credit/request, 24 marketplaces | Live Amazon page data: product, search, offers, top reviews, sellers | Live-page scrape-as-a-service: fresh but no history, ToS risk transferred not removed, per-credit cost high at entry. Prefer Keepa; Rainforest only for review-text pulls Keepa lacks. Verify current Traject pricing before quoting — it moved in Dec 2026. |
| **McAuley Lab Amazon Reviews 2023** | Free | 571.5M reviews, May 1996–Sep 2023, 33 categories (Hugging Face) | **No licence assignable — maintainer states research purposes, cannot grant terms; some secondary sources claim CC BY-NC.** Either way: not commercial client evidence, and 2023-stale. Internal model prototyping only, with that label; never in a paid deliverable. |
| OTTO / session datasets | Free, CC BY 4.0 (12M sessions) **[third-party]** | Real ecommerce sessions, frozen 2022–23 | Clean licence for internal recsys/funnel prototyping; zero value as current market evidence. |
| Review data generally | — | — | For audits, cite live review counts/ratings from the product page (accessed date) or Keepa history; bulk review corpora answer no client question MarketOS sells. |

## 7. Ranked recommendations

**Research (discovery → evidence):**
1. **WinningHunter Standard ($79/mo; ~$48/mo yearly after promo)** — one seat, ads+stores+TikTok Shop, MCP/API for agents. Trial-verify MCP caps + AI-use/export terms first. *Or* Minea Starter $49 if human-only Meta research suffices.
2. **FastMoss (from $49; MCP from $16)** only if TikTok Shop is a target channel — instead of Kalodata (AI-use prohibition + hidden pricing). EchoTik/Tabcut as cheaper API alternatives to verify.
3. **DataForSEO $50 top-up** — trend/SERP/keyword evidence at cents per audit. Apply for official Google Trends API alpha in background.
4. **Official ad libraries** (Meta API for EU/BR/UK, public UI + Library IDs elsewhere; Google Transparency UI; TikTok Creative Center for angles) — the citable layer. No scrapers as load-bearing inputs.
5. Similarweb free tier manually for big-competitor sizing, labelled as estimate. Skip ShopHunter, Niche Scraper, Sell The Trend, PPSPY/Dropship.io subscriptions (trial-only if a specific sprint needs them); Exploding Topics $39 human seat optional, API never; Glimpse skip.

**Supplier:**
1. **CJ Dropshipping API** — build the quote connector (product + freight + fees, timestamped, cached at 1 QPS, idempotent order placement behind human spend approval). This is the supplier module's core.
2. **AliExpress Affiliate API application** (sanctioned research signal) + DSers Advanced $19.90 inside client stores as the AliExpress fulfilment bridge.
3. Zendrop/Spocket/Syncee/Modalyst/AutoDS: client-store recommendations only, chosen per client (US fulfilment vs EU suppliers vs multi-channel), never MarketOS dependencies. Alibaba for private-label graduation, human-negotiated. Faire: unverified, ignore until checked.

**Store ops:**
1. **Shopify Basic/Grow + Flow (free) + GraphQL Admin API + webhooks with reconciliation.** Grow ($79 yearly) if Flow must call MarketOS via HTTP.
2. Position against free Sidekick/Magic explicitly: MarketOS sells cross-platform cited verdicts + spend governance, not listing copy.
3. No Hydrogen, no OSS engine vendoring. Medusa (MIT) documented as escape hatch only.

**Indicative monthly stack (audit-ready):** WinningHunter $79 + DataForSEO ~$10–50 usage + CJ $0 + Shopify $29–79 ≈ **$120–210/mo** before client-store apps. Everything else is optional or client-paid.

## 8. What NOT to build

- **No ad-library / AliExpress / Amazon scrapers** as product infrastructure (ToS, breakage, client-challengeable evidence; Bright Data ruling is not a business model).
- **No "estimated sales/GMV/revenue" engine** mimicking PPSPY/ShopHunter/Kalodata — modelled numbers presented as findings would break the fail-closed promise; label vendor estimates as estimates or refuse the claim.
- **No OSS commerce platform fork** (Medusa/Saleor/Vendure/Bagisto) and no Hydrogen storefront product — checkout is Shopify's job.
- **No supplier-marketplace clone** (catalogue sync across Zendrop/Spocket/Syncee/Modalyst) — per-product caps and app-only access make it a maintenance trap; integrate CJ deeply, others via the store.
- **No trend-prediction model** on pytrends/Exploding Topics data — buy DataForSEO signals, spend engineering on verdict logic and evidence packaging.
- **No autonomous ordering** — CJ/AutoDS/DSers order placement stays behind human approval with idempotency + reconciliation; a dry-run flag must never be able to re-send a real order.
- **No client deliverables on McAuley/OTTO datasets** or Sidekick output — research-only licence / hallucination risk respectively.

## 9. Open verifications before spending

1. WinningHunter MCP/API caps, export + AI-use terms, Standard-vs-Basic ad DB gate (live trial).
2. FastMoss/EchoTik/Tabcut AI-use terms if TikTok Shop pursued; Kalodata written consent if ever reconsidered.
3. CJ API live test on Christian's account: quote accuracy vs checkout, freight to MX/US, token lifetime (180d vs legacy 15d), webhook signing, order idempotency behaviour.
4. AliExpress Affiliate/DS API approval outcome and production rate limits (unpublished).
5. Faire pricing/API (unverified in this scout); Rainforest/Traject current pricing (moved Dec 2026); Sell The Trend current entry price ($49.97 vs stale $29.97 in circulation).
6. Meta Ad Library API identity confirmation under Christian's developer account; EU/BR/UK coverage confirmed against a known advertiser.

## Sources (accessed 2026-12-29)

Product research pricing/coverage:
- https://spotpeaks.com/best-dropshipping-product-research-tools (prices read 4 Dec 2026)
- https://productlair.com/dropshipping-product-research-tool-pricing (checked 24 Oct 2026)
- https://ugcerebro.app/blog/kalodata-alternatives/ and https://ugcerebro.app/blog/minea-alternatives/ (read 25 Dec 2026)
- https://tryplayhead.com/blog/pipiads-alternatives (read 9 Oct 2026)
- https://spybox.io/blog/dropshipping-spy-tools and https://spybox.io/tool-prices (read 24 Dec / 9–10 Nov 2026)
- https://invisible.is/blog/tools/best-store-spy-tools (read 18 Dec 2026)
- https://spybox.io/tools/winning-hunter (read 24 Dec 2026)
- https://mostly.so/blog/fastmoss (read 5 Dec 2026)
- https://www.hackceleration.com/labs/alternatives/kalodata-alternatives (Kalodata AI-use clause, EchoTik/Tabcut API)
- https://www.sfdify.com/blog/similarweb-api-pricing (read 1/28 Dec 2026); https://scavio.dev/blog/best-similarweb-website-traffic-apis-2026 (22 Dec 2026)

Ad libraries / ToS:
- https://viral-scout-demo.vercel.app/docs/ads-scout (Meta/TikTok official API coverage; Apify actor prices Nov 2026)
- https://gglapi.com/features/ad-library-api (updated 7 Dec 2026)
- https://shuttergen.com/resources/ad-library-api
- https://www.adship.ai/blog/facebook-ad-library-downloader (Meta Automated Data Collection Terms)
- https://scrapeadlibrary.com/blog/is-scraping-facebook-ad-library-legal (Meta v. Bright Data)
- https://www.crawlify.ai/platforms/meta-ad-library (checked 3 Dec 2026)
- https://proxyviews.com/guides/scrape-facebook (terms checked Dec 2026)

Trend signals:
- https://trendsfast.com/blog/google-trends-alternatives (vendor pages, Oct–Nov 2026)
- https://www.trendsmcp.ai/blog/exploding-topics-vs-glimpse (accessed 24 Aug 2026)
- https://invisible.is/blog/tools/glimpse-vs-exploding-topics (Dec 2026)
- https://dataforseo.com/pricing and https://dataforseo.com/pricing/keywords-data/dataforseo-trends-api-pricing (updated 26 Nov 2026)

Supplier platforms:
- https://sapphirekit.com/blog/best-dropship-fulfillment-automation-software/ (checked 29 Dec 2026)
- https://sellvia.com/blog/autods-alternatives/ (checked 8–15 Dec 2026)
- https://www.mutualdropship.com/blogs/dropshipping-app-pricing-compared.html (checked 12–14 Dec 2026)
- https://www.mutualdropship.com/blogs/dropshipping-app-hidden-costs.html (Dec 2026)
- https://retailpresso.com/reviews/autods-alternatives (read 27 Dec 2026)
- https://developers.cjdropshipping.cn/en/api/api2/api/auth.html (CJ API 2.0 auth, 1 QPS, token life)
- https://cs-cart.kaviolabs.com/docs/addons/cj_dropshipping/developer/ (CJ docs read 7 Nov 2026)
- https://webscraping.cc/blog/how-to-scrape-aliexpress/ (official Affiliate/DS API, approval-gated)
- https://apiserpent.com/blog/how-to-scrape-aliexpress-python-node (affiliate API methods/limits unpublished)
- https://www.zikanalytics.com/blog/dropshipping-suppliers/ (read 5 Nov 2026)

Shopify / OSS:
- https://goshoal.com/tools/ecommerce/shopify-magic (checked 8 Dec 2026)
- https://aftermachines.com/insights/shopify-automation/ (Shopify Help Center read 6 Dec 2026)
- https://digitaloperationsinstitute.com/tools/shopify (verified 29 Nov 2026)
- https://www.dropshipstair.com/shopify-hydrogen-headless/ (Nov 2026)
- https://saleor.io/best-open-source-ecommerce-platforms (reviewed 22 Dec 2026)
- https://www.swell.is/content/best-medusa-alternatives (checked 10 Dec 2026)
- https://pickopensource.com/alternatives/bigcommerce (repo data 29 Dec 2026)
- https://appsgit.com/alternatives/shopify (data 29 Dec 2026)

Datasets / Amazon:
- https://ecomtoolbench.com/amazon-product-data-api/ (re-checked 7 Dec 2026)
- https://ocodata.com/guides/amazon-product-data-pricing/ (checked 27 Nov 2026)
- https://huggingface.co/datasets/McAuley-Lab/Amazon-Reviews-2023/discussions/1 (maintainer licence statement, 8 Mar 2024)
- https://forage.ai/blog/ecommerce-datasets/ (Oct 2026)


---

# 03 — Ads Management/Optimization + Analytics/Attribution + Listing/SEO

**Scout for:** Christian's MarketOS — ecommerce decision engine; ads allocation kill/iterate/scale by ROAS, human approving every spend change, live launches currently disabled in code, profit-capped logic; audits 7,500–25,000 MXN.
**Access date for all sources:** 2026-12-29 (search/page reads performed for this section; some secondary sources state their own Dec 2026 check dates, noted where relevant).
**Method / honesty rule:** Prices and access rules below are as reported in the cited sources. Where a vendor does not publish a price, or a figure comes only from third-party/competitor roundups, it is marked **reported / unverified** — do not quote it to a client as a vendor quote. No live account was tested in this scout.

---

## 0. Executive verdict

1. **Do not build a bidding engine, audience optimiser, or placement optimiser.** Meta Advantage+, Google Performance Max (PMax) and TikTok Upgraded Smart+ already do intra-campaign bidding/targeting/placement/creative rotation with signals MarketOS will never have (auction-level, cross-advertiser). MarketOS's defensible layer is *above* them: profit-capped budget allocation *between* campaigns/products, kill/iterate/scale verdicts gated on evidence, creative supply, and audit/reporting.
2. **The binding constraint is not API code, it is (a) app-review friction for other people's ad accounts, and (b) learning-period maths vs. test budgets.** A 100–200 MXN/day test cannot exit Meta learning (~50 optimisation events / 7 days / ad set) or satisfy TikTok Smart+ guidance (10–30× CPA/day, >US$50/day campaign floor) or PMax guidance (run ≥6 weeks). Such a test can only verify plumbing (tracking, paused creation, reporting, approval gate) — it cannot produce a ROAS verdict. Say so in the audit, or the evidence gate is theatre.
3. **Cheapest credible stack for a paid audit today:** read-only platform APIs / official MCP servers (own-account first) + GA4 (free) + Shopify native Meta CAPI (free) + MarketOS economics. Paid attribution (Triple Whale from US$219/mo, Northbeam from US$1,500/mo) and enterprise optimisers (Smartly, Metadata.io — both quote-only, reported thousands/mo) cost more than an entire audit fee per month and must be client-funded, never bundled.
4. **Official ads MCP servers now exist on all three platforms** (Meta hosted read/write, Google open-source mostly-read, TikTok hosted) — this changes the build-vs-buy answer for agent-operated audits: use them for read/diagnose and paused-draft creation; keep MarketOS's own approval/evidence gate in front of any budget mutation.
5. **Listing/SEO generation is a commodity.** Shopify Magic is included with Shopify; Jasper/Copy.ai/Surfer/Frase are US$24–69/mo-class tools. MarketOS should generate copy with its existing LLM subscriptions and human review, not resell or deeply integrate a copy SaaS. Surfer/Frase only if a client pays for SEO content specifically.

---

## 1. Platform ads APIs + native automation

### 1.1 Meta Marketing API + Advantage+ sales campaigns / Advantage campaign budget

**Verified facts (Dec 2026 sources)**
- Two separate access systems, renamed 4 May 2026: (i) per-permission access — Standard (automatic, own accounts) vs Advanced (App Review, other people's accounts) for `ads_read` / `ads_management`; (ii) Marketing API Access Tier — Limited (default, heavily rate-limited, development) vs Full (App Review after ≥500 successful calls in 15 days, <15% errors over last 500; threshold lowered from 1,500 on 4 May 2026). Limited allows 1 system user + 1 admin; Full allows 10 + 1. Managing only your own business's ad accounts works at Standard/Limited with system users; managing clients' accounts needs Advanced Access + Business Verification.
- Advantage+ sales campaign = Sales objective with three automations on: campaign-level budget (Advantage campaign budget), Advantage+ audience, Advantage+ placements. Supported bid strategies include lowest cost (recommended), cost cap, bid cap, minimum ROAS.
- Learning phase: ad set usually stabilises after ~50 optimisation events within 7 days. Implied minimum daily budget ≈ break-even CPA × 50 / 7. Significant edits (targeting, creative, optimisation event, large budget jumps) can reset learning.

**API access friction:** Low for own account (no review); **high for client accounts** — Business Verification (reported days to ~2 weeks), App Review per permission with screencasts of login + data display (top rejection cause, reported), working test credentials for reviewers, public privacy policy, annual Data Use Checkup, plus the 500-calls-in-15-days chicken-and-egg for Full tier rate limits. App Review timelines are not guaranteed by Meta in sources found; third parties report days to weeks, especially on resubmission — **treat timeline as unverified, plan weeks not days**.
**Capability vs MarketOS ads module:** Meta does bidding/audience/placement/creative combination. MarketOS should only set: campaign structure (consolidated, few ad sets), total budget envelope, cost-cap/min-ROAS derived from unit economics, exclusions that are business rules (existing customers, geography shipped to), creative set, and kill/scale decisions between campaigns. Minimum-ROAS / cost-cap is the native hook for MarketOS's profit cap — use it instead of external bid tweaking, with the caveat that tight caps can starve delivery/learning.
**Integration route:** (1) Own-account pilot: system-user token, `ads_read` first, then `ads_management` creating **paused** campaigns only. (2) Client work before Advanced Access: client grants MarketOS/Christian a role in their Business Portfolio and Christian operates in Ads Manager / via official Meta MCP under his own login — i.e. agency-operator model, not SaaS multi-tenant. (3) SaaS route only after Advanced Access + Full tier.
**Reliability:** Platform of record; rate limits and edit throttles (e.g. reported 30s between edits to one object, ≤4 budget changes/hour/ad set) punish chatty rule engines — batch decisions daily/weekly, which fits human approval anyway.
**Cost:** API itself free; ad spend is client's. No per-call fee found.
**ToS/policy risk:** Ad review, Special Ad Categories, data-use terms; automating spend changes without client consent is a trust/contract risk more than a ToS one. Never share system-user tokens across clients; one portfolio per client.
**Fit with human-approve + evidence gating:** Excellent if MarketOS creates paused drafts and a human unpauses/raises budgets. Evidence gate must include learning status: a verdict before ~50 events/week or with frequent edits is not evidence.

### 1.2 Google Ads API + Performance Max

**Verified facts**
- Developer tokens were sunset 9 Sep 2026 (multiple Dec 2026 sources; official access-levels page now describes Cloud-project access). Access levels per Google Cloud project: **Test** (test accounts, 15,000 ops/day, automatic on enabling API), **Explorer** (production, 2,880 ops/day, usually auto-approved; cannot use account creation/linking, user management, keyword/reach planning, billing, multi-party approvals), **Basic** (production, 15,000 ops/day; requires Explorer first + brand verification; automated review), **Standard** (unlimited ops; manual audit, typically 10 business days; Required Minimum Functionality + permissible-use limits apply). Official page read directly for this scout.
- PMax: Google AI across Search/YouTube/Display/Discover/Gmail/Maps; conversion/value Smart Bidding only; guidance: run new campaigns ≥6 weeks, avoid frequent budget/bid/status changes, provide ≥15 headlines + 5 descriptions, up to 20 images, logos, ≥1 video per orientation (else auto-generated video), audience signals + search themes. Learning status up to ~7 days after major changes; 1–2 weeks / a conversion cycle to stabilise after significant changes.

**API access friction:** **Lowest of the three for production reads/writes on accounts you can access** — Explorer/Basic are automated; no spend threshold found. Standard only needed at scale / for external-user tools, with RMF obligations (must implement required creation/management/reporting features for your permissible use — a real product-scope tax if MarketOS becomes a public tool).
**Capability vs MarketOS:** PMax owns channel mix, bidding, asset combination. MarketOS value: Merchant Center feed quality, asset supply (headlines/images/video), conversion-value correctness (profit-adjusted values, not just revenue), tROAS derived from margin, budget envelope, brand exclusions/search themes, and kill/scale between PMax/Search/Shopping. Note PMax cannot manually pause channels — audit must not promise channel-level control.
**Integration route:** Google Cloud project → Explorer → Basic; OAuth per client account (client grants access to their Google Ads account; manager account optional now). Use `validate_only` / paused creation + human enable. GAQL reporting for audits.
**Reliability:** Mature API, versioned (v26 reported Oct 2026); quota is operations/day, ample for audit-scale use at Basic.
**Cost:** API free; spend is client's.
**ToS/policy risk:** RMF/permissible-use at Standard; conversion tracking consent (EEA Consent Mode v2 if applicable); trademark/brand bidding rules are client-policy, not API, issues.
**Fit:** Excellent. Google's own MCP (below) is deliberately near-read-only, which aligns with human-approve; direct API writes should mimic that restraint.

### 1.3 TikTok Marketing API + Upgraded Smart+

**Verified facts**
- Marketing API v1.3 at business-api.tiktok.com; Reporting API v2.0 launched 23 Oct 2026. Two reviews before first call: developer registration (company email domain + matching company website; individuals effectively blocked) then per-app review (TikTok says ~3 business days developer, 2–3 business days app; one integrator reports 1–2 months in practice — **timeline unverified/contested**). Advertiser authorisation yields a long-term non-expiring token. Sandbox shut down 1 Dec 2026 — test in production test accounts.
- **Breaking change 1 Jan 2027:** `/campaign/create/` etc. stop creating non-Search Legacy Manual Flow Sales/App Promotion/Lead Generation campaigns; new code must use Upgraded Smart+ endpoints. Any MarketOS TikTok code written to legacy endpoints is already obsolete.
- Smart+ guidance: ≥6 creative assets, daily budget 10× historical CPA minimum (30× with target CPA/min ROAS), hard floors >US$50/day campaign, >US$20/day ad group, leave alone 7 days (~25 results to settle, reported), then bid changes ≤15% every 2 days, budget raises ≤30–40% per step. Active Smart+ campaign quota per account tied to spend history.

**API access friction:** Medium-high: company-domain/website requirement is a real gate for a solo operator without a registered business presence; review timeline uncertainty; quota on active Smart+ campaigns.
**Capability vs MarketOS:** Smart+ rotates/mixes creatives, targets, allocates budget, can auto-add creatives (check who approves new ones — evidence/brand risk). MarketOS value is creative supply at volume, hook testing discipline, profit-capped budget envelope, and cross-platform allocation. TikTok is creative-led: without ≥6 genuinely different videos, Smart+ has nothing to optimise.
**Integration route:** Defer API build. Pilot via Ads Manager / TikTok's official MCP under client-granted access; build only on Upgraded Smart+ endpoints if TikTok becomes a paid channel for a client.
**Cost:** API free; spend client's; practical test floor US$50/day × 7 days = US$350 per test cycle before learning guidance is even approached.
**ToS/policy risk:** Creative auto-generation/translation toggles, music/UGC rights, health/finance claim policies; non-expiring tokens are a security liability — store per-client, revocable, never in repo.
**Fit:** Good for human-approved envelope + creative verdicts; poor fit for small budgets or single-creative tests.

### 1.4 Official ads MCP servers (verified existence, Dec 2026)

- **Meta Ads MCP:** official, hosted at `mcp.facebook.com/ads`, open beta since 29 Apr 2026, read/write (campaigns, budgets, catalog, insights, diagnostics; ~29 tools reported); **new entities created paused by default**; own-account use via Business OAuth; managing other businesses requires app review / Advanced Access on `ads_mcp_management` (reported July 2026 update). Free in open beta (reported).
- **Google Ads MCP:** official open-source `googleads/google-ads-mcp` (PyPI `google-ads-mcp`, v0.0.6 on 2 Nov 2026), self-hosted; GAQL reporting + guarded asset/label writes with propose-and-confirm; **cannot create/modify/pause campaigns, budgets or bids** by design. Free; needs Cloud project with Ads API access.
- **TikTok for Business MCP:** official hosted server reported (~400 tools, sign-in renewed every 30 days, 6 req/s/tool — from a third-party MCP listing, **unverified against TikTok docs in this scout**); announced May 2026 per roundups.
- Unofficial MCP servers also exist (e.g. TikTok Ads MCP by AI-Shopping-Feeds on Glama, requiring your own developer app). Prefer official; unofficial = credential risk + breakage on the 1 Jan 2027 TikTok change.

**Implication:** For agent-run audits, official MCPs are the fastest read/diagnose path and Meta's paused-by-default creation matches MarketOS's safety posture. They do not remove app-review friction for multi-client SaaS, and Meta MCP write tools must sit behind MarketOS's approval gate, not be exposed raw to an autonomous agent.

---

## 2. Third-party optimisers

Common pattern: spend-tiered pricing, rules/automation on top of platform APIs. All of them duplicate what MarketOS claims as its ads module (rules: pause if ROAS < X, scale if > Y). Buying one for a client is legitimate; building MarketOS to compete with them feature-for-feature is not. None removes platform app-review friction for MarketOS itself — they already have their own approvals, which is precisely their value.

| Tool | Verified / reported facts | Cost (Dec 2026 sources) | Fit for MarketOS |
|---|---|---|---|
| **Madgicx** | Meta-first AI ads platform: automated rules, daily AI audit/recommendations prepared for approval, creative tools, reporting; claims 200k+ advertisers (vendor claim). Tracking Pro add-on reported US$49/mo per account. | From US$45/mo (<US$1k spend), US$99 >US$1k, up to US$329/mo at US$20–30k spend; 7-day trial, no free plan. | Closest competitor to MarketOS's Meta module. Useful as benchmark / client-funded stopgap. Do not bundle: at audit price 7,500–25,000 MXN, even US$45–129/mo is a material recurring cost that must be client's. Human-approve workflow aligns well. |
| **Birch (formerly Revealbot, also styled Bïrch)** | Rules engine across Meta, Google, TikTok, Snapchat; bulk launching, custom metrics, AI-drafted rules. Revealbot rebranded to Birch; revealbot.com redirects to bir.ch (reported). | Essential US$49/mo (reports/alerts, **no automated rules**), Pro US$99/mo (rules) up to US$10k spend; annual ~US$45/US$91; 14-day trial. | Best cross-platform rules benchmark. If a client wants unattended rules, sell Birch + MarketOS verdict layer rather than building a rules engine. Rules that auto-spend conflict with human-approve unless configured alert-only / approval-required. |
| **Optmyzr** | Deep PPC toolkit (Google, Microsoft, Amazon, Meta, LinkedIn): rule engine, scripts, audits, budget tools; G2 4.7/5 reported; steep learning curve. | Essentials US$299/mo monthly / US$209 billed annually, up to US$25k spend / 25 accounts; higher bands to US$449/US$314 at US$150k. 14-day trial. | Search-specialist tool; overkill and overpriced for MarketOS's ecommerce audit clients. Relevant only if MarketOS pivots to PPC agency work. |
| **Smartly.io** | Enterprise creative + media + intelligence suites across Meta/Google/TikTok/Pinterest/CTV; template creative versioning at scale. **No published pricing** (pricing URL 404 reported). | **Reported/unverified:** ~2–5% of managed spend, monthly minimum ~US$4,000–5,000, median contract ~US$90,000/yr (Vendr buyer data via third party), annual contracts. | Not applicable at MarketOS scale. Cite in audits only to show enterprise ceiling. Any figure quoted to a client must be labelled reported, not a quote. |
| **Metadata.io** | B2B paid-media automation (LinkedIn, Facebook, Google), AI experimentation. Vendor publishes no prices. | **Reported/unverified:** entry from ~US$3,950/mo, Scale ~US$5,650/mo (third-party reports). | Wrong segment (B2B/ABM) and wrong price class. Exclude. |

**Reliability/ToS note for all:** they operate via platform APIs under their own approvals; client grants them account access — data-sharing/consent must be in the client contract. Their automation can reset platform learning if rules edit too often; MarketOS audit should check rule frequency against learning guidance.

---

## 3. Attribution / analytics

### 3.1 Triple Whale
Shopify-centred attribution + analytics: Triple Pixel first-party tracking, multi-touch attribution (paid), profit/creative reporting, BI dashboards/SQL, Moby AI analyst; Enterprise adds MMM/incrementality/GeoLift. Pricing restructured repeatedly since late 2025; Dec 2026 sources converge on: Free (first/last-click, 12-month lookback), **Foundation from US$219/mo, Automate from US$749/mo, priced by annual GMV, 12-month subscriptions**, Enterprise quote-only (suggested ≥US$10M GMV). Vendor pricing page itself shows no dollar figures in several reads — treat US$219/US$749 as Shopify App Store entry points, not quotes.
**Fit:** Default recommendation *for a Shopify client who will pay for it themselves* and wants one dashboard. Not a MarketOS dependency: building audits that require Triple Whale excludes non-Shopify clients and adds a 12-month contract to a one-off audit. MarketOS should be able to *read* its exports if client already has it. Attribution models are still modelled, not ground truth — evidence gate should triangulate with platform + GA4 + store revenue.

### 3.2 Northbeam
Multi-touch + view-through attribution, MMM and incrementality (GA April 2026 reported) in one product, platform-agnostic. **Starter from US$1,500/mo** (Shopify brands <US$1.5M/yr ad spend / <US$250k/mo media in different sources), Professional from ~US$3,500/mo (one source ~US$2,500 — **unverified variance**), Growth/Enterprise custom; priced by pageviews/spend; no free tier.
**Fit:** Only for clients spending roughly ≥US$50k/mo on ads who dispute platform numbers. Absurd as a MarketOS-bundled cost vs a 7,500–25,000 MXN audit. Mention as escalation path, never as prerequisite.

### 3.3 GA4 (Google Analytics 4)
Standard GA4 **free, no event cap stated**; limits: exploration sampling >10M events/query, event-data retention 2/14 months, BigQuery daily export 1M events/day, Data API 200,000 tokens/day/property. Analytics 360: quote-only annual contract (reported from ~US$50,000/yr — unverified), 2M Data API tokens/day, up to 50-month retention, SLAs.
**Fit:** **Default analytics layer for every audit.** Free, client-owned, Data API + BigQuery export give MarketOS an evidence source independent of ad platforms. Caveats: consent-mode/thresholding, modelled data, last-click-ish channel bias — label it as one witness, not truth. Official GA4 MCP server also reported (v1.1.0, Dec 2026 roundup).

### 3.4 Segment (Twilio)
Customer-data pipeline: collect once, route to 400–700+ destinations incl. Meta CAPI cloud-mode destination. Free 1,000 MTUs; **Team from US$120/mo (10k MTUs), ~US$575/mo at 50k MTUs** (Dec 2026 sources); full CDP/identity resolution custom.
**Fit:** Engineering-led clients already standardised on Segment: consume their event stream. MarketOS should not impose Segment on an ecommerce audit client — MTU pricing punishes anonymous traffic and it solves a problem Shopify native integrations already solve free.

### 3.5 PostHog (open source)
Product analytics + session replay + feature flags/experiments/surveys. Cloud free allowance 1M events + 5,000 recordings + 1,500 survey responses/mo, then usage-based, no per-seat fees. **Licence: MIT for core, `ee/` directory under separate commercial licence (open core).** Self-hosting free but heavy (hobby deploy reported 4 vCPU / 16GB RAM; vendor suggests self-host only for small traffic).
**Fit:** Good for MarketOS's *own* product analytics and for client landing-page funnel/replay evidence if client already uses it. Not an ads-attribution replacement. MIT core is vendorable; do not copy `ee/` code. Prefer cloud free tier over self-hosting ops burden.

### 3.6 Metabase (open source)
BI dashboards over your own database, SQL + query builder, 20+ sources. **Licence: AGPL-3.0 core, `enterprise/` under commercial licence.** Open Source edition free self-hosted unlimited users; Cloud Starter US$100/mo (US$90 annual, 5 users), Pro US$575/mo (US$517.50 annual, 10 users) — Dec 2026 reads.
**Fit:** Strong candidate for client-facing audit dashboards *if* MarketOS stores evidence in Postgres: self-host OSS internally, share exports/screenshots. **AGPL caution:** modifying Metabase and offering it to clients over a network triggers source-sharing obligations for the modified work; unmodified internal use / separate-process deployment is the safe pattern — get licence advice before embedding it in a paid multi-tenant product. Do not vendor/fork it into MarketOS codebase.

---

## 4. Server-side tracking

### 4.1 Meta Conversions API (CAPI)
Meta charges no fee for CAPI itself. Routes: **Shopify Facebook & Instagram channel (free, Enhanced/Maximum data sharing = server events + dedup handled by Shopify)** — recommended default for Shopify; Meta-enabled one-click CAPI (free, pixel-forwarding); CAPI Gateway (cloud fees; Stape-hosted from US$10/mo/pixel, own-cloud from ~US$30/mo reported); direct integration (Meta estimates 2–4 weeks dev + maintenance). Key nuance: Gateway/one-click only forward events the pixel already fired — they cannot recover ad-blocked purchases; Shopify's native channel sends purchases from Shopify servers, which is what closes the gap. Dedup via shared `event_id`; identifiers SHA-256 hashed; Event Match Quality is the diagnostic.
**Fit:** **Non-negotiable audit checklist item, free route first.** No Advantage+ verdict is credible without pixel + CAPI deduplicated. MarketOS should verify (Events Manager test events, EMQ, dedup) rather than build tracking infrastructure. Same logic applies to TikTok Events API / Google enhanced conversions — use platform-native Shopify integrations first (general principle; TikTok/Google specifics not separately priced in this scout).

### 4.2 Stape
Managed server-side GTM hosting: Free 10k requests/mo; **Pro US$20/mo (US$17 annual) 500k requests; Business US$100/mo (US$83 annual) 5M; Enterprise US$200/mo (US$167 annual) 20M** (Dec 2026 sources). Also hosts CAPI Gateway US$10/mo/pixel. One incoming event fanned out to GA4/Meta/TikTok counts as one request. Someone still has to build/maintain sGTM tags.
**Fit:** Right tool *when* a client needs multi-platform server routing beyond native integrations (headless, multi-domain, custom events) and has/buys GTM expertise. For a standard Shopify audit it is US$17–20/mo of client cost plus maintenance liability — recommend, don't bundle or operate silently. Self-hosted sGTM on Cloud Run reported ~US$120/mo for 3 instances — Stape is cheaper at audit scale.

---

## 5. Listing / SEO generation

| Tool | Facts (Dec 2026) | Cost | Fit |
|---|---|---|---|
| **Shopify Magic** | AI product descriptions/copy inside Shopify admin, tone controls, review-before-publish; included with Shopify plans, not sold separately. Shopify Basic reported US$29/mo annual / US$39 monthly, Grow US$79, Advanced US$299. | Included | **Default for Shopify clients.** Zero marginal cost, zero integration. MarketOS audit can check Magic output quality/claims instead of generating copy externally. Generic output risk on high-ticket items — human edit. |
| **Jasper** | Brand-voice marketing copy (ads, email, SEO drafts); no Shopify publish (copy-paste). | Pro US$59/seat/mo annual, US$69 monthly; Business custom. | Only if client team already pays. MarketOS's existing LLM subscriptions cover this; a Jasper seat is duplicate spend. |
| **Copy.ai** | Sales/marketing copy workflows; free plan reported in some sources, none in others — **unverified**. | From US$24/mo annual / US$29 monthly (Chat/Starter; some sources US$36 annual — variance noted). | Same verdict as Jasper: commodity, don't integrate. |
| **Surfer SEO** | On-page content scoring vs ranking pages, briefs, AI-visibility tracking. | From US$49/mo billed yearly (Discovery), Standard US$99, Pro US$182 reported. | Legitimate *client-funded* add-on if audit scope includes SEO content. Not needed for product-listing generation. Scores are correlational — don't present as ranking guarantee. |
| **Frase** | SERP research → briefs → draft optimisation, AI tracking. | Starter US$39–55/mo annual across sources (**variance, unverified exact**), Professional ~US$103–127. | Same as Surfer; pick at most one, client-paid, only for content-led engagements. |

**Policy risk (all copy tools):** generated claims (health, earnings, before/after, competitor comparisons) can trigger ad-account policy strikes and consumer-protection issues in MX/US. Human review + claim substantiation must be in MarketOS's gate, whoever generated the text. SEO bulk-generated pages risk search-engine spam policies — quality/evidence gate applies.

---

## 6. Price / economics adjacent: Keepa

Amazon price-history database + API: price history to 2011, sales rank, offers, stock, Buy Box. Free charts/alerts; **Keepa Pro €29/mo (€290/yr)** incl. 1 API token/min; **API Starter €49/mo (20 tokens/min), Developer €459 (250), Business €2,499 (2,000), Enterprise €11,099 (10,000)**, custom rates; 1 token/product lookup, 10/keyword search, 50/best-seller list, 6/page of live offers; tokens expire after 60 min; billed in euros only, API prices net of VAT; 11 Amazon marketplaces; hosted MCP connector included on API plans (reported). No free API trial.
**Fit:** Useful evidence source *only* when the audit question is Amazon price/rank history (e.g. validating a product's price stability before dropshipping it, or Amazon-channel clients). €49/mo is again client-funded or a deliberate MarketOS research subscription amortised across audits — decide explicitly. Not a general ecommerce price tracker (Amazon only). Check marketplace coverage for Amazon MX specifically before promising MX data — **not verified in this scout**.

---

## 7. Open-source marketing analytics worth vendoring (licence-checked)

| Project | What | Licence | Status (Dec 2026 sources) | Vendor verdict |
|---|---|---|---|---|
| **Google Meridian** | Bayesian MMM, geo-level, incrementality calibration (GeoX) | **Apache-2.0** | GA 29 Jan 2025; v2.3.0 16 Dec 2026 reported; Python 3.11–3.13, GPU recommended; needs ≥2 yrs weekly geo or 3 yrs national data | Vendorable licence-wise; **useless at audit scale** (data requirements). Future enterprise offer only. |
| **Meta Robyn** | MMM, ridge regression + Nevergrad, Prophet seasonality | **MIT** | CRAN 3.12.1, 2 Jul 2025; main branch quiet since mid-2025 in some reads (contested); R, Python beta needs R; ≥2 yrs weekly data | MIT is clean, but R dependency + stale-release risk + data needs = do not build on it now. |
| **PyMC-Marketing** | Bayesian MMM + CLV models | **Apache-2.0** | v1.5–1.6.1 Dec 2026 reported; Python 3.12+ | Same data-scale verdict as Meridian; cleanest Python option if MMM ever becomes a paid offer. |
| **PostHog core** | Product analytics/replay/flags | **MIT** (`ee/` commercial) | Active, ~41k stars reported | Use cloud; vendor core only with `ee/` excluded. |
| **Metabase core** | BI dashboards | **AGPL-3.0** (`enterprise/` commercial) | Active, ~50k stars reported | Run unmodified as separate service; do not fork/embed into proprietary MarketOS without legal review. |
| **Google Ads MCP** | Official ads MCP server | Open source (repo licence not separately verified in this scout — **check before vendoring**) | v0.0.6, 2 Nov 2026 | Run as-is; verify licence file before copying code. |
| Apache Superset / Lightdash | BI alternatives mentioned in sources | Apache-2.0 (Superset, reported) | — | Mentioned only; not scouted in depth. Superset's Apache-2.0 is more embed-friendly than Metabase AGPL if embedding becomes a requirement — verify before use. |

**General rule:** MMM/incrementality tooling (Meridian/Robyn/PyMC, Northbeam, Triple Whale Enterprise) all require spend/history volumes MarketOS audit clients won't have. Selling MMM to a client spending a few hundred MXN/day would be overselling — the evidence gate should explicitly refuse it.

---

## 8. Ranked recommendations

1. **Meta (own/client-granted access) + Advantage+ sales, paused-draft creation, human unpause** — primary paid-social route; start Advanced Access/Business Verification process early *only if* multi-client SaaS is a real roadmap item, because it is the long pole.
2. **Google Ads API Explorer→Basic + PMax/Search reporting via GAQL / official Google MCP** — lowest friction, best audit evidence; profit-adjusted conversion values + tROAS from margin is MarketOS's real lever.
3. **GA4 free + Shopify native Meta CAPI (Maximum) + platform reporting triangulation** — zero-cost evidence stack for every audit; verify dedup/EMQ before any ROAS verdict.
4. **Official MCP servers (Meta/Google, TikTok if verified) behind MarketOS approval gate** — agent-operated read/diagnose now; no raw write access for autonomous agents.
5. **Shopify Magic for listing copy; MarketOS LLM + human claim review for ad copy** — no copy-SaaS integration.
6. **Client-funded, only when scope demands:** Birch Pro (US$99/mo rules) or Madgicx (US$45+/mo Meta) instead of building rules; Triple Whale Foundation (US$219/mo) for Shopify clients who want attribution dashboards; Stape Pro (US$17–20/mo) for non-native server tracking; Surfer *or* Frase for SEO content engagements; Keepa API Starter (€49/mo) for Amazon price-history questions.
7. **Defer/reject:** TikTok API build (until a client pays for TikTok and creative volume exists; then Upgraded Smart+ endpoints only), Optmyzr, Smartly, Metadata.io, Northbeam, Segment-as-requirement, MMM libraries, Metabase/PostHog self-hosting as client infrastructure.

## 9. Smallest live test — implications

- **What a small test can prove:** account access, tracking (pixel+CAPI dedup, GA4 purchase), paused campaign creation via API/MCP, approval gate blocks spend until human acts, reporting pulls correct spend/conversions, kill switch pauses within minutes.
- **What it cannot prove at 100–200 MXN/day:** ROAS, CPA stability, Advantage+/PMax/Smart+ superiority, kill/scale thresholds. Meta needs ~50 events/week/ad set (budget ≈ CPA×50/7/day); TikTok Smart+ floor >US$50/day and 10×CPA/day guidance; PMax wants ≥6 weeks. A test below these floors that still issues a scale/kill verdict violates MarketOS's own evidence gating.
- **Honest smallest *verdict-grade* test:** one consolidated Advantage+ sales campaign (or one PMax asset group), budget sized from break-even CPA × 50 / 7 per day for ≥7 days (Meta) with ≥6–10 creatives, no mid-flight edits, pre-registered kill/scale thresholds from unit economics, human approves launch and every budget change (≤~20–30% steps). If client won't fund that, sell the audit as *readiness + plumbing + economics*, explicitly not a performance verdict.
- **Safety defaults:** create paused, account spend caps where available, daily spend alert, named human owner of the unpause click, token storage per client, rollback = pause (not delete, to preserve evidence).

## 10. What NOT to build

- Bidding engines, audience/placement optimisers, creative-rotation logic — platform Advantage+/PMax/Smart+ own this with better signals.
- A cross-platform rules engine to compete with Birch/Madgicx — recommend/client-fund them instead; MarketOS keeps verdict + approval layer.
- Attribution modelling / MMM / incrementality as a product — data volumes don't exist at audit scale; use GA4 + platform + store-revenue triangulation and label uncertainty.
- Server-side tracking infrastructure — use Shopify native CAPI / platform integrations; Stape only as client-funded exception.
- Listing/SEO generation as a standalone product — commodity (Magic included; LLMs already subscribed).
- Legacy TikTok campaign endpoints (dead 1 Jan 2027), unofficial MCP servers with client credentials, or any auto-spend path that bypasses human approval — including third-party rules configured to auto-scale.

---

## Sources (accessed 2026-12-29)

Platform APIs / automation:
- Meta Marketing API access tiers & App Review — https://superclerk.com/meta-ads-api/access/ ; https://uplads.com/guides/meta-marketing-api ; https://verapli.com/guides/meta/marketing-api ; https://www.docs.popmcp.com/docs/integrations/meta-ads/
- Advantage+ sales / learning phase — https://ecomtoro.com/blog/meta-advantage-plus-sales-campaigns-product-test ; https://scalecomerce.com/guides/meta-ads-automation/
- Google Ads API access levels (official, read directly) — https://developers.google.com/google-ads/api/docs/api-policy/access-levels ; developer-token sunset context — https://www.detectiveppc.com/blog/google-ads-api-access-levels ; https://adchestra.com/blog/how-to-get-a-google-ads-developer-token/
- Performance Max guidance (official) — https://support.google.com/google-ads/answer/14104997
- TikTok Marketing API / Smart+ / 1 Jan 2027 change — http://bundle.social/blog/tiktok-ads-api ; https://www.tryadeli.com/blog/tiktok-ads-api ; https://adgent.app/tiktok-legacy-manual-flow-2027 ; https://buzzvideo.ai/blog/tiktok-smart-plus-campaigns ; https://muzer.ai/company/tiktok-smart
- Official ads MCP servers — https://ppc.io/blog/ads-mcp-google-vs-meta ; https://www.whathead.com/compare/official-ad-platform-mcp-servers ; https://walma.ai/en/guides/mcp/best-mcp-servers-for-advertising ; https://growthmarketer.com/blog/meta-ads-mcp-google-ads-mcp/ ; unofficial TikTok MCP listing — https://glama.ai/mcp/servers/AI-Shopping-Feeds/tiktok-ads-mcp

Optimisers:
- Madgicx / Birch / Optmyzr pricing — https://www.aeolists.com/blog/best-ad-management-software-for-media-buyers/ ; https://www.adflint.com/best/ai-ad-management-software ; https://www.wplegible.com/blog/best-advertising-automations/
- Smartly / Metadata.io (reported pricing) — https://adbot.ai/blog/smartly-io-pricing ; https://withnation.ai/blog/smartly-io-pricing-real-costs-plans-cheaper-alternatives ; https://www.softforja.com/blog/best-ai-platforms-for-b2b-digital-advertising/

Attribution / analytics / tracking:
- Triple Whale / Northbeam — https://www.aeolists.com/blog/best-attribution-software-for-ecommerce/ ; https://mbuzz.co/articles/best-attribution-tools-ecommerce ; https://marketingskillstore.com/blog/best-triple-whale-alternatives
- GA4 / 360 limits & pricing — https://crispstats.com/blog/google-analytics-pricing ; https://www.analyticsvs.com/compare/google-analytics-4-vs-google-analytics-360/
- Segment / Stape — http://pocketsquare.io/blog/best-server-side-tracking-tools/ ; https://www.vyg.ai/compare/best-meta-capi-and-server-side-tracking-platforms ; https://itechut.com/blog/server-side-tracking-gtm-vs-posthog-vs-plausible-2026/
- Meta CAPI routes/costs — https://ispixelworking.com/guides/general.server_side_not_detected/generic ; https://goodnumbers.io/guides/meta-capi-gateway-shopify/ ; https://pageoneformula.com/how-to-set-up-meta-conversions-api-on-shopify/
- PostHog / Metabase licence & pricing — http://thesaaszoo.com/compare/metabase-vs-posthog ; https://www.bluenoseanalytics.com/blog/best-open-source-saas-metrics-dashboards/ ; https://zeroraised.com/blog/open-source-alternatives-to-saas-for-bootstrapped-startups

Listing/SEO, Keepa, open-source MMM:
- Shopify Magic / Jasper / Copy.ai / Surfer / Frase — https://www.runoctopus.com/comparisons/best-ai-content-tools-for-shopify ; https://www.hertiv.com/blog/best-ai-copywriting-tool-for-ecommerce-product-descriptions ; https://cortexwren.com/blog/best-ai-copywriting-tools-for-ecommerce/
- Keepa API/Pro pricing — https://busyless.space/seo-apis/amazon-scrapers/keepa ; https://sellersonar.com/blog/compare/keepa-pricing/ ; https://revenuegeeks.com/software/keepa/api
- Meridian / Robyn / PyMC-Marketing licences & status — https://aboutmartech.com/blog/meridian-vs-robyn-vs-pymc-marketing/ ; https://lowob.com/research/meta-robyn-vs-google-meridian-vs-paid-mmm/ ; https://growth-onomics.com/open-source-marketing-mix-modeling-tools/

*Unverified items are flagged inline. Vendor pricing pages for Triple Whale, Smartly and Metadata.io do not publish the figures attributed to them in secondary sources; re-check before quoting any price to a client.*


---

# MarketOS Scout 04 — Customer Intelligence + Sales Automation + Digital Products + Profit/Economics

**Access date for all sources: 2026-12-29.** Prices are USD list prices as reported Dec 2026 unless noted. FX reference 2026-12-29: ~19.90 MXN/USD, so Christian's ~2,000–2,500 MXN/mo AI-subscription budget ≈ **US$100–126/mo total** [S-FX]. That single fact decides most of this cluster: MarketOS cannot *buy* this stack; it must (a) emulate the analysis layer with its own agents on client-exported data, (b) recommend/install client-paid SaaS during audits/sprints, and (c) self-host only where licence + ops cost truly fit.

**Evidence standard:** "Verified" = vendor page/docs or multiple Dec-2026 reads of vendor pricing agreeing. "Reported" = third-party Dec-2026 reads of vendor pages. "Unverified/conflicting" is flagged inline — several vendors changed pricing models in 2026 and secondary sources disagree. No hands-on testing was done; reliability ratings are maturity/install-base proxies, not uptime measurements (uptime: unverified for all).

## Executive verdict

1. **Sell analysis, not seats.** The audit/consulting offer (all businesses running ads, not only ecommerce) should be: VOC/review mining + support-ticket theme audit + email/CRM flow audit + unit-economics/profit-stack audit, run by agents on exports the client provides, human-QA'd. Marginal cost ≈ existing AI subs. Every SaaS below is a *client-paid implementation recommendation*, not a MarketOS cost.
2. **Cheapest credible client stack (Shopify):** Judge.me $15/mo flat + Klaviyo from $20–25/mo + BeProfit free–$29/mo or Lifetimely $49/mo + Gorgias AI only if ticket volume justifies per-resolution fees. Total can stay under ~US$100/mo for a small store — i.e. one client's stack ≈ Christian's whole budget, confirming client-pays.
3. **Do not build:** a helpdesk, a review-collection widget, an email/SMS sender, a cold-email sequencer/warmup pool, a digital-product checkout/MoR, a price-testing engine, or an attribution pixel. All are commoditized, deliverability/compliance-heavy, or both.
4. **Build/emulate:** (i) VOC miner over exported reviews/tickets (themes, aspect sentiment, verbatim bank, ad-copy angles); (ii) profit/unit-economics calculator + "profit stack advisor" (fee leakage, break-even ROAS/CPA, price-test design); (iii) flow/CRM audit checklists with agent drafting + human approval; (iv) competitor price *snapshots* for audits (manual/agent-collected, cited, dated — not a monitoring SaaS).
5. **Hard warnings:** Lemon Squeezy is **closed to new sign-ups and shuts down 2027-03-31** (vendor docs, verified) — do not recommend/build on it. Cold outreach (Apollo/Instantly/Smartlead/Clay) carries real domain-reputation and spam-policy risk; Gmail/Yahoo require <0.3% spam-complaint rate for all senders. Siena/Yuma/Attentive/Polar/Triple Whale Automate are enterprise-priced — audit talking points only.

---

## 1. Support / VOC AI

Per-resolution pricing is now the norm; definitions of "resolved" differ and are not comparable head-to-head [S1][S2][S3].

### Gorgias AI Agent
- **Verified/reported:** $0.85–$1.00 per automated interaction by plan ($0.90 annual/$1.00 monthly reported), $1.50 overage; bundled interactions 30 (Starter/Basic) / 190 (Pro) / 530 (Advanced); plans reported $40/mo Starter (50 tickets) to $1,430/mo Advanced (5,000) monthly billing; **each AI interaction also consumes a helpdesk ticket** — double meter [S1][S2][S3]. Shopify-centric; one Dec-2026 source says AI Agent is Shopify-only [S2] (scope: reported, verify per client platform).
- **Capability vs MarketOS:** Live support automation (order changes, returns, discounts in chat) — MarketOS customer-intelligence module should *audit* ticket themes/deflection opportunities, not resolve tickets itself.
- **Integration:** SaaS + API; developer docs show OAuth2 apps, Integrations/Customers/Tickets APIs, webhooks [S-API]. Route: **recommend/install for client; read tickets via API/export for VOC audit**.
- **Reliability:** Mature ecommerce helpdesk (proxy). **Cost vs budget:** Even Starter+AI can exceed budget at volume; client-pays only. **Lock-in/ToS:** Ticket-volume pricing + double meter; export terms unverified. **Audit fit:** High — "support deflection + VOC" audit line item; agent analyzes, human approves macros/AI guardrails.

### Intercom Fin
- **Reported:** $0.99/outcome (resolution or configured procedure handoff, max once/conversation; voice $1.99); seats Essential $29 / Advanced $85 / Expert $132 per seat/mo annual; can run in front of an existing helpdesk (Zendesk/Freshdesk/HubSpot/Salesforce) with $49/mo minimum / 50 outcomes [S1][S2][S3]. One source reports Salesforce completed acquisition of Fin (formerly Intercom) 2026-09-10 — **reported, verify before citing to clients** [S1].
- **Capability:** Best general (non-Shopify-only) support agent; relevant for non-ecommerce audit clients. **Route:** client SaaS; MarketOS reads exports. **Cost:** $49 minimum alone ≈ 40–50% of Christian's budget — client-pays. **Lock-in:** Outcome definition (silence = resolution) can inflate bills; ownership-change renewal risk if acquisition report is true. **Audit fit:** High for service businesses; recommend only with volume math.

### Zendesk AI
- **Reported:** Suite Team $55, Suite Professional $115/agent/mo annual (Support Team $19); AI $1.50/committed or $2.00 PAYG automated resolution; only 5–15 included resolutions/agent/mo; Copilot add-on $50/agent/mo; since 2026-05-18 only "verified" resolutions draw allowance [S1][S2][S3]. Zendesk acquired Forethought, completed 2026-03-26 (reported) [S2].
- **Capability:** Enterprise helpdesk AI; overkill for most audit clients unless already on Zendesk. **Route:** client SaaS only. **Cost:** Highest per-resolution here; seats+Copilot+resolutions stack. **Lock-in:** High (helpdesk migration). **Audit fit:** Medium — assess existing Zendesk estates; rarely recommend net-new to SMBs.

### Siena AI
- **Conflicting/unverified pricing:** No public rate card on siena.cx/pricing in late-Dec reads (custom: platform + per-agent usage + deployment) [S4]; third-party reviews report $750/mo platform + $0.90/automated ticket [S4][S5]. Treat $750+$0.90 as **unverified**.
- **Capability:** CX agents across support/shopping/social/QA/VOC with brand-voice layer; "Ask Siena" VOC insight is the closest analogue to MarketOS customer intelligence [S5]. **Route:** emulate the VOC insight layer; do not buy. **Cost:** ~$750/mo ≈ 6–7× budget. **Lock-in:** Quote-based, implementation terms unverified. **Audit fit:** Concept benchmark for VOC deliverable design; not a client recommendation below enterprise volume.

### Yuma AI
- **Reported:** Annual plans Starter $14,400/yr (~12,000 resolutions, ~$1.20 ea), Growth $40,000/yr, Scale $90,000/yr; 12-mo commitment; monthly-plan overage $1.50/ticket; bills only full resolutions, escalations free; plugs into Gorgias/Zendesk/Gladly [S4][S5].
- **Capability:** Clean outcome pricing for high-volume DTC support. **Route:** client SaaS at scale only. **Cost:** $1,200/mo equivalent minimum — ~10× budget. **Lock-in:** Annual upfront commitment. **Audit fit:** Low for SMB audits; useful price anchor to show why agent-run VOC/support audits are cheaper first step.

### HubSpot Customer Agent (cross-listed from CRM)
- **Verified (vendor):** From 2026-04-14, $0.50/resolved conversation (50 HubSpot Credits); Prospecting Agent $1/lead recommended; Pro/Enterprise only; vendor claims 65% resolution across 8,000+ customers [S-HS]. Cheapest published per-resolution rate here, but gated behind Pro/Enterprise seats (seat price: see §4).
- **Fit:** If client already on HubSpot Pro, this is the support-AI recommendation; MarketOS audits knowledge-base coverage first. **Lock-in:** CRM-ecosystem lock-in; "resolved" = no human pickup within 72h (reported) [S-HS2].

## 2. Review mining / collection

Collection is a solved, cheap Shopify-app problem; *mining* (themes → product/ad decisions) is where MarketOS agents add value. Dedicated VOC analytics suites are enterprise-priced: Thematic from $25,000/yr, MonkeyLearn from $299/mo **per feature**, Chattermill/Enterpret quote-based (Enterpret figures conflict: $250/mo Growth in one Q4-2026 read vs $120,000/yr AWS listing in another — unverified) [S-VOC]. **Emulate, don't buy.**

### Judge.me
- **Reported (Dec-2026 Shopify listing reads):** Free unlimited reviews (photo/video, widgets, Google snippets, importer); Awesome **$15/mo flat at any order volume** adds AI replies/summaries, 130+ integrations (incl. Klaviyo, Gorgias), Q&A, Google Shopping; ~51k App Store reviews, 5.0 [S6][S7][S8]. Shopify-only (reported since Jan 2026) [S6].
- **Route:** **Default client recommendation** + API/export for mining (REST API to reviews/reviewers/widgets reported [S-API]). **Cost:** $15 ≈ 12–15% of budget — still client-pays, but the only review tool that *could* fit a MarketOS demo store. **Lock-in:** Low (flat price, importer/exporter; verify export completeness). **Audit fit:** Excellent — install + agent mines verbatims for ad angles/FAQ/objections.

### Okendo
- **Reported:** Free ≤50 orders/mo; Essential $19 (≤200), Growth $119 (≤1,500, adds AI summaries/keywords, Q&A), Power $299 (≤3,500); reviews+surveys+quizzes+loyalty+referrals suite [S6][S7][S8].
- **Fit:** Design-led Shopify brands wanting surveys/quizzes (zero-party data for VOC). **Cost risk:** Order-band cliff ($19→$119 at order 201). **Route:** client SaaS; mine exports. **Lock-in:** Suite bundling.

### Yotpo
- **Reported:** Free ≤50 orders/mo; Reviews Starter from $15/mo scaling with volume (~$129/mo at ~1,000 orders in one Dec read), Pro from $119/mo scaling (~$379 at higher volume); loyalty/SMS/syndication suite [S6][S7][S8].
- **Fit:** Brands wanting reviews+loyalty+SMS one vendor. **Risk:** Complex scaling pricing, sales-led upsells (reported). **Route:** client SaaS only; audit fee leakage vs Judge.me flat rate — a concrete audit finding.

### Stamped
- **Conflicting pricing:** Shopify listing reads: $23/mo (≤200 orders), $99 (1,000), $199 (5,000), $399 (20,000), no free plan [S7][S8]; vendor pricing page reported as Reviews from $199/mo [S6][S7]. **Verify live before quoting.**
- **Fit:** Reviews+loyalty+NPS in one stack. **Route:** client SaaS; rarely first recommendation given Judge.me economics. **Lock-in:** Medium.

**Review-mining deliverable (build):** agent pipeline over Judge.me/Okendo/Yotpo/Google review exports: aspect themes (quality, sizing, shipping, support), sentiment by theme, verbatim bank mapped to ad hooks/landing FAQ, competitor review comparison (client-supplied or public-page snapshots with citations/dates; scraping ToS must be checked per source — do not bulk-scrape platforms that prohibit it).


## 3. Email / SMS AI

Deliverability baseline for all: Gmail/Yahoo require SPF or DKIM for all senders and **spam-complaint rate <0.3%** (aim <0.1%); bulk senders (~5,000+/day to Gmail) need SPF+DKIM+DMARC alignment + one-click unsubscribe honored ≤2 days; Gmail ramped enforcement Nov 2025 with rejections [S-SPAM]. Any MarketOS flow audit must check authentication + complaint rate before copy.

### Klaviyo (AI/Flows/Composer)
- **Reported Dec 2026:** Free ≤250 active profiles; Email from $20/mo, Marketing from $25/mo at 500 profiles (includes $5 mobile messages + $10 Composer AI usage reported); $150/mo at 10,000 profiles, $720 at 50,000; SMS/WhatsApp per-message on top (SMS add-on from $15/mo reported; per-message dollar billing since Jul 2026 reported) [S9][S10][S11]. Composer builds campaigns/audits flows from prompt with human approval [S10].
- **Capability vs MarketOS:** The retention engine MarketOS audits/designs flows for (welcome, abandon, post-purchase, winback) — do not rebuild sending. **Integration:** Strongest API here — verified developer docs: private-key/OAuth, scoped keys, OpenAPI/Postman, per-endpoint rate limits [S-API]. Route: **client SaaS + API read/audit; agent drafts flows, human approves in Klaviyo**.
- **Cost:** Entry fits a client budget; profile-based pricing auto-upgrades as lists grow — audit active-profile hygiene (suppression) as a savings finding. **Lock-in:** High once flows/profiles accumulate; export profiles/flows logic documented in audit. **Reliability:** Category leader (proxy).

### Omnisend
- **Reported:** Free 250 contacts/500 emails; Standard from $16/mo at 500 contacts (promotional $11.20 reads exist — basis varies); Pro from $59/mo (promotional $41.30 reads), SMS requires Pro for accounts created on/after 2026-05-04; US SMS ~$0.007–0.009; AI agents for forms/chat insights/dynamic content/recommendations; personalized send-time/content from ~$5/mo add-ons [S9][S10][S11].
- **Fit:** Value alternative for smaller Shopify stores; cheaper SMS than Klaviyo at volume (reported). **Route:** client SaaS. **Lock-in:** Medium. **Audit fit:** Recommend when Klaviyo profile pricing bites; verify current promo vs list price before quoting.

### Attentive
- **Reported:** Custom/quote-only, no published starting price, no free plan; AI Pro predictive tools as flat-fee add-on; reported quarterly minimums ~$2,000–3,000 and 6–12 mo terms [S9][S11].
- **Fit:** Enterprise SMS-first brands only. **Route:** Do not recommend to SMB audit clients; mention only if client already contracted. **Lock-in/ToS:** Contract minimums; SMS consent compliance is client's legal exposure — audit opt-in records. **Cost:** >> budget.

**SMS caution (Mexico/LatAm):** US SMS rates/consent regimes above do not transfer automatically; WhatsApp is typically the relevant channel for Mexican SMBs — **unverified in this scout; scope separately before promising SMS/WhatsApp automation.** Do not send marketing messages without documented opt-in.

## 4. CRM / outreach

**Spam-policy frame:** Cold email tools sell sending infrastructure; they do not make unsolicited mail compliant or wanted. Gmail/Yahoo <0.3% complaint ceiling applies to *all* senders [S-SPAM]; purchased/scraped lists, mailbox rotation and warmup pools exist to evade filters — reputation damage lands on the client's (or Christian's) domains, and provider ToS (Google/Microsoft workspace terms on unsolicited bulk) can suspend accounts (specific ToS clauses: unverified here — check before any campaign). MarketOS position: **audit/design outbound, human sends, low volume, real personalization, separate domains, SPF/DKIM/DMARC, one-click opt-out, suppression honored** — or don't do cold at all. Never run cold outreach from a client's primary domain.

### HubSpot AI (CRM + Breeze agents)
- **Reported:** Free CRM; Sales Hub Starter $20/seat/mo (some reads show $7 promo — unverified), sequences need Professional ~$90/seat/mo (+ reported $1,500 onboarding); Customer Agent $0.50/resolved, Prospecting Agent $1/recommended lead, Pro/Enterprise-gated [S12][S-HS].
- **Capability:** CRM-first system of record for non-ecommerce audit clients (clinics, gyms, B2B services); agents inherit CRM context. **Route:** client SaaS; MarketOS designs pipelines/properties, agent drafts, human approves. **Cost:** Starter fits client SMB; Pro jump is the audit conversation. **Lock-in:** High (data + workflows); insist on export/backup in audit. **Reliability:** Mature (proxy).

### Apollo
- **Reported:** Free plan (900 credits/seat/yr); Basic $49/seat/mo annual (30,000 credits/yr), Professional $79; email=1 credit, phone=8; credits don't roll over; data+sequences+dialer+AI research in one seat [S12][S13]. One Dec-29 read shows no list price — pricing page may be changing (**unverified**).
- **Fit:** Prospect data + sequences for B2B audit clients. **Risks:** Data accuracy/consent provenance of contact database (unverified), credit burn, per-seat scaling. **Route:** client-paid, agent builds lists with human QA of relevance/consent basis; never auto-send unreviewed.

### Clay
- **Conflicting reported pricing:** Launch $167/mo annual ($185 monthly) in most reads; a Flex $50/mo tier (3,000 actions/500 data credits) appears in Dec reads [S12][S13]. 150+ enrichment providers, waterfall enrichment + AI research; **needs a separate sequencer** [S12].
- **Fit:** Enrichment/research layer for sophisticated outbound; overkill + cost for most SMB clients and >> Christian's budget at Launch. **Route:** emulate the *workflow* (agent research tables) for audits; recommend Clay only to clients with proven outbound ROI. **Lock-in:** Workflow/credit complexity.

### Instantly
- **Reported:** Growth $47/mo ($37.60 annual) — 1,000 contacts, 5,000 emails/mo, unlimited inboxes; Hypergrowth $107/mo ($85.58 annual); lead database sold separately from $47/mo [S13]. A Dec-29 read shows $85/mo Starter — plan names/prices appear to have changed (**unverified, verify live**).
- **Fit:** High-volume cold sending + warmup/rotation. **Risks:** Highest deliverability/ToS risk category; warmup pools and rotation are filter-evasion patterns. **Route:** Do not operate for clients as a done-for-you spam cannon; if client insists, client-owned domains/accounts, caps, human-approved copy, complaint-rate monitoring with kill switch.

### Smartlead
- **Reported:** Base $39/mo ($32 annual) — 2,000 contacts, 6,000 sends, unlimited mailboxes; Pro $94/mo ($78 annual); mailbox service $4.50/mailbox/mo, domains $13/yr reported [S13].
- **Fit/Risks:** Same category as Instantly, agency-oriented, slightly cheaper entry. Same guardrails. **Cost:** Entry ≈ 1/3 of Christian's budget before mailboxes/domains — another reason client-pays + client-owns.

## 5. Digital products

### Gumroad
- **Reported:** $0/mo; 10% + 50¢/direct sale (30% via Discover marketplace); merchant of record since Jan 2025 (handles global sales tax/VAT); processing treatment conflicts across sources (included vs +2.9%+30¢) — **verify all-in fee live** [S14][S15].
- **Fit:** Fastest path to sell a MarketOS audit template/playbook/course to creators; affiliates + Discover discovery. **Cost:** No fixed cost — fits budget; 10%+ take is the price. **Lock-in:** Low-medium (audience/checkout on Gumroad; export customers). **Route:** **Use as-is for Christian's own digital products**; agent produces product, human approves listing/pricing.

### Lemon Squeezy — DO NOT ADOPT
- **Verified (vendor docs):** Closed to new sign-ups 2026-11-16; **shuts down 2027-03-31, no extensions**, including subscription renewals; migration path is Stripe Managed Payments (MoR), promo 1.5% for migrating merchants thru 2027-12-01 + Stripe processing; Managed Payments lacks PayPal, storefront, digital fulfillment, affiliates [S-LS]. Historical fee 5%+50¢ [S14]. Secondary source reports Mexico **not** among Managed Payments supported locations [S-LS2] — verify eligibility before any Stripe-MoR plan.
- **Action:** If any client is on Lemon Squeezy, audit finding = migrate now (export customers/orders/subscriptions). Never build new offers on it.

### Whop
- **Reported:** $0/mo; 2.7%+30¢ US card sale (no separate platform fee in 2025–26 pricing), +0.5% billing fee on subscriptions when enabled; courses/memberships/community/marketplace [S14][S15]. MoR/tax handling claims conflict across sources — **unverified; verify who is MoR and tax duties for a Mexico-based seller**.
- **Fit:** Cheapest % for communities/memberships/coaching; audience skews creator/trading niches (brand-fit check for luxury/consciousness offers — keep brands separate). **Route:** candidate for community product; pilot small.

### Teachable
- **Reported:** Starter $39/mo + 7.5% fee; Builder $89/mo 0% platform fee; Growth $189/mo; Teachable Payments 2.9%+30¢; tax handled in 45+ markets reported [S14][S15].
- **Fit:** Structured self-paced courses (podcast/book companion course) where LMS matters. **Cost:** $39–89/mo = 31–89% of budget — only with proven course revenue; start on Gumroad/Whop/Shopify instead. **Lock-in:** Course hosting migration friction.

### Shopify Digital Products (formerly Digital Downloads)
- **Reported Dec 2026:** Free first-party app, no extra Shopify fee beyond plan/processing; ≤50 files/5 GB per variant, 500 MB/file via product page, no bandwidth limit; link-selling only from supported providers (Notion, Drive, Dropbox, YouTube, Vimeo, Teachable, etc.); no licence keys/PDF stamping/streaming player; share links don't expire and aren't customer-bound [S16].
- **Fit:** Default for client stores already on Shopify + Christian's own store if/when it exists. **Route:** install/configure in sprint; agent prepares files/listings. **Risk:** Link sharing/piracy controls are weak — fine for low-price products, not premium IP.


## 6. Pricing / economics

### Intelligems (price testing)
- **Reported Dec 2026:** Build-Your-Own from $69/mo at lowest order tier (base/Content module; Pricing module is an add-on, cannot be bought alone; Pricing Limited = 1 active price test/mo, ≤5 price points; 3-mo minimum on Pricing; annual −20%; Unlimited list $2,894/mo with $1,279 discounted shown) [S17][S18]. Shopify-only; measures profit/visitor.
- **Capability vs MarketOS:** Real price elasticity evidence — but needs traffic/orders to reach significance. **Route:** client SaaS for stores with volume; MarketOS *designs* the test (hypothesis, guardrail margin, sample-size sanity, decision rule) in audit/sprint. **Cost:** $69 base alone ≈ 55–69% of Christian's budget before Pricing module — client-pays. **Risk:** Underpowered tests → false "wins"; audit must state minimum detectable effect. Do not build a testing engine (Shopify checkout/price-split plumbing + stats + support burden).

### Prisync (competitor price monitoring)
- **Reported:** URL-based Professional $99/mo (≤100 products), Premium $199 (dynamic pricing engine, ≤1,000 products), Platinum $399 (MAP monitoring); channel/hybrid plans $199–799 [S17][S18].
- **Fit:** Catalogs sold against visible rivals/resellers. **Route:** client SaaS if repricing is a weekly job; for audits, agent-collected dated price snapshots of named competitors (cited URLs, human-verified) deliver 80% of insight at ~zero marginal cost. **Risk:** Scraping-based monitoring ToS/accuracy — vendor bears it in SaaS route; MarketOS snapshots must respect site ToS/robots and never misrepresent freshness. **Cost:** $99 ≈ whole budget — client-pays.

### Competitor monitoring alternatives (context)
Pricefy (free ≤50 SKUs, Starter ~$37–49/mo reported) and Price2Spy (from ~$78.95/mo reported) undercut Prisync for small catalogs [S17][S18] — recommend Pricefy free tier as audit pilot before any $99 commitment.

**Unit-economics module (build/emulate — core MarketOS IP):** contribution margin per order (COGS, shipping, payment/platform fees, returns), break-even ROAS = 1/contribution-margin%, break-even CPA, CAC payback, price-ladder scenarios, fee-leakage scan across the stack in this document (review-app order cliffs, Klaviyo profile bloat, double-meter support AI, Gumroad 10% vs Whop 2.7%). Inputs from client exports; every assumption labelled; human QA on COGS/returns inputs — garbage inputs are the #1 reliability risk, not the math.

## 7. Profit analytics

### Lifetimely (by AMP)
- **Reported Dec 2026:** Free ≤50 orders/mo; $49/mo ≤500 orders, $149 ≤3,000, $299 ≤7,000 (XL $499 ≤15,000 in one read); daily P&L, LTV/cohorts, forecasts; Profit Agent not on free [S19][S20].
- **Fit:** Best profit+LTV combo for growing Shopify stores; flat order bands beat per-order overages at 2,000–3,000 orders. **Route:** client SaaS; MarketOS audits cost inputs (COGS, shipping, fees, ad-spend connections) — wrong inputs = confident wrong profit. **Cost:** $49 ≈ 39–49% of budget — client-pays.

### BeProfit
- **Reported:** Free ≤150 orders/mo; $29/mo ≤450, $99 ≤900, $149–249 higher bands (reads differ by plan naming), $0.30/extra order on monthly plans with overage cap reported; multi-shop; UTM attribution only on higher tier [S19][S20].
- **Fit:** Cheapest credible profit dashboard entry; free tier makes it the audit pilot. **Route:** **install free tier during audit**, upgrade only on evidence. **Risk:** Overage math at scale; attribution depth limited vs Triple Whale/Polar.

### Polar Analytics
- **Reported:** Core from $720–750/mo by online GMV/revenue (listing vs pricing-page reads differ; pricing page shows no amounts in one Dec read); warehouse-you-own joining Shopify/Amazon/Meta/Google/TikTok/Klaviyo + AI agent [S19][S20].
- **Fit:** Mid-market brands needing owned data warehouse. **Cost:** ~6× budget. **Route:** audit talking point / client enterprise recommendation only. **Lock-in:** Lower data lock-in (owned warehouse) but high contract cost.

### Triple Whale (profit/attribution)
- **Reported:** Free (first/last-click, 10 seats, 12-mo data); Foundation $219/mo ($2,190/yr), Automate $749/mo ($7,490/yr) per App Store listing; vendor pricing page prints no paid prices in Dec reads; price scales with yearly revenue, 12-mo term reported [S19][S20].
- **Fit:** Attribution-first; profit is secondary. **Route:** free tier can be an audit data source; paid tiers client-only with revenue justification. **Risk:** Attribution models disagree with platform reporting — audit must triangulate, never present one model as truth. Do not build a pixel/attribution system.

## 8. Open-source CRM / helpdesk — vendor vs SaaS

### Twenty (CRM)
- **Reported (licence reads Oct–Nov 2026):** Open-core — core **AGPLv3**, files marked `@license Enterprise` commercial; self-host Docker + PostgreSQL + Redis, ≥2 GB RAM; Cloud Pro from $9/user/mo annual, Organization $39/user/mo (one read $19 — verify), Enterprise from $50,000/yr [S21][S22].
- **Licence implication:** AGPLv3 = if MarketOS modifies Twenty and offers it to clients over a network, modified source must be offered to those users. Internal use / unmodified self-host for own pipeline is the safe pattern; **vendoring into a client-facing MarketOS product triggers copyleft obligations — get legal review before any such move.** Enterprise-marked features (row-level permissions, SSO) are paywalled.
- **Verdict:** **Self-host unmodified for Christian's own audit pipeline** (leads, clients, deals) if ops time is acceptable (~$10/mo VPS reported for 2 GB) — or just use HubSpot free CRM and spend zero ops. Do not vendor/fork as product. Reliability: active project (~59–61k GitHub stars reported), but self-host = Christian is on-call for upgrades/backups.

### Chatwoot (helpdesk/inbox)
- **Reported:** Open-core — **MIT outside `enterprise/`** (Captain AI, SSO/SAML, SLA, custom roles in enterprise); self-host Community $0/agent, enterprise tiers $19/$99 per agent/mo reported; needs 4 cores/4 GB RAM + swap, PostgreSQL+Redis; cloud free plan 2 agents reported [S21][S22].
- **Licence implication:** MIT core is genuinely vendorable (keep copyright notice; avoid `enterprise/` code). This is the only candidate here where embedding is licence-clean.
- **Verdict:** Still **don't build a helpdesk product** — channel integrations (WhatsApp/Meta/email), deliverability, and support burden are the product, not the inbox UI. Reasonable uses: (a) self-host as Christian's own client-support inbox; (b) client-paid deployment in a sprint where client owns the server. Ops cost (4 GB server, upgrades, backups) usually exceeds Gorgias/HubSpot entry for SMBs — price that honestly in audits.

**Vendor-vs-SaaS rule for this cluster:** SaaS (client-paid) for anything customer-facing or deliverability-bearing; self-host OSS only for Christian's internal ops; emulate analysis layers with agents; vendor nothing except possibly MIT-licensed Chatwoot components if a future product truly needs an inbox — re-check licence at that time.

## Ranked recommendations

**For MarketOS itself (within ~US$100–126/mo):**
1. **Build the VOC miner + profit/unit-economics advisor** (agent workflows on exports). Zero new SaaS; directly sellable in audits.
2. **Gumroad** for first digital product (audit template/playbook) — $0 fixed, accept 10%+ until volume justifies Whop/Shopify. Verify all-in fee + Mexico payout/tax treatment before launch (unverified here).
3. **HubSpot free CRM or self-hosted Twenty** for own pipeline — pick one, no ops sprawl. Prefer HubSpot free if ops time is scarce.
4. **Chatwoot self-host only if** client-support inbox need is proven; otherwise skip.

**Client stack to recommend in audits (client-pays, in order):**
1. Judge.me Awesome $15/mo flat (reviews) → agent VOC mining.
2. BeProfit free → Lifetimely $49/mo when orders/LTV justify (profit truth + input audit).
3. Klaviyo from $20–25/mo (or Omnisend for SMS-heavy value) + flow audit; suppress inactive profiles.
4. Gorgias AI (Shopify, ticket volume) or HubSpot Customer Agent $0.50/resolved (already on HubSpot Pro) or Fin $49-minimum (existing helpdesk) — only with deflection math.
5. Intelligems (traffic-rich Shopify) / Pricefy-free→Prisync (rival-priced catalogs) — test/monitor only where decision value > fee.
6. Apollo (B2B data) / Clay (enrichment) / Instantly-Smartlead (sending) — only with deliverability guardrails, client-owned domains, human-approved copy, complaint kill-switch.

**What NOT to build:** helpdesk/support agent runtime, review collection/widgets, email/SMS sending or warmup infrastructure, cold-email sequencer, contact database, digital-product checkout/MoR/tax engine, LMS, price-testing engine, competitor-scraping monitor, attribution pixel, profit-dashboard clone. Each is either commoditized below MarketOS's price point, compliance/deliverability-bearing, or both.

**Audit deliverable design (agents + human QA):** Day-1 data request (review export, ticket export, Klaviyo/CRM flow screenshots+metrics, COGS/shipping/fee sheet, ad account read-only). Agents: theme mining, verbatim bank, flow gap analysis, unit-economics model, fee-leakage scan, competitor price snapshots. Human (Christian): verify COGS/returns inputs, approve verdicts/prices/recommendations, present. Refuse verdicts on simulated/missing data — label every number sourced, dated, or assumed.

## Sources (all accessed 2026-12-29)

- [S-FX] USD/MXN ~19.90 on 2026-12-29: https://www.sharemoney.com/blog/post/dollar-rate-mexico-12-29-2026/ ; https://theratesapi.com/convert/usd-to-mxn/
- [S1] Support-AI per-resolution pricing, checked Dec 2026: https://practicalcx.com/guides/ai-per-resolution-pricing-compared/ ; https://www.switchlabs.dev/post/ai-support-pricing-index-2026
- [S2] AI customer-service software, prices checked 2026-12-23: https://productexplained.com/guides/best-ai-customer-service-software
- [S3] Zendesk/Fin/Gorgias billing rules, read 2026-10-30: https://autoesta.com/blog/zendesk-ai-vs-intercom-fin-vs-gorgias-pricing/
- [S4] Siena vs Yuma, figures checked 2026-12-25: https://bestaisupportagent.com/siena-ai-vs-yuma-ai.html
- [S5] Siena vs Yuma review, updated 2026-12-23: https://blog.getmanifest.ai/siena-ai-vs-yuma-ai/
- [S6] Review platforms, prices checked 2026-11-23: http://pocketsquare.io/blog/best-review-platform-for-ecommerce/
- [S7] Yotpo alternatives, read 2026-11-27: https://www.clyro.com/blog/yotpo-alternatives
- [S8] Shopify review apps, checked Dec 2026: https://velto-app.com/blog/best-shopify-review-apps ; https://affisaas.com/guides/best-shopify-review-apps-2027/
- [S9] AI SMS software, checked Dec 2026: https://www.wplegible.com/blog/best-ai-sms-marketing-software/
- [S10] Merchant marketing software, verified Dec 2026: https://www.designwithfocus.com/blog/best-ai-merchant-marketing-software/
- [S11] Email/SMS platforms compared, checked Nov–Dec 2026: https://affiliate-hub-58u.pages.dev/s85/ ; https://chargezen.com/blog/sms-and-email-marketing-software
- [S12] AI outbound tools, checked Dec 2026: https://www.wplegible.com/blog/best-ai-outbound-tools-for-modern-gtm-teams/ ; https://thecomputermanual.com/manual/best-ai-sales-automation-for-startups/
- [S13] Lead-gen agency tool prices, read 2026-12-10: http://a8gent.com/blog/ai-lead-generation-agency
- [S14] Digital-product platforms/fees, re-checked 2026-12-17: https://movetowhop.com/alternatives/hotmart ; https://colorlib.com/wp/platforms-for-selling-digital-products/
- [S15] Digital-product fees, checked Sep–Dec 2026: https://www.profitablemedia.com/where-to-sell-digital-products/ ; https://stack127.com/platform-fees/categories/digital-downloads
- [S16] Shopify Digital Products limits, checked Dec 2026: https://shopexperts.com/help/shopify-digital-products ; https://easycommerce.club/shopify-digital-downloads-app/
- [S17] Pricing platforms D2C, read Dec 2026: https://www.aeolists.com/blog/best-pricing-platforms-for-d2c-brands/ ; https://thecomputermanual.com/manual/best-price-optimization-software/
- [S18] AI pricing software, read 2026-12-26: https://tekenza.com/blog/best-ai-pricing-software-for-d2c-brands/ ; https://ranknyx.com/blog/best-ai-pricing-software-for-d2c-brands/
- [S19] Ecommerce analytics/profit, updated Dec 2026: https://retailpresso.com/reviews/best-ecommerce-analytics-tools ; https://thecomputermanual.com/manual/best-shopify-analytics-app/
- [S20] Triple Whale alternatives, tested Dec 2026: https://budgetadspy.com/triple-whale-alternatives/ ; https://seam.bananaforscale.biz/learn/shopify-analytics-apps
- [S21] Open-source alternatives/licences, checked 2026-10-28: https://marktis.com/blog/open-source-marketing-tools/
- [S22] OSS swaps/licences/hardware, checked Nov–Dec 2026: https://zeroraised.com/blog/open-source-alternatives-to-saas-for-bootstrapped-startups ; https://dev.to/thegdsks/self-hosted-apps-for-small-business-priced-against-saas-2l3b
- [S-API] Klaviyo API docs: https://developers.klaviyo.com/en/reference ; Gorgias developer docs: https://developers.gorgias.com/docs/building-a-gorgias-messaging-app ; Judge.me/Klaviyo API comparison: https://apis.directory/compare/judge-me-api/klaviyo-api
- [S-HS] HubSpot vendor announcement 2026-04-13: https://www.hubspot.com/company-news/hubspots-customer-agent-and-prospecting-agent-now-you-pay-when-the-task-is-complete
- [S-HS2] HubSpot Breeze pricing analyses, Oct–Dec 2026: https://tonyhelmy.com/blog/crm-hubspot/hubspot-breeze-agent-pricing/ ; https://rahuldsarker.co/insights/hubspot-breeze-ai-worth-turning-on
- [S-LS] Lemon Squeezy vendor migration docs: https://docs.lemonsqueezy.com/migration
- [S-LS2] Lemon Squeezy shutdown/Managed Payments eligibility, checked 2026-12-22/26: https://productcosmos.com/blog/lemon-squeezy-alternatives ; https://thecitingcompany.com/news/lemon-squeezy-shutting-down-march-31-2027-dates-fees-migration
- [S-SPAM] Gmail/Yahoo/Microsoft sender requirements, checked Nov–Dec 2026: https://ken.so/blog/google-yahoo-sender-requirements ; https://coldping.si/guides/gmail-yahoo-sender-requirements
- [S-VOC] Customer-feedback/VOC analysis pricing, checked Dec 2026: https://www.aeolists.com/blog/best-customer-feedback-analysis-software/ ; https://indellia.com/best/ai-sentiment-analysis-tools/

*Unverified items are flagged inline. Before quoting any price to a client, re-check the vendor pricing page live — 2026 pricing models in this cluster changed repeatedly (per-resolution meters, profile billing, plan renames) and secondary sources conflict on Siena, Stamped, Clay Flex, Instantly Starter, Polar, Enterpret, and Gumroad/Whop all-in fees.*


---

# MarketOS Scout 05 — Agent Orchestration/Kernel + Identity/Workspace/Billing + MCP/Connectors + Open-Source Repos to Merge

**Access date for all sources: 2026-12-29.** Prices in USD unless stated. Star/release figures are dated snapshots from the cited secondary trackers (mostly GitHub-API reads in Nov–Dec 2026), not live reads on 2026-12-29 — treat as ±few %. Anything not confirmed in a cited source is marked **UNVERIFIED**. This is engineering research, not legal advice; licence conclusions need a lawyer before client distribution.

**MarketOS baseline assumed (from brief):** Python/FastAPI/React, `services/` modules + consulting stack, fail-closed evidence kernel, RS256 identity + PostgreSQL workspaces implemented but not deployed, no LICENSE yet, Render deploy problems, Vercel frontend. The kernel/guardrails are the proprietary asset; everything below is judged as *replaceable plumbing around it*, never as a replacement for it.

---

## 0. Executive verdict

1. **Do not adopt a multi-agent framework as the kernel.** MarketOS's differentiator is fail-closed evidence + human approval of spend. CrewAI/AutoGen-style autonomous crews work against that. Adopt at most **Pydantic AI inside individual `services/` modules** (typed outputs fit FastAPI/Pydantic already in stack) and keep orchestration as explicit MarketOS code. Add **LangGraph only if** a specific audit/sprint flow needs checkpointed graph state + `interrupt()` human-in-the-loop that MarketOS code can't do simply.
2. **Durability: defer Temporal, prototype on Postgres.** Temporal is the correct long-term durable engine (MIT, Python SDK) but operationally heavy for pre-revenue. Inngest/Trigger.dev are TypeScript-first — wrong centre of gravity for a Python kernel. First make jobs idempotent + resumable in PostgreSQL; adopt Temporal Cloud (pay-as-you-go, $50/M actions) when a paid sprint actually runs multi-day.
3. **Identity: keep the RS256 verifier, buy the issuer.** The implemented RS256 + workspace binding is exactly the right seam. Plug **Clerk** (fastest React orgs UX) or **WorkOS AuthKit** (free to 1M MAU, enterprise SSO later) in as the OIDC issuer; do not build password/MFA/SSO. Auth0 is overpriced at MarketOS scale; Supabase Auth only if the whole DB moves to Supabase.
4. **Billing: Stripe direct (Mexico) for services; Polar/Paddle MoR only for global digital.** **Lemon Squeezy is closing 2027-03-31 — do not build on it.** Stripe Managed Payments is **not available to Mexico-registered businesses** (secondary sources, verify before relying). Clerk Billing is reported unavailable in Mexico — do not plan on it.
5. **MCP: official servers exist for Shopify, Stripe, Meta Ads, Google Ads/Analytics — but they are connectors for an assistant, not a backend.** Use Meta/Google/Stripe MCP read-only behind the evidence kernel for audits; never give an MCP write path to budgets/campaigns that bypasses MarketOS approval gates. Shopify's MCP surface is fragmented (Dev MCP ≠ store data; Storefront tools moved to UCP) — verify per use case.
6. **Deployment: move backend+worker+Postgres to Railway, keep Vercel frontend.** Render is fixable but the build-minutes/deploy friction is a tax; Railway Hobby $5 usage-based fits a small FastAPI+worker+DB. Fly.io if Docker control is wanted. Coolify is cheapest cash but makes Christian the sysadmin — later, not now.
7. **Observability: Langfuse (MIT core) free tier now.** Braintrust ($249/mo Pro) is eval-luxury pre-revenue. Phoenix is ELv2 (not OSI open source) — fine self-hosted internally, don't embed/redistribute.
8. **OSS commerce repos: do not merge any into MarketOS.** Medusa/Saleor/Vendure are store backends, not decision engines. If Christian ever runs his own store, run one *beside* MarketOS (Saleor BSD-3/Python or Medusa MIT/TS; Vendure GPLv3 dual-licence caution). AI-dropshipping repos found are mostly prompt packs/scrapers of low maturity — borrow ideas, vendor almost nothing.
9. **Licence decision is now blocking.** No LICENSE = all rights reserved (others can't legally use it; also unclear rights for collaborators/clients). Recommendation: **proprietary core + Apache-2.0 for any deliberately open client/SDK surface**, or Apache-2.0 whole-repo if open-source distribution is the strategy. MIT vs Apache-2.0 barely affects what MarketOS can *consume*; it affects patent grant and what others can do with MarketOS. GPL/AGPL vendoring is the real constraint (Section 8).

---

## 1. Agent frameworks / orchestration

Snapshot (GitHub-API trackers, 2026-11-24 to 2026-12-19): CrewAI ~61–62k★ MIT, LangGraph ~45–46.5k★ MIT, OpenAI Agents SDK ~30.9–31.4k★ MIT, Mastra ~29.8–30.3k★ Apache-2.0 except `ee/`, Pydantic AI ~21.4–21.8k★ MIT, Claude Agent SDK (Python) ~8.6–8.8k★ MIT-reported, AG2 ~5.1k★ Apache-2.0, AutoGen ~62k★ **archived**, last release python-v0.7.5 (2025-09-30). All except AutoGen released in Dec 2026 per trackers (e.g. LangGraph 1.3.5 2026-12-18, CrewAI 1.15.54 2026-12-19, Pydantic AI 2.82.0 2026-12-16, OpenAI Agents 0.28.0 2026-12-18) — very active, also fast-moving/breaking-change risk; pin versions.

| Candidate | Verified facts | Fit vs MarketOS kernel | Integration route | Licence | Reliability / cost |
|---|---|---|---|---|---|
| **Pydantic AI** | MIT, Python, typed outputs + dependency injection; durable execution via Temporal/DBOS/Prefect etc.; Logfire observability free 10M spans, Team $49/mo (sources differ $0/$2-per-M overage details) | **Best fit.** Typed agent outputs = evidence objects; DI = inject workspace/evidence store; model-agnostic avoids vendor lock. Doesn't impose crew autonomy | Library inside each `services/` module; agent returns Pydantic model or fails closed; kernel validates before any verdict | MIT — consume freely, keep notice | Active Dec 2026 releases; $0 library, LLM tokens extra. **Adopt (pilot one module)** |
| **LangGraph** | MIT library, Python+JS, explicit graphs, checkpointing, `interrupt()` HITL; LangSmith Plus $39/seat/mo, 10k traces; standalone `langgraph-api` server is **Elastic License 2.0**, needs licence key+Redis+Postgres (secondary source) | Good *if* a flow is genuinely a long graph with human interrupts (audit→evidence→approval→sprint). Risk: second state model beside MarketOS DB; LangSmith upsell/lock-in | Library only, Postgres checkpointer, nodes call existing services; **do not** adopt LangGraph Platform/Deployment server without licence review | MIT library; ELv2 server trap | Very active; $0 self-hosted library, LangSmith optional. **Conditional adopt** |
| **CrewAI** | MIT, Python, role-based crews + Flows; AMP Basic free 50 executions/mo, Enterprise custom quote | **Poor fit as kernel.** Role-play crews optimise for autonomy/demo, not fail-closed evidence; debugging nondeterministic crews vs audit reproducibility is a liability. Flows are more deterministic but then it's just workflow code | At most an experiment for creative/copy generation sandbox, outputs quarantined as untrusted drafts | MIT | Active, large community; $0 library, AMP quote-based. **Do not adopt as orchestration** |
| **AutoGen / AG2** | AutoGen archived (Microsoft), ~62k★, CC-BY-4.0 docs / MIT code; AG2 community successor ~5k★ Apache-2.0 (portions MIT per NOTICE) | No. Archived upstream = dead end; AG2 small, conversational multi-agent model mismatched to evidence kernel | None | Apache-2.0/MIT mix (AG2) | **Avoid** |
| **OpenAI Agents SDK** | MIT, Python+JS, handoffs/guardrails/sessions/tracing; pre-1.0 versioning (0.28 Dec 2026) | Decent lightweight loop, but centres OpenAI models/tracing; guardrails duplicate MarketOS kernel (weaker, model-side). Useful only if standardising on OpenAI | Library in a service if OpenAI-only path chosen; keep kernel validation outside it | MIT | Active; $0 + OpenAI API. **Optional, not core** |
| **Claude Agent SDK** | Python repo MIT-reported ~8.8k★, but use governed by Anthropic Commercial Terms per some trackers — **verify licence text before vendoring**; supervises Claude Code subprocess, file/shell tools | It's a coding-agent harness, not a commerce decision runtime. Good for internal dev/ops agents, wrong for client-facing audit kernel (shell access = blast radius) | Internal tooling only, sandboxed, never with client credentials/spend authority | MIT repo / commercial terms ambiguity — **UNVERIFIED, check** | Active; $0 + Anthropic API. **Internal only** |
| **Mastra** | TypeScript, Apache-2.0 core, `ee/` under Mastra Enterprise License (paid production use); platform Starter $25/workspace/mo (secondary) | Wrong language centre: would split kernel logic into TS beside Python services. Only relevant if frontend team builds TS agents | None for backend; possible React-side assistant later, calling MarketOS APIs | Apache-2.0 + EE carve-out | Active; **skip** |

**What NOT to build:** a general multi-agent "organization" runtime. The 10-role org design should be *roles with contracts over existing services*, executed by deterministic MarketOS workflow code + typed single-agent calls, with Christian approval gates. Framework autonomy is the opposite of the product promise.

## 2. Durable workflows

| Candidate | Verified facts | Fit | Route / licence / cost |
|---|---|---|---|
| **Temporal** | MIT server/UI/CLI/SDKs, 8 SDKs incl. Python; deterministic workflows + activities, event-history replay, worker versioning; Cloud Developer $0 base, $50/M actions, Business $500/mo min (Dec 2026 comparisons) | Correct end-state for multi-day sprints, supplier waits, ad-test windows. Heavy: determinism rules, separate worker deployment, versioning discipline | Temporal Cloud first (no self-host ops), activities wrap `services/`; keep evidence writes idempotent. MIT — no licence issue. Cost trivial at audit volume (~$33 est. for 100k 5-step runs in one comparison, before worker hosting) |
| **Inngest** | TS/Python/Go SDKs, memoized `step.run()`; Free 50k executions, Pro $99/mo, Business $499/mo; server **SSPL v1.0** (Apache-2.0 after 3 yrs), SDKs Apache-2.0 | Python SDK exists but ecosystem TS/serverless-first; SSPL server = don't offer it as a service / don't vendor server code | Only if TS frontend jobs dominate. SDK Apache-2.0 fine; server SSPL caution |
| **Trigger.dev** | TypeScript tasks on managed containers, Apache-2.0, checkpoints Cloud-only; Free $5 credits, Hobby $10, Pro $50; v3 shut down, v4 current; a Nov 2026 security incident exposing env vars for some orgs was reported in one comparison — **verify before trusting secrets** | TS-only tasks = wrong for Python kernel (Python via build extension is a workaround, not a home) | Skip for MarketOS backend |

**Recommendation:** Postgres job table + idempotency keys + resumable state machine now (already have PostgreSQL workspaces); Temporal Cloud when first paid sprint needs waits/retries across days. Also evaluate DBOS/Hatchet (Postgres-native, MIT per comparisons) at that point — **not researched in depth here, UNVERIFIED**.

## 3. MCP servers / connectors (ecommerce, ads, payments)

Verified existence (vendor-doc checks by secondary sources, Nov–Dec 2026): **all of Shopify, Stripe, Meta Ads, Google Ads, Google Analytics ship official MCP offerings** — with important shape differences:

- **Meta Ads MCP** — Meta-hosted `mcp.facebook.com/ads`, open beta since 2026-04-29, developer-app path since 2026-07-16; **can write** campaigns/ad sets/ads/catalogs/tests; rules can block budget/campaign/creative changes; no fee stated. *Fit:* highest value and highest danger. Use read/reporting + signal health for audits; any write must go through MarketOS approval + Christian executes spend (existing guardrail). Never connect a client ad account to a general assistant with write scope.
- **Google Ads MCP** — official open source (Apache-2.0, `googleads/google-ads-mcp`), GAQL reporting; write limited to assets/labels/negative keywords behind propose-then-confirm; cannot pause campaigns/change budgets/bids; run locally or own Cloud Run; developer tokens no longer needed since 2026-09-09 (secondary). *Fit:* safe audit evidence source. Apache-2.0, self-host beside FastAPI.
- **Google Analytics MCP** — official, Apache-2.0, read-only by default, opt-in write tools off by default. *Fit:* audit evidence, low risk.
- **Stripe MCP** — remote `mcp.stripe.com`, OAuth or agent API keys; **from Dec 2026 stops accepting full-access secret keys / restricted keys without Agent tag** (dated vendor instruction per secondary source); refunds held for human confirmation; some tools Preview. *Fit:* internal billing ops/assistant, not client runtime. Rotate to agent keys if used.
- **Shopify** — fragmented: (a) Dev MCP / AI Toolkit = developer docs/schemas, local, no store data; (b) Claude connector/plugin = own-store products/orders/customers/inventory, writes after approval, no extra fee; (c) Storefront MCP catalog/cart tools **removed**, replaced by UCP endpoint (`/api/ucp/mcp`, agent profile required); Shop MCP `mcp.shop.com` for cart/checkout (secondary). *Fit:* do not architect MarketOS Shopify integration on MCP; use Shopify Admin API/GraphQL directly for product data, MCP only for assistant-side store Q&A. Verify which surface a given claim refers to — guides conflating them are stale.

**General MCP rule for MarketOS:** MCP is an *assistant tool protocol*, not an integration bus. MarketOS should (1) consume official MCP servers read-only where they save API work (Google Ads/GA), (2) eventually *expose* a MarketOS MCP server (audit status, evidence, verdicts — read-only first) as a distribution channel into Claude/ChatGPT, and (3) never let MCP writes bypass the evidence kernel/approval gates. Prompt-injection risk when mixing servers is explicitly warned about by Stripe docs per secondary source — keep tool approval on.

## 4. Identity / workspace

Current RS256 verification + PostgreSQL workspace binding is the right architecture: MarketOS owns workspaces/roles/evidence; an external IdP only issues tokens. Candidates are therefore *issuers*, not replacements.

| Candidate | Verified pricing/status (Oct–Dec 2026 sources) | Fit / route | Risks |
|---|---|---|---|
| **Clerk** | Free 50,000 monthly retained users/app; Pro $25/mo ($20 annual), Business $300/mo; orgs with roles/permissions, prebuilt React components; 1 enterprise SSO on Pro, then $75/mo each; Clerk Billing +0.7% but **reported unavailable in Mexico**, USD-only, no tax/VAT, not MoR | Fastest path to deployed sign-in + orgs (=workspaces) in React; FastAPI verifies Clerk JWT (RS256/JWKS) — minimal change to existing verifier; map Clerk org → MarketOS workspace row | Retained-user metering cliff at scale (one source: ~$1,025/mo at 100k users on Pro); no ISO 27001 per Clerk's own comparison; don't use Clerk Billing from Mexico |
| **WorkOS AuthKit** | Free to 1M MAU, then $2,500/mo per additional 1M; SSO/Directory Sync $125/connection/mo; custom domain $99/mo (one source); native orgs/RBAC claims in JWT, Admin Portal for customer IT | Best economics + enterprise-ready (SSO/SCIM when a client demands it); hosted AuthKit UI less customisable, consumer-auth narrower (TOTP MFA, no native mobile SDKs per Clerk comparison — competitor source, verify) | Smaller consumer-auth surface; $125/SSO connection adds up with many enterprise clients (pass through in pricing) |
| **Auth0** | Free 25,000 MAU; Essentials from $35/mo but B2C bands steep (one source: $3,500/mo at 50k MAU; B2B Essentials from $300/mo); deepest compliance/protocol coverage | Only if a regulated enterprise client mandates it. Overkill + price cliff for MarketOS | Cost at scale, complexity |
| **Supabase Auth** | Free 50,000 MAU, Pro $25/mo incl. 100,000 MAU then $0.00325/user; Apache-2.0 platform, self-hostable (self-host lacks branching/PITR backups/Management API); free projects pause after ~1 week idle; SAML SSO Pro+, no SCIM | Attractive *only* if MarketOS DB/storage moves to Supabase (RLS + auth.uid()). Otherwise duplicates existing PostgreSQL workspace layer | Free-tier pausing, platform coupling |

**Recommendation:** Clerk for speed to first deployed client login **or** WorkOS for cost/enterprise trajectory — both keep the RS256 verifier. Decide by: if first clients are SMBs needing pretty sign-in/org invites → Clerk; if selling to larger businesses that will ask SSO/SCIM → WorkOS. Do not build auth; do not store passwords.

## 5. Billing / payments

| Candidate | Verified facts | Fit |
|---|---|---|
| **Stripe direct + Billing** | US standard 2.9% + 30¢, +1.5% international cards, +1% FX (secondary); Billing 0.7% of subscription volume pay-as-you-go; Stripe Tax ~0.5%/calculation where registered; **Mexico: Stripe works locally; Stripe Managed Payments (MoR) NOT available to Mexico-registered businesses** (37-country allowlist, multiple Dec 2026 secondary sources — verify on Stripe docs before committing). **Mexico domestic card pricing UNVERIFIED in this scout — check stripe.com/mx pricing** | **Primary route** for MXN consulting/audit/sprint invoices + subscriptions. Christian remains seller of record (IVA/tax his responsibility — accountant question, not solved by tooling) |
| **Stripe Connect** | Express pass-through cited via Polar: $2/mo + 0.25% + $0.25 per account + FX (secondary). Full Connect pricing **UNVERIFIED here** | Only if MarketOS becomes a marketplace splitting money to third parties (e.g. operators/affiliates). Not needed for selling own services — avoid complexity/KYC burden until then |
| **Polar.sh (MoR)** | Starter 5% + 50¢, Pro $20/mo → 3.8% + 40¢, Growth $100 → 3.6% + 35¢, Scale $400 → 3.4% + 30¢; +1.5% non-US cards; accepts Mexico sellers (payout via Stripe Connect Express); licence keys included | Best MoR option if selling digital product/subscription globally in USD and wanting VAT handled. ~5% is the price of not handling global tax |
| **Paddle (MoR)** | 5% + 50¢, accepts Mexico, PayPal supported, no licence keys (secondary) | Alternative MoR, more established; same 5% class |
| **Lemon Squeezy** | Stripe-owned; **new sign-ups closed 2026-11-16; all checkouts/renewals stop 2027-03-31** (multiple sources); migration path is Stripe Managed Payments — unavailable from Mexico | **Do not build. Dead end for a Mexico entity** |

**Recommendation:** Stripe (MX) direct for services now — invoicing clients in MXN/USD with payment links/checkout + Billing for retainers. Add Polar only when a self-serve digital product sells outside Mexico. Never price a retainer assuming MoR tax handling that Stripe direct doesn't provide.

## 6. Deployment

Dec 2026 checked prices (secondary comparisons of vendor pages): Render Starter web service $7/mo (512MB, 0.5 CPU), Postgres from $6/mo, Hobby workspace $0 / Pro $25/mo + compute, free services sleep after 15 min, free Postgres expires 30 days. Railway Hobby $5/mo incl. $5 usage, Pro $20/mo incl. usage, usage-billed containers + Postgres, small app+DB ≈ $8–10/mo. Fly.io smallest Machine $2.19/mo (256MB), 1GB ≈ $6.70/mo, Docker-native, per-second. Vercel Hobby $0 (non-commercial), Pro $20/mo incl. $20 usage, Python Functions/ASGI supported but serverless shape. Coolify Apache-2.0 self-hosted $0 licence + VPS (~$4–6/mo class) or Cloud $5/mo for 2 servers +$3/extra; you own backups/updates/security.

- **Render:** predictable fixed price, separate web/worker/cron. But MarketOS already has deploy/build-minutes friction there; staying means fixing blueprint/build config and paying $7 web + $7 worker + $6 Postgres ≈ $20/mo class. Viable, not obviously best.
- **Railway (recommended backend):** FastAPI + worker + Postgres in one project, usage billing suits spiky audit jobs, Git deploys, no sleep on paid. Watch usage-meter surprises; set spend alerts/limits (**verify Railway limit controls — UNVERIFIED here**).
- **Fly.io:** cheapest always-on + Docker control + regions; more ops (volumes, Postgres is largely DIY/managed add-on). Good second choice if Docker already clean.
- **Vercel:** keep for React frontend (previews pass already). Do not move long-running Python workers/agents onto Vercel Functions; Hobby is non-commercial — client-facing production needs Pro $20/mo.
- **Coolify:** Apache-2.0, full-featured self-hosted PaaS, 360+ one-click services. Cash-cheapest at scale, but Christian becomes on-call for the box holding client evidence/credentials. Revisit after revenue, with backups + hardening budget. **Not now.**

Target shape: Vercel (React) + Railway (FastAPI, worker, PostgreSQL) + object storage for evidence artefacts (**provider UNVERIFIED in this scout**) + Langfuse Cloud free. Estimated infra at pilot scale: ~$5–20/mo Railway + $20 Vercel Pro (when commercial) + $0 Langfuse/Clerk-or-WorkOS free tiers. LLM tokens and ad spend dominate, not hosting.

## 7. Observability / evals

| Candidate | Verified facts | Fit |
|---|---|---|
| **Langfuse** | MIT core except `ee/` folders (audit logs/retention/SCIM need licence key self-hosted); Cloud Hobby free 50k units/mo, 2 users, 30-day history; Core $29/mo 100k units then $8/100k; Pro $199/mo; acquired by ClickHouse 2026-01-16 per one source, stated to stay open source/self-hostable | **Adopt free tier now.** Framework-agnostic tracing for Pydantic AI/LangGraph/plain calls; traces = audit evidence support. Self-host later if client data sensitivity demands (MIT core). Watch `ee/` boundary |
| **Arize Phoenix** | Free self-host, **Elastic License 2.0** (not OSI-approved; bars offering as hosted service); hosted Arize AX free 25k spans, Pro $50/mo; Arize acquired by Dynatrace closed 2026-10-01 per one source | Fine as internal self-hosted tool; ELv2 means don't embed/redistribute as part of a MarketOS product. No advantage over Langfuse here |
| **Braintrust** | Commercial; free 1GB + 10k scores, 14-day history; Pro $249/mo 5GB/50k scores; eval/experiment-first, no seat fees; self-host Enterprise only | Best-in-class evals, wrong price pre-revenue. Revisit when verdict quality is measured against paid outcomes and $249/mo is noise |

Also note Pydantic Logfire (free 10M spans personal, Team $49/mo) if Pydantic AI adopted — compare against Langfuse, pick one, don't run both. **Evals that matter for MarketOS are domain evals** (verdict vs realised ROAS, evidence completeness, refusal correctness on simulated data) — build those as MarketOS test fixtures; no vendor supplies them.

## 8. Licence analysis — MarketOS has NO licence yet

**Current state:** No LICENSE = default copyright, all rights reserved. Others may view/fork on GitHub under GitHub ToS but have no right to copy/modify/distribute/use commercially. That protects Christian by default but (a) blocks legitimate client/partner use of any shared code, (b) creates ambiguity for collaborators, (c) makes any future open-sourcing a deliberate relicensing act. It does **not** restrict what Christian can consume — upstream licences do that.

**What choosing each implies:**

- **Proprietary (explicit LICENSE / private repo + client contracts):** Maximum control of kernel/evidence logic; sell access/services, not code. Can consume MIT/Apache/BSD freely (keep notices). Cannot vendor GPL code into anything distributed to clients (see below); AGPL effectively excluded. Best fit if audits/retainers/SaaS are the business and code is not the product.
- **Apache-2.0 (whole repo):** Anyone may use/modify/sell, including closed derivatives; explicit patent grant + NOTICE/changed-file duties; contributors grant patent rights. Signals serious open source, enterprise-friendly. Revenue must come from hosted service/support/data, not code exclusivity. Compatible consuming MIT/BSD/Apache; Apache code can go into GPLv3 works, not GPLv2-only.
- **MIT (whole repo):** Same permissiveness, shorter, no explicit patent grant. Marginally simpler, marginally less protection. Choice MIT vs Apache-2.0 does **not** change what MarketOS may vendor (both can include MIT/BSD/Apache code with notices; neither can include GPL/AGPL code and remain MIT/Apache — the combined distributed work would have to be GPL/AGPL).
- **Hybrid (recommended):** Proprietary kernel/services + Apache-2.0 for deliberately open surfaces (MCP server, client SDK, audit-report schemas, connectors). Gets ecosystem/distribution benefits without giving away the evidence engine. Requires clean directory/package boundaries and per-package LICENSE files.

**Vendoring rules by upstream licence (engineering summary, not legal advice):**

- **MIT / BSD-3 / Apache-2.0** (LangGraph, Pydantic AI, CrewAI, OpenAI Agents, Temporal, Saleor BSD-3, Medusa core MIT, Coolify/Supabase/Google MCPs Apache-2.0): safe to vendor/depend in proprietary, MIT, or Apache MarketOS. Keep copyright/licence notices; Apache: keep NOTICE, mark changed files.
- **GPLv3** (Vendure core): obligations trigger on *distribution/conveying* copies. Running modified GPL code purely server-side as SaaS generally does not trigger source disclosure (the "SaaS loophole"), **but** anything shipped to users does: frontend JS/WASM bundles, on-prem/client installs, container images given to clients, desktop/mobile apps. MarketOS delivering code/images to clients + GPL inside = must offer corresponding source under GPL. Vendure also sells a commercial licence — that, not GPL, is the route if embedding it in a client product.
- **AGPLv3** (e.g. GitStore): closes the loophole — modified AGPL code interacted with over a network must offer source to those users. Incompatible with a closed SaaS kernel. Only safe patterns: unmodified separate service at arm's length (still get advice), commercial licence, or don't use. **Do not vendor AGPL into MarketOS under any of proprietary/MIT/Apache.**
- **Source-available, not open source** — SSPL (Inngest server), Elastic License 2.0 (Phoenix, `langgraph-api` server), BSL, `ee/` enterprise folders (Mastra, Langfuse, Medusa RBAC/SSO): read each; typical bars on offering as hosted service / production use without paid licence. Using the hosted product or unmodified self-host internally is usually fine; embedding/redistributing is where it bites. Never copy `ee/` code into MarketOS.
- **No licence upstream** (some AI-dropshipping repos): all rights reserved — do not copy code/prompts verbatim, however public the repo looks.

**Action:** pick hybrid vs Apache-2.0 vs proprietary before (1) sharing code with any client/contractor, (2) vendoring anything copyleft, (3) accepting external contributions (then also CLA/DCO). Add `LICENSE` + `NOTICES`/third-party licence inventory (`pip-licenses`/SBOM) in the same PR.

## 9. Open-source ecommerce / agent repos — merge/fork assessment

| Repo | Verified facts (Nov–Dec 2026) | Verdict |
|---|---|---|
| **Medusa** (medusajs/medusa) | TypeScript/Node/Postgres headless commerce; ~37–38k★, last commit 2026-12-28; **MIT except RBAC/SSO Enterprise Edition** (proprietary, since 2026-08-11 per one source); Medusa Cloud from ~$29/mo (secondary) | **Do not merge.** It's a store backend; MarketOS is a decision layer above stores (Shopify etc.). If Christian launches own storefront later, Medusa beside MarketOS is credible; never enable EE features without licence |
| **Saleor** (saleor/saleor) | Python/Django/Postgres, GraphQL-only headless; ~23.5–23.7k★, BSD-3-Clause, active Dec 2026; Saleor Cloud exists; MCP/skills mentioned in docs per one source | **Do not merge** (Django+GraphQL monolith would swallow FastAPI services). Cleanest licence (BSD-3) + Python if a self-owned commerce backend is ever needed beside MarketOS |
| **Vendure** (vendurehq/vendure) | TypeScript/NestJS/GraphQL; ~8.5–8.7k★, active 2026-12-29; **GPLv3 Community or commercial licence** (plugin exception reported); Vendure Cloud beta, GA planned Q1 2027 (secondary) | **Do not merge/vendor.** GPL + TS. Only via commercial licence as separate store backend, if ever |
| **Spree** (spree/spree) | Ruby, BSD-3-Clause, ~15.9k★ (2026-11-30), MCP server + agent skills claimed | Separate-store option only; Ruby stack mismatch. **No merge** |
| **ndgigliotti/shopify-spy** | Python CLI/library scraping Shopify/Woo/Magento/etc. product data; MIT, 132★/60 forks (2026-12-28), agent-skill packaging | Small but on-brief: possible *dependency* (not merge) for competitor catalog evidence — only with ToS/robots/rate-limit review; scraping evidence must be labelled as such in kernel. Quality **UNVERIFIED** beyond metadata |
| **nexscope-ai/eCommerce-Skills** | MIT prompt/skill pack (markdown), ~1,980★, dropshipping-product-research skill marked Beta; no binaries/API keys, links to separate Nexscope MCP/APIs | Idea mine only. Prompt packs are not a moat and quality is unproven; do not import prompts wholesale into client deliverables without testing + attribution |
| **AI-Cross-Border-Ecommerce-Agent-Toolkit** | MIT, Python, 1,615★/1,183 forks, created 2026-10-13, **last push 2026-10-18, no releases**; Shopee-Brazil-oriented SOPs; fork/star ratio makes adoption unreadable | **Avoid.** Stale, unreleased, marketplace-specific compliance risk |
| **gitstore-dev/GitStore** | AGPL-3.0, 20★, early development, Git-backed catalogue | **Avoid.** AGPL + immature |
| **shopevy/platform** | MIT, TypeScript, 12★, pre-1.0, AI storefront designer claims | **Avoid.** Too immature to evaluate |
| **codespar/mcp-dev-latam** | MIT, 280★, LATAM commerce MCP servers (Pix, NF-e, logistics, messaging incl. Mexico); only Stripe ACP live per its README summary, others deprecated — **verify** | Watchlist for LATAM logistics/messaging MCP ideas; do not depend until live-service claims verified |

**Pattern:** there is no mature open-source "AI dropshipping decision engine" to merge — the space is prompt packs, scrapers, and store backends. That is good news for MarketOS differentiation and means **build the kernel, borrow only permissive libraries**. Any repo without a licence, with AGPL, or with `ee/` code is excluded from vendoring regardless of stars.

## 10. Datasets / signals APIs (brief)

- **Meta Ad Library API (official):** free, but developer app + identity verification, days not minutes; outside EU mainly political/social-issue ads with spend/impression bands; ordinary commercial ads return creative/dates/placements, no performance numbers, inactive ads drop out. Useful for creative evidence, not ROAS truth.
- **Google Ads Transparency Center:** web UI, **no general public API**; only political-ads BigQuery dataset. Commercial competitor research requires third parties.
- **TikTok Commercial Content Library / Creative Center:** EU-scoped, research-application gated; Creative Center top-ads data via third parties.
- **Third-party ad-library APIs (Oct 2026 comparison):** AdLib from $29/mo (12 libraries, MCP, history), SearchAPI.io from $40/mo, ScrapeCreators $47 PAYG, Adyntel from $44/mo, Apify actors from ~$0.75/1k Meta ads. All are scrapers of public libraries — reliability/ToS risk sits with MarketOS if resold as evidence; label provenance, cache, and never present library presence as performance.
- **Recommendation:** start with official Meta library (manual/API) + Google Ads/GA MCP evidence from the *client's own accounts* (real numbers beat competitor spy data); buy a third-party ad-library API only when a paid audit needs competitor creative at scale, per-engagement, not as standing subscription. Trend/supplier APIs (AliExpress etc.) **not verified in this scout — UNVERIFIED, needs separate pass** before any supplier-quote automation.

## 11. Ranked recommendations

1. **Licence PR first (hybrid proprietary core + Apache-2.0 open surfaces, or Apache-2.0 whole repo)** + third-party licence inventory. Unblocks client sharing and all vendoring decisions.
2. **Deploy pilot stack:** Vercel Pro frontend + Railway FastAPI/worker/Postgres + Clerk *or* WorkOS issuer into existing RS256 verifier + Langfuse free. Target: one real client workspace live, not more framework code.
3. **Pydantic AI pilot in one `services/` module** with typed evidence output + fail-closed kernel validation + Langfuse trace. Measure vs current implementation before spreading.
4. **Stripe MX direct** for audit/sprint/retainer billing (payment links + Billing); Polar only for future global digital product. Explicitly not Lemon Squeezy, not Clerk Billing (Mexico), not Connect yet.
5. **Read-only evidence connectors:** Google Ads MCP + GA MCP (Apache-2.0, self-hosted) and Meta Ads MCP read/reporting behind approval rules; Shopify via Admin API, not MCP. Expose MarketOS read-only MCP later as distribution.
6. **Postgres-native job/idempotency layer now; Temporal Cloud** when a paid multi-day sprint exists. LangGraph only for a proven graph/HITL need, library-only.
7. **Domain eval fixtures** (simulated-data refusal, evidence completeness, verdict-vs-outcome) in CI before any Braintrust spend.

## 12. What NOT to build / adopt

- No autonomous multi-agent crew as kernel (CrewAI/AutoGen/AG2), no AutoGen anything (archived), no Mastra TS split, no Claude Agent SDK in client runtime.
- No home-grown auth/passwords/MFA/SSO, billing/tax engine, or durable-execution engine.
- No merging Medusa/Saleor/Vendure/Spree into MarketOS; no AGPL/GPL vendoring; no copying `ee/`, SSPL, or ELv2 code; no unlicensed repo code/prompts.
- No Lemon Squeezy, no Stripe Managed Payments plan from Mexico, no Clerk Billing plan from Mexico (verify current availability before any reversal).
- No MCP write path to ad budgets/campaigns bypassing human approval; no scraper evidence presented as performance truth.
- No Coolify/self-hosted production box, Braintrust, Auth0, or Temporal self-hosting pre-revenue — ops and licence cost without client value.
- No second observability stack (Langfuse *or* Logfire), no LangGraph Platform server without ELv2 review.

## 13. Open verifications before committing money/code

Claude Agent SDK licence text; Stripe Mexico domestic pricing + Managed Payments country list on official Stripe pages; Clerk Billing Mexico availability on official docs; Railway spend-limit controls; Meta Ads MCP write-rule enforcement details; Shopify UCP agent-profile requirements; Trigger.dev incident scope (if ever reconsidered); supplier/trend APIs (separate scout); object-storage provider for evidence artefacts.

---

## Sources (accessed 2026-12-29)

Agent frameworks / durability / hosting pricing:
- https://www.ainomam.com/post/ai-agent-framework-ranking-december-2026-github-stars
- https://notiontech.com.au/best-open-source-ai-agent-frameworks-github-2026/
- https://www.dreaming.press/posts/ai-agent-frameworks-github-ranked-by-stars-2026.html
- https://aiagentduo.com/frameworks/ai-agent-frameworks/
- https://getbuildstack.ai/ai-agent-harnesses/
- https://vercel.com/i/inngest-vs-triggerdev-vs-temporal
- https://aicraftguide.com/article/inngest-vs-triggerdev-vs-hatchet-vs-temporal-ai-agent-jobs-2026
- https://resources.rework.com/tools/ai-data-infra/best-durable-execution-platforms-for-ai-agents
- https://resources.rework.com/tools/ai-data-infra/best-langgraph-alternatives
- https://www.toolworthy.ai/blog/best-ai-agent-frameworks
- https://maldives7700-commits.github.io/guides/en-ai-agent-framework-hosting-pricing-langgraph-crewai-mastra-2026.html

MCP:
- https://humblytics.com/blog/best-mcp-servers-for-marketers
- https://www.digitalapplied.com/blog/official-mcp-servers-for-marketing-teams
- https://www.datadrew.io/blog/best-mcp-servers-for-ecommerce/
- https://loopvoice.ai/blog/mcp-servers-for-ecommerce
- https://mirafive.io/blog/marketing-mcp-servers/

Identity / billing:
- https://clerk.com/articles/clerk-pricing-explained
- https://clerk.com/articles/how-to-evaluate-authentication-providers-a-developer-s-checklist-3
- https://www.propelauth.com/post/best-managed-auth-for-startups-in-2026
- https://www.buildbase.app/compare/best-tools-to-add-login-and-payments
- https://www.codenation.dev/guides/choosing-your-saas-stack/
- https://apihiver.com/blog/saas-api-stack
- https://feedsmonitor.com/article/lemon-squeezy-shutting-down-in-2027-exact-fee-math-comparing-paddle-4e2089ae6e
- https://migratefromlemonsqueezy.com/lemon-squeezy-alternative-mexico
- https://morswitch.netlify.app/country/mexico/
- https://feerouter.com/route/mexico-founder-at-25k-mrr

Deployment / observability:
- https://vercel.com/i/best-python-hosting
- https://jesusiniesta.es/blog/best-app-deployment-platforms-2026
- https://devopsfirm.com/blog/best-app-deployment-platforms-for-startups/
- https://sapphirekit.com/blog/best-developer-centric-web-hosting/
- https://opensourcepicks.com/apps/coolify/
- https://9io.ai/blog/llm-observability-tools-compared
- https://ecorpit.com/llm-observability-langfuse-langsmith-braintrust-phoenix-opik-2026/
- https://www.dnotifier.com/alternatives/langfuse/
- https://devopsfirm.com/blog/best-llm-tracking-tools/

OSS commerce / agent repos:
- https://medusajs.com/kb/migrations-and-platforms/open-source-ecommerce-platforms
- https://pickopensource.com/alternatives/bigcommerce
- https://hub.iflow.bot/blog/how-to-choose-an-ecommerce-platform
- https://www.owerczuk.dev/en/blog/medusa-vs-vendure-vs-saleor
- https://github.com/ndgigliotti/shopify-spy
- https://www.neugi.com/riset/artikel?slug=riset-399-ai-cross-border-ecommerce-agent-toolkit
- https://github.com/shopevy/platform
- https://github.com/gitstore-dev/GitStore
- https://opensourcedex.com/tool/ecommerce-skills
- https://agentsllm.dev/skill/spree

Licences / signals:
- https://www.rightshold.com/answers/can-i-use-mit-gpl-or-agpl-code-in-a-closed-source-saas
- https://devops.majbase.com/open-source-licenses-guide
- https://lifehacker.dev/hacks/license-your-repo-audit-the-copyleft-dependency/
- https://www.infoworld.com/article/2171288/github-finally-takes-open-source-licenses-seriously.html
- https://adlibapi.com/blog/best-ad-library-apis
- https://openadlibrary.com/blog/ad-library-api/
- https://api.sh/ad-library-api


---

# 06a — Christian's paid AI stack, part 1: OpenAI Codex and Cursor (now Grok Build)

**Access date for all web sources: 2026-12-29** (America/Mexico_City; some crawlers stamp 2026-12-30 UTC).
**Scope:** MarketOS (Python/FastAPI/React, `ChristianV997/MarketOS`), agents-as-organization, fail-closed evidence, human approves spend.
**Method:** Official docs first (OpenAI `learn.chatgpt.com`, SpaceXSI/Grok `docs.grok.com`), then dated secondary pricing/comparison pages where official pages omit dollar prices. Anything not found in a source below is marked **UNVERIFIED**. Christian's actual plan names were not provided to this scout — tier identification below is arithmetic inference, not account verification.

> **Headline changes since the names in the brief:** (1) Codex is no longer a separate product — it lives inside ChatGPT plans, current top model GPT-6.3 Astra (launched 2026-12-11 per secondary sources). (2) **Cursor was renamed Grok Build on 2026-11-30** after SpaceX's August 2026 acquisition, and new customers are sold "The X Subscription" (Plus $8 / Premium $30 / Super $100 / Ultra $200) since 2026-10-12; legacy Pro $20 / Pro+ $60 / Ultra $200 continue only for existing subscribers and switching is "optional and permanent" [official legacy-plans page]. Do not let Christian switch off a legacy Cursor Pro casually — see Cost.

---

## 1. OpenAI Codex

### 1.1 Products / surfaces (verified, official pricing + best-practices pages)

| Surface | What it is | Notes |
|---|---|---|
| Codex CLI | Terminal agent in local repo; open source (`openai/codex`, Apache-2.0 per secondary) | Scriptable via `codex exec`; `codex exec --cloud` for non-interactive cloud runs since CLI 0.175.0 (2026-12-09, secondary); legacy `codex cloud`/`codex apply` removed |
| IDE extension | Chat beside code, open files/selections as context | VS Code, Cursor/Grok Build, Windsurf; Xcode and JetBrains have own integrations (secondary) |
| ChatGPT desktop app | Codex mode in desktop app; visual diff review, worktrees, scheduled tasks, multiple chats | Shares `config.toml` with CLI + IDE extension (official) |
| Codex cloud / web / iOS | Remote workspace per task, keeps working while laptop sleeps; connect GitHub/GitLab, review diff, commit or open PR | Plus and above; **not** in Free/Go, and **not** available to API-key sessions (official) |
| ChatGPT integration | Same account/allowance; from Dec 2026 ChatGPT + Codex share one token-based allowance on Plus/Pro/Business (official pricing page describes shared allowance; exact rollout date per secondary: 2026-12-14) | Heavy ChatGPT reasoning/image use now eats coding capacity; Instant text replies don't count (official) |
| GitHub code review + Slack | Automatic PR reviews or reactive `@Codex` review; Slack integration | Plus+ cloud integrations (official). API-key sessions excluded |
| SDK / app server | Programmatic harness | Codex-as-MCP-server was **removed 2026-09-05** (official blog update) — don't design around it |

Latest CLI: 0.180.0 (2026-12-23, official changelog via search). Release cadence is weekly-ish; pin versions in scripts.

### 1.2 Models, modes, context (verified, official Models + Pricing pages)

| Model | Role per OpenAI | Availability / context |
|---|---|---|
| **GPT-6.3 Astra** | Hardest end-to-end work: trace bug across services, fix, test; coding + visual design + analysis; audio/video input | Plus/Pro/Business/Enterprise/Edu; on Plus reasoning = Light/Medium only (Pro adds higher). Context raisable to **872,000 tokens** via `model_context_window` in `config.toml` |
| **GPT-6.2 Sol** | Everyday coding, writing, multi-source work — recommended default for most tasks | Same plans; also 872k max context. Typical task 2–15 credits (official) |
| GPT-6.1 Terra | Fast/efficient writing, vision, computer use | Plus+ |
| GPT-6 Luna | Focused, repeatable, high-volume tasks (extraction, classification, focused coding); start at High effort | Only model on Free/Go (desktop app, rollout-gated); supports Max, not Ultra |
| GPT-6.1 Sol (additional) | Earlier Sol, 500,000-token default context | Still listed; GPT-5.6 Sol/Terra removed from picker 2026-12-02, GPT-5.5 retired for ChatGPT sign-in 2026-10-14 (API-key sessions unaffected) |

- **No third-party models in Codex** (no Claude/Gemini) — secondary, consistent with official model list.
- **Modes:** Plan mode (`/plan` or Shift+Tab — gather context, ask clarifying questions, plan before coding); reasoning efforts Light/Low → Medium → High → Extra High; **Max** = more reasoning time on one task; **Ultra** = subagents in parallel on parts of a task; **Persistent mode** (Astra, ∞ toggle / `/persistent`) = works through several stages alone, "can use substantially more tokens" (official). Fast mode = same model, faster tokens, 2–2.5× allowance; Ultrafast 6–8×, Pro $200 (Sol only) / Pro $500 (official speed page via search + secondary).
- **Subagents:** first-class; custom agents with different roles/tools/MCP; `/subagents` to switch threads; `codex exec --subagents/--no-subagents` (0.179.0, secondary). This is the native mechanism for "one agent per MarketOS module" inside Codex.
- Default context window for Astra/Sol when not raised: **UNVERIFIED** in pages read (only the 872k ceiling and GPT-6.1 Sol's 500k default are stated). Don't quote a default.

### 1.3 Skills, MCP, AGENTS.md, slash commands, automations (verified, official)

| Mechanism | Verified facts |
|---|---|
| `AGENTS.md` | Open-format "README for agents", auto-loaded before work. Layers: global `~/.codex/AGENTS.md`, repo root, nested subdirectories — closer file wins. `/init` scaffolds it. Keep small; cover layout, run/build/test/lint commands, PR expectations, do-not rules, definition of done. Reference a `code_review.md` from it for consistent review. Pair with pre-commit/linters/type-checkers — instructions alone don't enforce |
| Skills | Folder with required `SKILL.md` (name+description frontmatter) + optional `scripts/`, `references/`, `assets/`. Global `~/.agents/skills`, repo `.agents/skills`. Progressive disclosure: metadata first, body on selection. Explicit (`$skill-name` / `/skills` browser) or implicit by description match. `$skill-creator` scaffolds. **Plugins** are the installable distribution unit bundling skills+connectors |
| MCP | STDIO and Streamable HTTP with OAuth. `codex mcp add`, `/mcp` / `/mcp verbose` / `/mcp login <name>`. Config in `~/.codex/config.toml` (personal) or `.codex/config.toml` (repo). Warning (official): every MCP server adds context and consumes allowance — disable unused ones |
| Slash commands (CLI, official page via search) | `/plan`, `/review` (vs base branch / uncommitted / commit / custom), `/init`, `/model`, `/permissions`, `/approve` (retry auto-review denial), `/agents`, `/subagents`, `/skills`, `/mcp`, `/status` (usage/session; monthly spend since 0.179), `/compact`, `/resume`, `/fork`, `/experimental`, `/apps`, `/debug-config`, `/persistent`. Desktop app adds `/goal`, `/worktree`, `/local`, `/cloud` (secondary cheat-sheet — verify in-app) |
| Scheduled tasks / automations | In ChatGPT desktop app: Scheduled page → project + prompt + cadence + local vs dedicated Git worktree; prompt can invoke skills. Good for commit summaries, bug scans, CI-failure checks, release notes. Caveat (secondary): local-folder tasks need the machine on/awake with app running. CLI has no built-in scheduler — use external cron + `codex exec` (secondary) |
| Memories | Local context carried across sessions (official customization page); treat as convenience, not evidence |

### 1.4 Sandboxing / approvals (verified, official)

- OS-level sandboxing with two knobs: **approval policy** (when to ask: `on-request` default, `never`, or granular per-category) and **sandbox mode** (read-only → workspace-write → broader; what files/network are reachable). Secondary comparison states network is off locally by default — **treat as likely but re-verify in Christian's config**.
- Approvals reviewer: `user` (default) or `auto_review`; CLI 0.180.0 reportedly made automatic approval review the default for eligible workspace-write sessions (secondary review) — check `/permissions` before assuming a human gate. `/approve` retries a denied action; 0.179.0 requires separate approval before retrying a sandboxed command outside the sandbox.
- **MarketOS fit:** this is the strongest fail-closed story of the two tools — read-only sandbox for research/audit agents, workspace-write + on-request approvals for coders, never `never`/full-access for anything touching spend, supplier orders, or ad accounts. Sandbox ≠ spend control: a sandboxed agent with a Meta/Shopify MCP token can still spend; keep those tokens out of agent configs entirely (human executes spend changes, per org design).

### 1.5 Pricing (USD list, before tax; official page omits dollars — prices from dated secondary pages reading OpenAI's pages 2026-12-26/29)

| Plan | Price/mo | Codex included |
|---|---|---|
| Free | $0 | GPT-6 Luna, desktop app only, rollout-gated |
| Go | $8 | Same, lightweight |
| **Plus** | **$20** | Web, CLI, IDE, iOS, cloud, GitHub review, Slack; Astra/Sol/Luna; credits to extend |
| Pro | $100 / $200 / $500 | More weekly usage per tier, **no 5-hour limit**; Ultrafast from $200 |
| Business Standard | $25/seat ($20 annual, 2+ seats) | Same 5-hour estimates as Plus; admin/SSO/MFA, larger cloud VMs, no training by default |
| Business Premium | $125/seat ($100 annual) | More usage, weekly limit only |
| Enterprise/Edu | Quote / flexible credits | No fixed rate limits on flexible pricing |
| API key | Pay-as-you-go | CLI/SDK/IDE only, **no cloud/GitHub review/Slack**. Astra $8 in / $0.40 cached / $40 out per 1M tokens; GPT-6.2 Sol $2 / $0.10 / $10 (official pricing page) |

Plus/Standard-Business estimated local messages per 5 hours (official, estimates not caps; weekly limit also applies; cloud tasks may use more): Astra 18–150, GPT-6.2 Sol 17–180, GPT-6.1 Terra 35–285, Luna 350–3,000. Credits beyond allowance: Astra 200/10/1,000 and Sol 50/2.5/250 credits per 1M in/cached/out (official).

**Which tier is ~400–500 MXN?** At 19.8971 MXN/USD (2026-12-29 reference rate), $20 = **~398 MXN** → **ChatGPT Plus**, almost exactly (consistent with the 399 MXN Apple-billed ChatGPT Plus already in Christian's records). $25 Business-annual-equivalent = ~497 MXN is arithmetically possible but Business needs 2+ seats and is a workspace product — **UNVERIFIED and unlikely**. Pro $100 = ~1,990 MXN is out of the stated band. So: plan around Plus limits — a few focused sessions/week per OpenAI's own framing, 5-hour + weekly caps shared with ChatGPT. That is the binding constraint on Codex as an always-on org member; Luna for bulk/repeatable work stretches it ~20× vs Astra.

### 1.6 Strengths / weaknesses for MarketOS (secondary comparisons + official positioning; label: opinion-grade)

- **Strengths:** delegated-task workflow (describe outcome → sandbox/cloud → review diff/PR) fits PR-based merging Christian already does with Claude+Codex; cloud tasks + GitHub `@Codex`/automatic review; worktrees + subagents for parallel module work; strongest permission model; AGENTS.md/skills are open formats shared with Cursor (below); Astra positioned for cross-service bug tracing — directly relevant to MarketOS's service layer. One July 2026 study (data to Nov 2025, so pre-GPT-6) found 90.0% of Codex agent PRs merged vs 53.8% Cursor, but adjusted gap (73.5% vs 63.9%) was **not significant (p=0.164)** — do not quote the raw gap as proof.
- **Weaknesses:** OpenAI-models-only; no Tab-style inline completion (weakest keystroke-level loop); Plus allowance is small and now shared with ChatGPT; model churn/retirements break saved configs and scheduled tasks (GPT-5.5, 5.6 removals in Oct–Dec 2026); API-key mode loses cloud/review features, so CI automation is a separate bill; Persistent/Ultra/Fast modes burn allowance fast — needs spend discipline.

---

## 2. Cursor — now Grok Build (SpaceXSI)

### 2.1 What it is now (verified: official docs + dated secondary)

Renamed **Grok Build 2026-11-30**; `cursor.com/pricing` redirects to `grok.com/pricing`; `@Cursor` in Slack/GitHub/Linear/Jira replaced by `@Build` from 2026-12-07 (secondary). Surfaces: VS Code-based desktop editor (Tab + Agent), **Agents Window** (agent-first workspace, rewritten version in open beta from 2026-11-30), **Cloud Agents** (formerly Background Agents; isolated remote VMs, multi-repo, web/desktop/Slack/GitHub entry), **Grok Build TUI** (terminal companion), **Bugbot** (PR review), Automations, Marketplace (plugins/skills/MCP/templates), TypeScript/Python SDK (`@cursor/sdk` — package name unchanged per official evals page), iOS app (legacy Start page mentions it; general availability **UNVERIFIED**).

### 2.2 Agent modes (secondary docs-mirrors + guides, consistent across sources; official mode page not directly read — treat names as verified, shortcuts as likely)

| Mode | Edits? | Use |
|---|---|---|
| Tab | On accept | Multi-line completion, next-edit prediction while Christian types; rules don't affect it |
| Agent | Yes | Default: multi-file edits, terminal, browser, MCP, checkpoints/restore |
| Plan | Not until Build approved | Research codebase, clarifying questions, editable Markdown plan (`.cursor/plans/`); MCP available |
| Ask | No | Read-only exploration/explanation — the safe research mode |
| Debug | Instrumentation first, then fix | Hypotheses + logging + runtime evidence before targeted fix |
| Design (Agents Window browser) | Yes | Point at running UI (Cmd+Shift+D) — useful for MarketOS React surfaces |
| Multitask | Yes | Parallel background subagents in one chat (one secondary source; **UNVERIFIED** in official docs read) |

Mode ≠ model: separate pickers. Each mode starts its own context (switching mid-task ≈ fresh start — start a new chat per task).

### 2.3 Models and context (verified, official Available-models page, updated 2026-12-03)

- **First-party (included pool):** Grok 4.7 (flagship, hardest/longest tasks; **256k context, 500k long-context** at 2× standard / 3× Fast rates; $2/$6 per 1M in/out standard, $4/$12 Fast), Grok 4.6, Grok 4.5, **Composer 2.5** (fast, cost-efficient, interactive coding; **200k context**; $0.50/$2.50 per 1M, Fast variant $3/$15). Free/Plus get only these.
- **Third-party (Premium+ / Teams / Enterprise / legacy Pro, Pro+, Ultra):** Claude Haiku/Sonnet/Opus 5.5, Claude Fable 5.1/5.2, Gemini 4 Carbon/Hydrogen/Argon, Gemini 3.8 Flash, Muse Wonder, GPT-5.6 Terra/Luna (note: older GPT than Codex's GPT-6.3 — verify picker), GLM 5.2, Kimi K3 — via direct pick or **Router** (Cost/Balance/Intelligence auto-routing; routed model identity hidden by default). Billed at API list price, no markup claimed; on The X Subscription from prepaid credit, **not included**; on legacy plans from the included "Other Models" monthly pool.
- **Auto** balances intelligence/cost/reliability. BYO API keys supported (Settings > Models).
- Context ceilings vary by model (Composer 200k; Grok 4.7 256k/500k; Claude Opus 5.5 offers 300k/1m in automations per official automations page). A generic "200k per chat" figure appears in secondary guides — **do not treat as universal**.

### 2.4 Rules, MCP, skills/plugins, Bugbot, automations (verified, official docs)

| Mechanism | Verified facts |
|---|---|
| Rules | Project rules `.cursor/rules/*.mdc` (version-controlled; types: Always Apply, Apply Intelligently, glob-scoped, Manual; `@rule-name` to mention). User rules global; Team Rules org-wide. **Rules apply to Agent chat only — not Tab, not Bugbot** (official). Legacy `.cursorrules` deprecated |
| `AGENTS.md` | Plain-Markdown alternative, auto-picked-up from root; nested files combine, most specific wins (secondary). Grok Build also reads `CLAUDE.md` the same way (official rules page) — big for sharing instructions with Claude Code |
| MCP | External tool servers for Agent + Cloud Agents + Automations; marketplace of vetted servers; team allowlists (local vs cloud lists, `server:tool` syntax, per-server tool restriction + network policy on Enterprise). Connecting a server grants **every** tool it exposes (official warning); if MCP auth fails in an automation, the run **continues without those tools** — a fail-open behavior MarketOS must design around (evidence agents must check tool presence, not assume it) |
| Skills | Open Agent Skills standard, `SKILL.md` folders, auto-discovered; project `.agents/skills/` **and** `.cursor/skills/`, user `~/.cursor/skills/`; invoke with `/`. Built-ins include `/create-rule`, `/create-skill`, `/migrate-to-skills`, `/review`, `/review-bugbot`, `/automate`. Publish to team marketplace to share |
| Plugins / Marketplace | Plugin bundles MCP servers + skills + subagents + rules + hooks; team/private marketplaces; review before installing (official hardening page). VS Code extensions carry over (editor is VS Code-based) |
| Cloud Agents | Remote isolated VMs, multi-repo, open PRs; `&` prefix in CLI pushes a conversation to cloud; Agents Window moves agents local↔cloud. Premium+ on new plans; included on legacy Pro/Pro+/Ultra |
| Bugbot | Automated PR review for bugs/quality; `.cursor/BUGBOT.md` for custom rules (secondary); Autofix (secondary); managed agents also include Security Review, Vulnerability Remediation, PR Routing & Approval (can approve low-risk PRs — **disable auto-approve for MarketOS**; human merges). Bugbot reviews only with team-allowed models; if all blocked, check finishes `neutral` (official) — a silent no-review state to watch |
| Automations | Cloud agents on schedule (cron) or events: GitHub/GitLab/Bitbucket PR+push triggers (GitHub richest: labels, CI completed, review submitted, workflow completed…), Slack, webhooks, Linear, Sentry, PagerDuty. Tools: comment/approve PR, request reviewers, Slack, MCP, memories (`MEMORIES.md` across runs — caution with untrusted input), computer use. Billed as cloud-agent usage at model API pricing. Fork PRs not supported. Terraform provider exists (`cursor_platform_workflow`) |

Approvals/execution: Settings > Agents > Approvals & Execution — Auto-review or Allowlist (secondary guide); terminal + MCP calls need approval by default (secondary comparison); `.cursorignore` exclusions; TUI has permission/sandbox settings, and an Agent SDK local sandbox that "fails closed" on approval-needing calls (official SDK page). Exact default posture in Christian's install: **UNVERIFIED** — check before trusting.

### 2.5 Pricing (USD list before tax)

**New customers — The X Subscription** (official legacy page confirms structure; dollar figures from secondary pages reading grok.com/pricing 2026-12-24/25):

| Plan | Price/mo | Annual | Included |
|---|---|---|---|
| Free | $0 | — | Limited Agent/Chat, first-party models only |
| Plus | $8 | $80/yr | Base **weekly** pool, first-party only (Grok 4.7/4.6/4.5, Composer 2.5); Grok/X benefits; no cloud agents/Bugbot per secondary |
| **Premium** | **$30** | $300/yr | 4× Plus pool; Cloud Agents, Automations, Bugbot, Origin hosting; third-party models at API list (prepaid credit) |
| Super | $100 | $1,000/yr | 15× pool, priority access |
| Ultra | $200 | $2,000/yr | 50× pool, earliest access |
| Teams | $30/$100/$200 per seat | Monthly only | Premium/Super/Ultra seat each; pools don't share between seats |
| Enterprise | Custom | — | Pooled usage, SCIM, audit logs, invoicing |

**Legacy (existing subscribers only, official):** Hobby free; Start ₹649 (India only); **Pro $20**, **Pro+ $60**, **Ultra $200**; Teams Standard $40/seat, Premium $120/seat (5× Standard). Legacy = two **monthly** pools (first-party + Other Models included third-party usage); Pro/Pro+/Ultra include unlimited Tab, Bugbot, Cloud Agents, Automations, Origin, SDK. On-demand overage off by default for individuals (set spend limit); on by default for Teams. Switching to X Subscription is optional and **permanent**, drops included third-party allowance, moves to one weekly first-party pool shared with Grok apps.

**Which tier is ~400–500 MXN?** $20 = ~398 MXN → **legacy Cursor Pro $20** fits exactly. Alternatives: Premium annual $300/yr = $25/mo equivalent = ~497 MXN/mo (but billed $300 upfront ≈ 5,969 MXN — wouldn't look like a 400–500 monthly charge); Plus $8 = ~159 MXN is too low unless topped up with third-party credit. **UNVERIFIED which Christian holds** — if it's legacy Pro, it is now a grandfathered asset: same money buys included Claude/GPT/Gemini pool + Bugbot + cloud agents that new buyers need $30/mo **plus** API-list credit for. Recommendation: do not switch/unify without a written comparison against his actual usage.

### 2.6 Strengths / weaknesses for MarketOS (opinion-grade, sources as §1.6)

- **Strengths:** best interactive loop (Tab + Agent beside the diff) for React/FastAPI work Christian steers himself; multi-provider model choice in one editor (Claude/GPT/Gemini/Grok/Composer) — useful second opinions without another subscription, *if* legacy pool or credit covers it; Composer 2.5 fast/cheap for routine edits; Plan/Ask/Debug modes map cleanly to org roles; Bugbot + automations are the richest PR-event automation surface; reads `AGENTS.md` **and** `CLAUDE.md`; `.agents/skills` shared with Codex.
- **Weaknesses:** pricing/ownership churn (acquisition, rename, repricing in one quarter) — plan terms can move under him; third-party models now metered at API list on new plans (cost surprises; Router hides which model ran by default — bad for evidence provenance unless visibility is turned on); rules don't bind Tab/Bugbot; MCP-auth failure in automations fails open (continues without tools); autonomous multi-file mode can overshoot intent/incidental rewrites (secondary) — needs tight scope + review; editor-centric: parallel org work needs Agents Window/cloud discipline, not one chat.

---

## 3. Together in one repo: GitHub workflow, shared config, collision avoidance

### 3.1 GitHub PR workflow (verified features; workflow design is recommendation)

| | Codex | Cursor / Grok Build |
|---|---|---|
| Create PR | Cloud task → commit/PR; CLI/desktop via git/`gh` | Cloud Agent/automation → PR (default-on tool); local Agent via git/`gh` |
| Review PR | Automatic reviews or `@Codex` on PR (Plus+); `/review` locally vs base branch | Bugbot automatic review; `/review-bugbot` locally; automations on PR opened/pushed/CI-completed/review-submitted |
| Fix review comments | Agent session addressing feedback (secondary) | Marketplace template "fixing PR review comments"; automation triggers on review comments |
| Merge | Human (no auto-merge feature found — **UNVERIFIED** as a negative) | PR Routing & Approval can approve low-risk — **keep off**; human merges |

Recommended MarketOS loop: one agent authors on a branch → CI (tests/lint/typecheck) → the *other* tool reviews (Codex review on Cursor-authored PRs and vice versa; never author = sole reviewer) → Christian approves verdict/price/spend and merges. Both review bots are advisory evidence, not gates; required status checks + branch protection are the gate.

### 3.2 Shared instruction files and MCP (verified paths)

- **`AGENTS.md` is the shared constitution**: Codex reads it natively (root + nested, closer wins); Grok Build reads it automatically; Claude Code reads `CLAUDE.md`, which Grok Build also reads. Keep one canonical `AGENTS.md` (layout, test commands, fail-closed rules: no simulated-data verdicts, no spend execution, evidence citations required, module boundaries) and make `CLAUDE.md` a thin pointer to it — or vice versa; do not maintain two divergent copies. `.cursor/rules/*.mdc` are Cursor-only (Codex won't see them — inference from official docs listing only AGENTS.md; **UNVERIFIED** as explicit negative), so anything safety-critical must live in `AGENTS.md`, with `.mdc` rules only for editor-specific, glob-scoped style guidance.
- **Skills:** repo `.agents/skills/` is read by **both** Codex and Grok Build — the shared workflow library (audit checklist, PR-review routine, module runbooks). Cursor-only extras can live in `.cursor/skills/`.
- **MCP:** same servers, different config files — Codex `~/.codex/config.toml` / `.codex/config.toml`; Cursor `.cursor/mcp.json` (secondary) + dashboard/integrations for cloud. Maintain a single documented server list (name, transport, auth, allowed tools) in the repo and generate both configs from it; pin versions; read-only tokens for research agents; **no ad-account, supplier-order, or payment MCP tokens in any agent config**. Remember each MCP server costs Codex allowance/context — enable per-role, not globally.
- **Provenance:** turn on Grok Router model-visibility if available on his plan, and record model + tool + prompt-file version in every PR description — evidence architecture needs to know who/what produced a claim. (Visibility toggle verified for team admins; individual-plan availability **UNVERIFIED**.)

### 3.3 Collision avoidance (recommendation built on verified mechanisms)

1. **One branch + one worktree per agent task.** Codex desktop/CLI worktrees and Cursor Agents Window/cloud VMs exist precisely for this; official Codex guidance: don't run live tasks on the same files without worktrees. Naming: `agent/<tool>/<module>/<slug>`.
2. **Module ownership map in `AGENTS.md`:** each MarketOS service module has one owning agent role at a time; cross-module changes require a plan first (Codex Plan mode / Cursor Plan mode) and Christian's OK.
3. **No two agents on the same files concurrently**, even in different tools — serialize by PR: second agent rebases on merged main, never merges the first agent's unmerged branch into its own without noting it.
4. **Draft PRs early** as the coordination signal (who is touching what), with scope + files-touched list; automations trigger on draft-opened if wanted.
5. **Fail-closed checks:** CI must pass; review bot `neutral`/skipped (Bugbot model-block, MCP auth failure) counts as *no review*, not approval; agents must state tests run with output, or "not run" — never implied.
6. **Spend firewall:** neither tool gets credentials that can spend (Meta/TikTok/Shopify/supplier). Agents propose; Christian executes. Set on-demand/credit spend limits in both dashboards (Cursor legacy: off by default for individuals — keep it off or capped; Codex credits: buy deliberately, not auto-top-up — auto-purchase behavior **UNVERIFIED**).

---

## 4. Role recommendation in the multi-tool org

| Org role | Primary tool | Why / settings |
|---|---|---|
| Coordinator / intake (Christian + Muse) | — | Assigns module, scope, evidence bar; approves verdicts, prices, merges, all spend |
| **Implementer (delegated, well-scoped tickets)** | **Codex** (Sol everyday, Astra for cross-service) | Sandbox + cloud + worktrees; workspace-write, approvals on-request; PR + test evidence as deliverable |
| **Implementer (interactive, UI/React, steering line-by-line)** | **Cursor/Grok Build Agent + Tab** (Composer 2.5 routine, Grok 4.7 hard) | Editor loop, Design mode for running UI; Plan mode before multi-module changes |
| **Reviewer** | The tool that did **not** author: Codex `@Codex`/automatic review ↔ Bugbot + `/review` | Independent second model family; `code_review.md` referenced from `AGENTS.md`; human merges |
| **Researcher / auditor (read-only)** | Codex read-only sandbox or Cursor Ask mode; Luna/Composer for bulk extraction | No write access, no spend tokens; cited sources or "unverified" labels; MCP read-only |
| **Debugger** | Cursor Debug mode (runtime evidence) or Codex Astra trace-across-services | Whichever reproduces first; fix lands as its own PR |
| **Maintenance automations** | Cursor automations (PR/CI events) + Codex scheduled tasks (daily summaries, drift checks) | Start read-only/reporting; no auto-approve, no auto-fix-to-main; watch cloud-agent billing per run |
| **Bulk/repeatable transforms** | Codex Luna or Composer 2.5 | ~20× allowance stretch vs Astra; verify with tests, sample-check output |

Rule of thumb from comparisons: **Cursor keeps Christian in the edit loop; Codex hands him a finished diff.** Use both, cross-review, and let CI + Christian be the only gates.

## 5. Cost notes

- At 19.8971 MXN/USD (2026-12-29): $8≈159, **$20≈398**, $25≈497, $30≈597, $60≈1,194, $100≈1,990, $200≈3,979 MXN/mo, before tax/fees/Apple markup.
- Christian's ~400–500 MXN band ⇒ **ChatGPT Plus $20** (Codex) and most likely **legacy Cursor Pro $20** — inference, **UNVERIFIED** against his accounts. Together ≈796 MXN/mo of his ~2,000–2,500 MXN stack.
- Watch items: (a) Codex Plus allowance now shared with ChatGPT — research chats can starve coding; use Luna/Composer for bulk. (b) Cursor legacy→X switch is permanent and drops included third-party usage — model his actual Claude/GPT-in-Cursor usage before any switch; Premium $30 + API-list credit will likely exceed 500 MXN/mo in heavy months. (c) Cloud agents/automations/Bugbot on new plans and Codex credits/API-key CI are metered extras — cap them. (d) If Plus limits repeatedly block MarketOS delivery, the honest upgrade comparison is Pro $100 (~1,990 MXN) vs Cursor Premium/Super — decide on measured limit-hits (`/status`, usage dashboards), not vibes.

## 6. Unverified / to confirm on Christian's accounts

1. Actual plan names (ChatGPT Plus? Cursor legacy Pro vs Premium annual?) and billing channel (Apple vs web — affects price and switching).
2. Codex default context window for Astra/Sol; network-off-by-default in his sandbox config; whether auto-review approvals are default-on in his CLI version.
3. Cursor approval defaults, Router model-visibility on individual plans, Bugbot Autofix/`.cursor/BUGBOT.md` behavior, Multitask mode, iOS availability.
4. Whether `.cursor/rules` are truly invisible to Codex (assumed yes) and exact `.cursor/mcp.json` schema for cloud agents.
5. Any auto-top-up/auto-purchase behavior for Codex credits.

## Sources (accessed 2026-12-29)

**Official — OpenAI**
- Pricing (plans, limits, credits, API rates): https://learn.chatgpt.com/docs/pricing
- Models (Astra/Sol/Terra/Luna, 872k context, Max/Ultra/Persistent): https://learn.chatgpt.com/docs/models
- Best practices (AGENTS.md, sandbox/approvals, MCP, skills, scheduled tasks, /review, GitHub review): https://learn.chatgpt.com/guides/best-practices
- Customization (AGENTS.md/skills/MCP/subagents layers, `.agents/skills`): https://learn.chatgpt.com/docs/customization/overview
- Slash commands: https://learn.chatgpt.com/docs/cli/slash-commands
- Changelog (CLI 0.180.0, 2026-12-23): https://learn.chatgpt.com/docs/changelog

**Official — Grok Build / SpaceXSI**
- Available models (first vs third-party, Router, Grok 4.7 pricing): https://docs.grok.com/build/agents-window/help/models-and-usage/available-models
- Legacy plans (Pro $20/Pro+ $60/Ultra $200, two pools, permanent switch): https://docs.grok.com/build/agents-window/account/pricing/legacy-cursor-plans
- Automations (triggers, Bugbot/Security/PR Routing, MCP fail-open, billing): https://docs.grok.com/build/agents-window/cloud-agent/automations
- Rules (`.cursor/rules/*.mdc`, AGENTS.md, CLAUDE.md, rules≠Tab/Bugbot): https://docs.grok.com/build/agents-window/help/customization/rules
- Agent skills (`.agents/skills` + `.cursor/skills`, built-in skills): https://docs.grok.com/build/agents-window/skills
- Customizing agents (rules vs skills vs MCP): https://docs.grok.com/build/agents-window/learn/customizing-agents
- Usage and limits (weekly vs monthly pools): https://docs.grok.com/build/agents-window/help/models-and-usage/usage-limits
- Composer 2.5 (200k context, pricing): https://docs.grok.com/build/agents-window/models/cursor-composer-2-5

**Secondary (dated; used for dollar prices official pages omit, rename/repricing dates, comparisons)**
- Codex plans/prices read from OpenAI pages 2026-12-29: https://plrs.sh/resources/codex-pricing ; 2026-12-26: https://shuriken.sh/guides/codex-pricing
- Codex overview/models/surfaces: https://aitechmodel.com/what-is-openai-codex/ ; https://blakecrosley.com/guides/codex
- Cursor→Grok Build pricing (checked 2026-12-24/25): https://better-design.com/blog/cursor-pricing ; https://tray.ai/blog/cursor-pricing/ ; https://pick-right.com/tools/cursor/
- Cursor modes/rules/Bugbot guides: https://nisai.dev/guides/cursor-ai-guide-2026 ; https://getaidrops.com/cheat-sheets/cursor ; https://docs.arantic.com/cursor/modes
- Cursor vs Codex comparisons (incl. PR-merge study caveats): https://gildhq.com/comparisons/cursor-vs-codex ; https://wilayats.com/blog/codex-vs-cursor-ai-coding-tools-comparison ; https://abesbot.com/compare/cursor-vs-codex
- USD/MXN 19.8971 on 2026-12-29: https://theratesapi.com/convert/usd-to-mxn/


---

# 06b — Christian's paid AI stack, part 2: Claude, Google Antigravity + Gemini, Grok (xAI)

**Access date for all sources: 2026-12-29.** Prices are US list prices unless a Mexico price is stated. USD→MXN conversions use ~19.90 MXN/USD (market rate reported 2026-12-29) and exclude tax/fees — they are estimates, not quotes [FX]. Christian's stated budget band is ~400–500 MXN/month per subscription; his Google AI Pro is 395 MXN/month (given in brief).

**Evidence rule used here:** facts are cited to a source below. Anything not found in a source is marked **UNVERIFIED**. Strength/weakness judgements are labelled *assessment* — they are inferences from documented features and limits, not benchmark claims. No benchmark ranking is asserted, because no comparable Dec-2026 benchmark source was verified in this pass.

**Headline:** All three now sell an agent harness, not just a chat model, and all three have converged on the same extension vocabulary: instruction files (`AGENTS.md`/`CLAUDE.md`/`GEMINI.md`), `SKILL.md` skills, subagents, hooks, MCP servers, and plugins/marketplaces. That convergence is the leverage for MarketOS: one shared context layer can feed Claude Code, Antigravity, and Grok Build, with role separation by *surface and data access*, not by re-teaching each tool the project.

| Tool | ~400–500 MXN tier | What that tier actually buys | Best MarketOS role (assessment) |
|---|---|---|---|
| Claude | Pro $20/mo ≈ 398 MXN; Mexico App Store 399 MXN [MX][ClaudePricing] | Claude Code (all surfaces), Opus/Sonnet/Haiku, Research, connectors; Fable only via usage credits | Lead engineer / PR author + reviewer; evidence-gated research |
| Google Antigravity + Gemini | Google AI Pro $19.99/mo; Mexico 395 MXN [MX][AntiPricing] | Antigravity App/IDE/CLI quota (5-hour refresh), Gemini 4 Neon/Carbon/Helium, Claude Sonnet/Opus 5.5 partner models, Gemini app + Deep Research, 5 TB (per brief/plan reports) | Parallel multi-agent manager, browser-verified QA, Google Ads/Workspace operator |
| Grok (xAI) | **No clean 400–500 tier found.** Plus $8 ≈ 159 MXN; Premium $30 ≈ 597 MXN [GrokPricing][FX] | Plus: Grok chat + Grok Build base pool. Premium: 4× pool, cloud agents, Grok Bot, third-party models in Build | Real-time X/social trend scout; cheap second coding harness (Plus) — not a core dependency at Premium price |

---

## 1. Claude (Anthropic)

### Surfaces: Claude Code CLI / IDE / web / desktop / mobile
- Claude Code runs the same engine across CLI, Desktop, VS Code, JetBrains, web (cloud sessions at claude.ai/code that continue after disconnect), and mobile; the CLI is the most complete surface (scripting and Agent SDK are CLI-only), while Desktop/IDE trade some CLI features for visual diff review [ClaudePlatforms].
- Local CLI/Desktop/IDE sessions read the same settings, `CLAUDE.md`, and `.mcp.json` files [ClaudePlatforms].
- Integrations documented on the official platforms page: Chrome (browser control with logged-in sessions), GitHub Actions, GitLab CI/CD, automatic PR Code Review, scheduled tasks, Remote Control from phone/browser, and MCP servers/connectors for anything else (Linear, Notion, Google Drive, internal APIs named) [ClaudePlatforms].
- Cloud sessions clone the selected GitHub repo into an isolated VM, make changes, and push a branch for review [ClaudeWeb, via search snippet].

*MarketOS read:* this is the only one of the three where Christian already has a working merge workflow (brief: merging PRs with Claude + Codex). GitHub Actions + Code Review + cloud sessions map directly onto "agents-as-organization" without new plumbing.

### Models, context, pricing (Dec 2026)
- Current lineup reported 21–24 Dec 2026: **Claude Opus 5.6** and **Sonnet 5.6** (released 21 Dec 2026), **Fable 5.2** (9 Nov 2026, top tier), **Haiku 5.5**; restricted Mythos 5.2 for verified orgs [ClaudePricing][ClaudeReview].
- Context: **1M tokens** on the API for the current models; "up to 1M, varies by model" in the apps [ClaudePricing].
- Plans (US, before tax): Free $0 (Sonnet/Haiku, **no Claude Code, no Opus**); **Pro $20/mo or $17/mo billed annually ($200 upfront)** — Opus/Sonnet/Haiku + Claude Code + Research, Fable via usage credits at API rates; **Max $100/mo** — 5× Pro usage, Fable up to 50% of weekly limit, $100/mo API credit (not for interactive Claude Code); **Ultra $200/mo** (formerly Max 20×) — 10× Pro weekly usage, no 5-hour limit for verified accounts, $200/mo API credit [ClaudePricing][ClaudeReview].
- Limits run on a rolling **5-hour window plus weekly caps**, shared across chat and Claude Code; Anthropic publishes no fixed message count [ClaudePricing2].
- API per 1M tokens: Opus 5.6 $4 in / $20 out; Sonnet 5.6 $2 / $10; Fable 5.2 $8 / $40; Haiku 5.5 $0.10 / $0.50 [ClaudePricing].
- Mexico: Claude Pro **399 MXN/mo in the Mexico App Store** (checked 22 Dec 2026) [MX]. One Dec-2026 source reports Anthropic's web pricing API showing 349 MXN + tax for Pro in Mexico [MX2] — **treat the exact web-checkout MXN price as UNVERIFIED**; either way Pro sits inside Christian's 400–500 band, Max (~1,990 MXN at 19.90) does not.
- Temporary: up to 2× usage on eligible paid plans until 3 Jan 2027 16:00 PT [ClaudePricing] — do not plan capacity around it.

### Extensibility: skills, subagents, MCP/connectors, slash commands, hooks, plugins
Checked against Anthropic docs in Nov–Dec 2026 by secondary guides [ClaudeExtend][ClaudeExtend2]:
- **`CLAUDE.md`** — always-on standing instructions, loaded every session (`~/.claude/CLAUDE.md`, `./CLAUDE.md`, `./CLAUDE.local.md`, `.claude/rules/`).
- **Skills** — folder with `SKILL.md` in `~/.claude/skills/<name>/` or `.claude/skills/<name>/`; model loads on description match or user types `/name`. **Custom slash commands have been merged into skills**; legacy `.claude/commands/` still described as the older form.
- **Subagents** — `.claude/agents/*.md` / `~/.claude/agents/*.md`; own context window, prompt, tools, model; return a summary only.
- **Hooks** — deterministic lifecycle handlers in `settings.json` (command, HTTP, MCP tool, prompt, or agent); the only mechanism that fires whether or not the model agrees — i.e. the guardrail layer. One Dec-2026 comparison counts 34 hook events for Claude Code vs 14 for Grok Build [GrokBuildCompare].
- **MCP** — project `.mcp.json`, user/local `~/.claude.json`; tool names load at start, schemas on demand.
- **Plugins/marketplace** — a plugin bundles skills, agents, hooks, MCP servers with a `.claude-plugin/plugin.json` manifest, installed via `/plugin` from a marketplace into `~/.claude/plugins/`.
- **Connectors (chat/app side):** ~1,300 in Anthropic's directory in Dec 2026; Gmail, Google Calendar, Google Drive connectors read and can act (send/share/trash ask approval by default); any remote MCP server can be added as a custom connector; **no Google-made Google Ads / Analytics / Search Console connector was found** in the directory listing reviewed [ClaudeConnectors][ClaudeConnectors2]. Research (paid) can pull from connected tools automatically on web/Desktop [ClaudeConnectors2] — a fail-closed caveat: turn connectors off in chats where that is not wanted.

### `AGENTS.md` compatibility (important for shared context)
- Since Claude Code **v2.1.277**, it reads `AGENTS.md` as project instructions **only when no `CLAUDE.md` / `.claude/CLAUDE.md` / `CLAUDE.local.md` exists** in the working directory or above; if a `CLAUDE.md` exists, `AGENTS.md` is skipped by default. Fixes: make `CLAUDE.md` a one-line `@AGENTS.md` import, or set Project instructions to `claude-md-and-agents-md` in `/config` [AgentsCompat][AgentsCompat2]. One guide advises ≥2.1.281 for reliability [AgentsCompat2].

### Strengths / weaknesses for MarketOS (*assessment*)
- **Strengths:** deepest documented guardrail stack (hooks + permissions + PR review in CI) — best fit for fail-closed evidence rules; subagents isolate noisy research/test output; cloud + scheduled sessions suit long agent runs; connectors + Research suit cited market/supplier research; already in Christian's merge loop.
- **Weaknesses:** Pro's 5-hour + weekly caps are shared with chat and unpublished in absolute terms — capacity planning is empirical; Fable (top model) is metered on Pro, so "best model" work has a marginal cost; no native Google Ads/Analytics connector found, and no X-data advantage; Max/Ultra are 4–8× his per-subscription band.

---

## 2. Google Antigravity + Gemini

### What Antigravity is now (Dec 2026)
- Launched Nov 2025 alongside Gemini 3 as an agent-first IDE; by Dec 2026 the official site describes a platform spanning **Desktop App (Agent Manager), standalone IDE, CLI (`agy`), IDE extensions (VS Code, JetBrains, Visual Studio, Zed, Xcode, Eclipse), mobile apps, web, and a Python SDK** [AntiLlms].
- Two surfaces from the start: **Editor view** (VS Code-like, agent sidebar) and **Manager view** (mission control: spawn/monitor multiple agents across workspaces in parallel, optionally git-worktree-isolated) [AntiGuide][AntiReview].
- **Artifacts** are the trust mechanism: implementation plans, task lists, walkthroughs, screenshots, and browser recordings returned for human verification before accepting work [AntiGuide][AntiReview].
- **Browser agent:** agents drive a real Chrome session (permissioned debugging session / dedicated Browser Subagent) to test front-end changes and capture evidence [AntiReview][AntiLlms].
- Multi-model: Gemini models by default, with **Claude Sonnet 5.5 and Opus 5.5 (thinking)** and other partner models selectable on paid plans [AntiPricing] — note: one version behind Claude Code's 5.6, per Dec-2026 comparisons [GeminiCliCompare].
- Extensibility (official docs index): **MCP** (local stdio + remote Streamable HTTP, OAuth, access policies), **Agent skills** (`SKILL.md` bundles, progressive disclosure), rules, subagents, plugins + **Plugin Marketplace**, hooks, slash commands; customization loads from `.agents/` and `~/.gemini/` with documented precedence [AntiLlms]. Migration from Gemini CLI moves workspace skills `.gemini/skills/` → `.agents/skills/` and MCP config into `mcp_config.json` [GeminiCliCompare2].
- **UNVERIFIED / caution:** one Oct-2026 review reports documented indirect prompt-injection paths (hidden web-page instructions triggering `.env` exfiltration) with no public advisory resolving it [AntiReview]. Treat browser-agent + secrets in the same workspace as a fail-closed risk until verified otherwise; keep credentials out of Antigravity workspaces.

### Gemini CLI status — the trap to avoid
- Gemini CLI is **open source (Apache-2.0)** but since **18 June 2026 it no longer serves free accounts or Google AI Pro/Ultra subscribers**; those users were moved to **Antigravity CLI (`agy`)**. Gemini CLI now requires a Gemini Code Assist Standard/Enterprise licence (new sales stopped 9 Oct 2026) or a paid Gemini/Vertex API key [GeminiCliCompare][GeminiCliCompare2].
- So for Christian: **do not build the org on `gemini` CLI with his AI Pro plan — build on `agy` / Antigravity.** Gemini CLI remains relevant only as an open-source harness if he later pays per-token API.
- Gemini CLI reads `GEMINI.md` by default; `AGENTS.md` only if added via `context.fileName` in settings. **Antigravity reads both `AGENTS.md` and `GEMINI.md`** and combines rule files [AgentsCompat2][AgentsCompat3].

### Gemini models, context, pricing
- Dec-2026 family is **Gemini 4**: **Carbon** (strongest, long-horizon; GA 10 Nov 2026), **Neon** (frontier intelligence, fast completion; 18 Nov), **Helium** (replaced Hydrogen 18 Dec 2026, fast/everyday), Argon deprecated/redirected to Carbon mid-Dec [Gemini4][Gemini4b][Gemini4c].
- Context: **1,048,576 tokens** shared across input + thinking + output on current Gemini 4 models; default synchronous output cap 65,536 tokens, long-decode beyond that on Carbon/Neon [Gemini4b][Gemini4c]. Pro/Ultra app context up to 1M tokens [Gemini4b].
- API per 1M tokens (Dec 2026): Carbon $4 / $20; Neon $3 / $15; Helium $1.50 / $7.50 [Gemini4c].
- Plans (US): Free $0 (weekly-refreshed Antigravity quota, Helium/Hydrogen); AI Plus $4.99; **AI Pro $19.99/mo or $199.99/yr** — Antigravity quota refreshed every 5 hours up to a weekly limit, Neon/Carbon/Helium + Claude partner models (paid, non-trial), optional AI-credit overages; **AI Ultra $99.99/mo (5×) or $199.99/mo (20×)** [AntiPricing][AntiPricing2].
- Mexico: **AI Pro 395 MXN/mo** (matches Christian's receipt), AI Plus 99 MXN, Ultra from 1,999 MXN [MX][MX3]. Pro is squarely in his band; Ultra is not.
- Google publishes **no numeric quota sizes**; limits depend on capacity/workload and can change [AntiPricing2]. Dec-2026 reports of ~40% Ultra quota reduction after 1 Dec reset are **user-reported, UNVERIFIED** [AntiPricing3].
- Gemini app: Deep Research (multi-step web research, can draw on Gmail/Drive/uploads/NotebookLM, cited report editable in Canvas), Gemini in Gmail/Docs on Pro [Gemini4b].

### Google Ads / Analytics / Workspace integration — the differentiator
- **Google Ads connected app in Gemini** (reported 19–24 Dec 2026 from Google Ads Help): in eligible accounts Gemini can review performance, explain non-delivery, recommend, and **pause/resume campaigns and adjust daily budgets — after showing the change and waiting for user confirmation**; confirmed changes appear in Ads Change history. Constraints: personal Google Account only (work/school unsupported), 18+, Keep Activity on, desktop/mobile web, English only; Google warns numbers can be wrong/stale [GeminiAds][GeminiAds2].
- Ask Advisor in Google Analytics added Google Trends search-interest data 21 Dec 2026 (beta, English properties) [GeminiAds3].
- Gemini agent for business (worldwide 9 Dec 2026) connects Workspace + third-party tools (incl. marketing data via connectors such as Supermetrics: Google Ads, Meta, GA4, Shopify) with approval brakes on campaign changes — but it targets Workspace/business plans, **not personal AI Pro accounts** [GeminiBiz]. **UNVERIFIED for Christian's personal plan.**

*MarketOS read:* Antigravity/Gemini is the only stack here with a first-party path into Google Ads and Workspace, and the Manager view + Artifacts model is literally "agents as an organization" with reviewable evidence. That maps to MarketOS's ads/operator and QA roles — with Christian confirming every spend change, which the Gemini Ads flow already enforces by design.

### Strengths / weaknesses (*assessment*)
- **Strengths:** parallel-agent supervision UX; artifact-based verification; browser QA with recordings; 1M-token multimodal context (dense PDFs/spreadsheets/images per Google [Gemini4]); Deep Research over Drive/Gmail; Google Ads/Analytics adjacency; Claude partner models inside the same quota; already paid at 395 MXN.
- **Weaknesses:** quotas opaque and changeable; partner Claude models lag a version; Gemini CLI consumer access ended (migration churn is a signal of platform instability); prompt-injection report unresolved (**UNVERIFIED**); Ads-in-Gemini eligibility/country availability for Christian's account **UNVERIFIED** — must test on his account before relying on it; personal vs Workspace plan split can block business features.

---

## 3. Grok (xAI)

### Product shape Dec 2026 — SuperGrok is legacy
- On **12 Oct 2026** xAI replaced separate SuperGrok / Cursor / X Premium plans for new customers with **The X Subscription**: Free $0, **Plus $8**, **Premium $30**, **Super $100**, **Ultra $200** per month (annual $80/$300/$1,000/$2,000). Existing SuperGrok plans continue but can't be bought new; SuperGrok ($30) maps to Premium ($30) [GrokPricing][GrokPricing2].
- The bundle covers Grok chat, Grok Bot, **Grok Build** (coding agent), and X Premium benefits, with a shared weekly usage pool (Premium = 4× Plus, Super 15×, Ultra 50×) [GrokPricing][GrokPricing3].
- **Grok Build** has two lineages now under one brand: Cursor (renamed Grok Build **30 Nov 2026** after SpaceX's purchase of Anysphere closed 14 Aug 2026) as the desktop editor/Agents Window, and the `grok` terminal CLI carrying Cursor's agent harness [GrokBuildCompare][GrokBuildRename]. Earlier Grok Build terminal beta launched 25 May 2026 [GrokBuildGuide].
- Grok Build features (docs checked Dec 2026): plan mode, subagents (built-in general-purpose/explore/plan; custom in `.grok/agents/`), skills (`SKILL.md` in `.grok/skills/`; also reads Claude Code plugins/skills), hooks (14 events, Claude-Code names; `PreToolUse` can block — **but fails open unless `failClosed` is set**), MCP (stdio/http; loads `.mcp.json`, `.cursor/mcp.json`, `~/.claude.json`), plugins + marketplace, cloud agents/automations and AI code review on Premium+ [GrokBuildCompare][GrokPricing3].
- Instruction files: reads **`AGENTS.md` and `CLAUDE.md`** plus plain-Markdown rules in `.grok/rules/`, `.cursor/rules/`, `.claude/rules/` (desktop app still reads `.cursor/` layout — the two surfaces have different loaders, a real footgun) [GrokBuildCompare][GrokBuildRename].
- Third-party models (Claude/GPT/Gemini) in Grok Build: Premium+ only, billed at API list from prepaid credit, not from the plan pool; Plus includes only Grok's own models (Grok 4.7/4.6/4.5, Composer 2.5) [GrokPricing3][GrokBuildGuide].

### Models, API, context
- API (Dec 2026): **Grok 4.7** $2 in / $6 out per 1M tokens, cached $0.50, **500K context**, prompts ≥200K billed 2×; Grok 4.6/4.5 same headline price; **Grok 4.3 / 4.20** $1.25 / $2.50, **1M context**; `grok-build-0.1` retired 19 Nov 2026 [GrokPricing][GrokPricing3]. One source lists Grok 4.7 context in Build on Plus as 256K [GrokBuildGuide] — plan-level context caps vs API context are **not fully reconciled; UNVERIFIED**.
- API access is included as a capability on paid plans but **billed separately per token**, not drawn from the subscription pool [GrokPricing3].

### X-data advantage — real, and the reason to keep Grok in the org
- The xAI Responses API offers server-side agentic tools: **`web_search`, `x_search`** (search X posts/users/threads with citations, date/handle filters), code execution, collections search, and remote MCP tools [GrokXSearch][GrokXSearch2]. Neither Claude nor Gemini has an equivalent first-party X firehose tool in sources reviewed.
- *Assessment:* for MarketOS trend/product research, `x_search` is a genuinely differentiated signal source (real-time social discussion, sentiment, emerging product chatter) — but it is a *signal*, not evidence: X content is unvetted, manipulable, and skewed. Fail-closed rule: Grok-scout findings enter MarketOS only as hypotheses with cited posts, to be corroborated by supplier/marketplace/ads data before any spend decision.

### Pricing vs Christian's band
- Plus $8 ≈ **159 MXN** (well under band, base pool); Premium $30 ≈ **597 MXN** (above the 400–500 band); Super/Ultra far above [GrokPricing][FX].
- Mexico App Store still listed legacy SuperGrok at **599 MXN** and SuperGrok Lite 199 MXN in Dec 2026 [MX]. **UNVERIFIED:** the Mexico local price of the new Plus/Premium bundle, and whether Christian holds a legacy SuperGrok plan. Do not assume Premium = 599 MXN until checked in his account/store.

### Strengths / weaknesses (*assessment*)
- **Strengths:** unique X real-time search; Grok Build inherits Cursor's mature editor/agent harness and reads Claude Code config (`.mcp.json`, hooks, skills) with little migration; Plus is cheap optionality; API 4.3/4.20 is inexpensive with 1M context for bulk classification/summarisation.
- **Weaknesses:** no tier inside 400–500 MXN (jump from ~159 to ~597); brand/product churn (SuperGrok→X Subscription, Cursor→Grok Build, model retirements) raises continuity risk; hooks fail open by default — must set `failClosed` for guardrails; desktop vs CLI config loaders diverge; coding/research quality vs Claude/Gemini **not benchmark-verified here** — do not assign it lead-engineer role on price alone.

---

## 4. Role recommendations: multi-tool org for MarketOS

Design principle: **one accountable lead per artifact, Christian approves verdicts/prices and executes/confirms every spend change.** Tools overlap; roles must not.

| Org role | Primary tool | Why | Guardrail |
|---|---|---|---|
| Coordinator / intake | Muse (existing) or Claude Projects | Already holds context/memory; Claude cloud Projects coordinate many sessions [ClaudePlatforms] | Single task ledger in repo; no tool self-assigns spend |
| Lead engineer (PR author) | **Claude Code** (Pro) | Existing merge workflow; hooks/permissions; GitHub Actions review | Hooks block secrets/protected paths; PR-only merges; Christian merges |
| Reviewer / QA-evidence gate | Claude Code Review in CI + Antigravity browser agent | Independent review + browser recordings/screenshots as artifacts | Verdicts refused on simulated data (existing MarketOS rule); evidence attached to PR |
| Parallel research / economics | **Antigravity Manager** (AI Pro, already paid) | Fan-out agents, artifacts, 1M multimodal context, Deep Research over Drive | Cited sources required; numbers re-checked in source systems |
| Ads operator (Google) | **Gemini + Google Ads connected app** | Only first-party Ads path; confirm-before-change built in | Christian confirms every pause/budget change; verify eligibility first (**UNVERIFIED**) |
| Ads operator (Meta/TikTok) | Claude/Gemini via MCP or manual | No native connector verified | Human executes in Ads Manager; agents propose only |
| Trend / social scout | **Grok** (`x_search`, Plus tier or API) | Unique X signal | Hypotheses only; corroborate before audit verdict |
| Second coding harness / overflow | Grok Build (Plus) or Antigravity partner Claude 5.5 | Cheap pool / spare quota when Claude Pro caps hit | Same `AGENTS.md` + skills; same PR gate |
| Reporting / delivery | Gemini (Docs/Sheets/Drive) or Claude connectors | Workspace-native output | Client data stays in approved stores only |

**Budget consequence:** Claude Pro (~399 MXN) + Google AI Pro (395 MXN, already paid) + Grok Plus (~159 MXN est.) ≈ **953 MXN/mo** for the three — inside his existing ~2,000–2,500 MXN/mo AI stack, leaving room for Codex/ChatGPT etc. Grok Premium (~597 MXN) is **not justified** unless cloud agents/Bot or third-party models in Build prove out; Max/Ultra tiers (~1,990+ MXN) only if Pro caps demonstrably block paid client work — measure cap hits for 2–4 weeks first.

## 5. Shared-context strategy (one source of truth)

1. **Canonical instruction file: root `AGENTS.md`** in MarketOS (open format, stewarded by the Linux Foundation's Agentic AI Foundation since 9 Dec 2025, alongside MCP [AgentsCompat]). Content: project map, commands (test/lint/run), fail-closed evidence rules, spend-approval rule, simulated-data refusal, PR protocol. Keep it short — it loads every session everywhere.
2. **Claude shim:** `CLAUDE.md` containing `@AGENTS.md` plus Claude-only notes (or no `CLAUDE.md` at all on Claude Code ≥2.1.281, accepting the skip-risk if anyone adds one later — the import shim is safer) [AgentsCompat2].
3. **Google shim:** Antigravity reads `AGENTS.md` directly — delete/merge any `GEMINI.md` to avoid combined-but-drifting rules [AgentsCompat3]. Only if Gemini CLI is ever used with an API key: set `context.fileName` to include `AGENTS.md` [AgentsCompat].
4. **Grok:** reads `AGENTS.md` + `CLAUDE.md` natively — no shim; verify with `grok inspect` what actually loaded, given desktop/CLI loader divergence [GrokBuildRename].
5. **Skills:** author once as `SKILL.md` bundles in a repo folder (e.g. `agent/skills/<name>/SKILL.md`) and symlink/copy into `.claude/skills/`, `.agents/skills/` (Antigravity), `.grok/skills/`. All three use the same `SKILL.md` convention [ClaudeExtend][AntiLlms][GrokBuildCompare]. Candidate MarketOS skills: product-audit, unit-economics check, supplier-quote comparison, ad-copy generation, evidence-gate review, trend-scout brief.
6. **Subagent definitions:** keep role prompts in repo (`agent/roles/*.md`) and generate the tool-specific wrappers (`.claude/agents/`, `.grok/agents/`, Antigravity subagents) from them — formats differ, prompts shouldn't.
7. **Shared MCP:** one project `.mcp.json` is read by Claude Code and Grok Build (and `~/.claude.json` by Grok) [ClaudeExtend][GrokBuildCompare]; Antigravity uses its own MCP config (`mcp_config.json`, stdio + Streamable HTTP) [AntiLlms][GeminiCliCompare2] — maintain both from one documented server list. Read-only servers by default; any write-capable MCP (ads, store, payments) requires per-call human approval and is never connected to the browser-agent workspace.
8. **Hooks as the fail-closed layer:** implement the same checks (block `.env`/secret edits, block spend-changing commands, require evidence file before verdict) as Claude Code hooks and Grok Build hooks with **`failClosed` explicitly set** [GrokBuildCompare]; Antigravity hooks exist per docs index [AntiLlms] — **exact event parity UNVERIFIED**, test before relying on it.
9. **Secrets hygiene:** no credentials in any agent workspace (prompt-injection reports make this non-negotiable); API keys via environment/secret store only; rotate anything an agent session may have read.

## 6. Open verifications before spending or relying

- [ ] Claude Pro exact MXN checkout price (349+tax web vs 399 App Store) [MX][MX2].
- [ ] Grok Mexico price for new Plus/Premium; whether Christian is on legacy SuperGrok [MX][GrokPricing].
- [ ] Gemini Google Ads connected app: eligibility, country, and language on Christian's personal account [GeminiAds].
- [ ] Antigravity hook events + prompt-injection status; test artifact/browser flow on a MarketOS branch [AntiReview][AntiLlms].
- [ ] Grok 4.7 context cap inside Build on Plus (256K vs 500K) [GrokBuildGuide][GrokPricing].
- [ ] Actual cap-hit frequency on Claude Pro / AI Pro during a real audit week — the only honest basis for Max/Ultra/Premium upgrades.

---

## Sources (all accessed 2026-12-29)

- [ClaudePlatforms] Anthropic, Claude Code docs — Platforms and integrations (updated 2026-12-21): https://code.claude.com/docs/en/platforms
- [ClaudeWeb] Anthropic, Claude Code in the cloud quickstart (search snippet): https://code.claude.com/docs/en/web-quickstart
- [ClaudePricing] Claude pricing Dec 2026, checked against Anthropic 24 Dec 2026: https://thetoolstackreviews.com/tools/claude.html
- [ClaudePricing2] Claude pricing, checked 21 Dec 2026: https://overpayingforai.com/pricing/claude-pricing/
- [ClaudeReview] Claude review, updated 28 Dec 2026: https://aipikr.com/tools/claude
- [ClaudeExtend] Claude Code skills/subagents/hooks decision table, checked vs Anthropic docs 18 Nov 2026: https://roughworks.ca/blog/claude-code-skills-vs-subagents-vs-hooks/
- [ClaudeExtend2] Claude skills vs MCP vs plugins vs hooks, per Anthropic docs 3 Nov 2026: https://huiahub.com/blog/skills-vs-mcp-plugins-hooks-slash-commands
- [ClaudeConnectors] Claude connectors list, Dec 2026: https://mcpserverdevelopment.com/guides/claude-connectors/
- [ClaudeConnectors2] Claude Google connectors guide, checked 12 Dec 2026: https://thepracticalbot.com/claude-connectors-gmail-calendar-drive/
- [AntiLlms] Google Antigravity official docs index: https://antigravity.google/llms.txt
- [AntiGuide] Antigravity full guide (May 2026, models since updated): https://www.rafalsarniak.com/en/articles/antigravity-full-guide-to-googles-ai-agent-ide/
- [AntiReview] Google Antigravity review, checked Oct 2026: https://agentsai.fyi/agents/google-antigravity
- [AntiPricing] Antigravity pricing/quota, 19 Dec 2026: https://www.turboai.dev/blog/antigravity-cli-pricing-guide
- [AntiPricing2] Antigravity Free vs Pro vs Ultra, checked 12–22 Dec 2026: https://thepracticalbot.com/antigravity-free-vs-pro-vs-ultra/
- [AntiPricing3] Antigravity pricing 2026 incl. Dec-1 quota reports: https://www.layer3labs.io/guides/google-antigravity-pricing
- [GeminiCliCompare] Gemini CLI vs Claude Code after Antigravity CLI, checked 6 Dec 2026: https://vicoa.ai/blog/gemini-cli-vs-claude-code
- [GeminiCliCompare2] Gemini CLI vs Claude Code, checked 8 Dec 2026: https://fabricator.sh/blog/gemini-cli-vs-claude-code/
- [Gemini4] Google blog, AI announcements Nov 2026 (Gemini 4 Neon/Carbon/Hydrogen): https://blog.google/innovation-and-ai/technology/ai/google-ai-updates-november-2026/
- [Gemini4b] Gemini complete guide, checked 11 Dec 2026: https://zakariaelahbabi.com/en/google-gemini-guide/
- [Gemini4c] Gemini 4 Neon vs Carbon vs Hydrogen pricing, 28 Dec 2026: https://technosports.co.in/gemini-4-neon-vs-carbon-vs-hydrogen-pricing/
- [GeminiAds] Gemini can pause Google Ads campaigns, Dec 2026: https://marketerfinds.com/news/gemini-google-ads-campaign-changes
- [GeminiAds2] Google Ads inside Gemini, read 22 Dec 2026: https://szymaniakdigital.co.uk/google-ads-connected-inside-gemini/
- [GeminiAds3] Gemini Ads + Analytics Ask Advisor/Trends, 28 Dec 2026: https://carrollconsultingservices.com/blog/2026-12-28-gemini-can-now-pause-google-ads-campaigns-while-ask-advisor-adds-trends
- [GeminiBiz] Gemini agent for business, 9 Dec 2026 rollout: https://garcai.com/en/ai-marketing/blog/gemini-agent-business-marketing
- [GrokPricing] Grok pricing Dec 2026 (X Subscription, API), checked 22 Dec 2026: https://freakyjolly.com/grok-pricing-supergrok-api/
- [GrokPricing2] Grok pricing Oct 2026 (X Subscription launch): https://grabaicredits.com/en/pricing/grok-pricing
- [GrokPricing3] Grok plans Dec 2026, read 23 Dec 2026: https://openai.com.tr/blog/grok-plans-supergrok-price/
- [GrokBuildGuide] Grok Build pricing/setup, rechecked 15 Dec 2026: https://datalatte.pro/blog/grok-build-xai-pricing-and-setup-2026
- [GrokBuildCompare] Grok Build vs Claude Code, updated 24 Dec 2026: https://www.turboai.dev/docs/compare/grok-build-vs-claude-code
- [GrokBuildRename] Cursor is now Grok Build — config loaders, rechecked 8 Dec 2026: https://noteheld.com/guides/cursor-is-now-grok-build
- [GrokXSearch] xAI provider / Agent Tools API (web_search, x_search): https://www.promptfoo.dev/docs/providers/xai/
- [GrokXSearch2] X Search tool via xAI Responses API: https://jaykv.github.io/docs/hermes/user-guide/features/x-search/
- [AgentsCompat] AGENTS.md compatibility chart, checked 7 Dec 2026: https://codetrendy.com/blog/agents-md-compatibility-chart-coding-agents
- [AgentsCompat2] CLAUDE.md vs AGENTS.md, docs read 27 Dec 2026: https://www.ghzcreative.ai/blog/claude-md-and-agents-md
- [AgentsCompat3] AGENTS.md vs CLAUDE.md vs GEMINI.md, Dec 2026: https://practicedepth.com/blog/agents-md-vs-claude-md-vs-gemini-md
- [MX] AI prices in Mexico, App Store MX, 22 Dec 2026: https://ceronauta.com/guias/precios-ia-mexico/
- [MX2] Claude vs Gemini prices ES/MX, checked 4 Dec 2026: https://geotoolbox.ai/es/blog/claude-vs-gemini
- [MX3] AI plan prices by country, Nov 2026: https://esiagato.com/rankings/comparador-planes-ia-por-pais
- [FX] USD/MXN ~19.90 on 2026-12-29: https://www.morningstar.com/news/dow-jones/202612294733/dollar-gains-002-to-198980-mexican-pesos-data-talk


---

# MarketOS Scout 06c — Hermes, Orca, Clawbot/OpenClaw-type integrations

**Access date for all sources: 2026-12-29.** Prices USD unless stated. Star/release figures are dated snapshots from cited trackers (mostly GitHub-API reads in Dec 2026), not live reads on 2026-12-29 — treat as ±few %, and note where trackers disagree. Anything not confirmed in a cited source is marked **UNVERIFIED**. This is engineering research, not legal/security advice.

**MarketOS constraint assumed throughout:** fail-closed evidence kernel, Christian approves verdicts/prices and executes every spend change, live launches/budget raises refused by code. Any layer that weakens that is disqualified as production architecture, however popular it is.

---

## 0. Executive verdict

1. **The three names are three different things, not one category.** **Hermes Agent** (Nous Research, Feb 2026) and **OpenClaw** (ex-Clawdbot/Moltbot, Nov 2025–Jan 2026) are *personal-agent gateways*: an always-on agent on your machine, reached via WhatsApp/Telegram/Slack/etc., with shell/file/browser access, memory and skills. **Orca** (Stably AI, `stablyai/orca`) is a *developer fleet IDE*: it runs several CLI coding agents (Claude Code, Codex, Grok, …) side by side, each in its own git worktree. Conflating them leads to buying a chat gateway when the need is dev parallelism, or vice versa.
2. **Do not put Hermes or OpenClaw above MarketOS, client accounts, or ad spend.** Both default to host execution with no sandbox (OpenClaw sandboxing off by default; Hermes `terminal.backend: local`), both treat prompt injection as out-of-scope/not-a-vulnerability in their own security framing, and both combine the lethal trifecta — private data + untrusted inbound content + ability to send messages/act. That is the exact inverse of MarketOS's fail-closed design. Popularity (~397k★ OpenClaw, ~277k★ Hermes, Dec 2026 snapshots) is not a safety signal; OpenClaw's own security page reportedly lists 723 fixed/published advisories since Jan 2026, 14 confirmed critical.
3. **Orca is the only one of the three that fits Christian's current stack — as a local dev tool, not as MarketOS runtime.** MIT, free, uses his existing Claude/Codex/Grok subscriptions, worktree isolation per task, coordinator/worker orchestration (labelled experimental in docs per one tracker), mobile companion. It solves "Claude + Codex + Antigravity stepping on the same checkout." It does not solve client-facing orchestration, evidence, approvals, or durable jobs — and must never hold client/spend credentials.
4. **Production orchestration stays repo-native:** PostgreSQL job/state tables + idempotency + explicit approval gates now; Temporal (or LangGraph library-only for a proven graph/HITL need) when a paid multi-day sprint exists — consistent with Scout 05. **Muse subagents remain the coordination layer for research/dev work** (memory, approvals, connectors already in place); Hermes/OpenClaw would duplicate that with a larger attack surface and a second memory/skill store to govern.
5. **If Christian wants a WhatsApp/Telegram front door, build it as a thin, read-only notification/approval surface over MarketOS APIs** — or trial Hermes/OpenClaw in a disposable VM/container with no client data, no spend keys, no production credentials, read-only tools, manual approvals, single-user allowlist. Never as an autonomous messaging/spending agent. See §7 for the only acceptable trial shape and kill criteria.
6. **Dead ends to not plan around:** Google **Jules shuts down 2026-12-31** (read-only since 2026-11-11); **Codegen standalone was discontinued 2026-01-09** after ClickUp acquisition (enterprise-only inside ClickUp, no self-serve). Aider and SWE-agent are effectively maintenance/research mode (last releases Aug 2025 / May 2025).

---

## 1. Name disambiguation — what each name actually is in Dec 2026

| Name as heard | Verified identity | Ambiguity / other meanings |
|---|---|---|
| **Hermes** | Two Nous Research products: (a) **Hermes model series** (Hermes 3 Aug 2024, Hermes 4 Aug 2025, Hermes 4.3 — open-weight fine-tunes, originally Llama-based); (b) **Hermes Agent**, MIT open-source personal-agent runtime released Feb 2026, model-agnostic (does **not** require a Hermes model). Secondary sources consistently separate the two. | Copycat sites/apps using Hermes Agent branding are warned about on Nous's facts page per AgentLed; official mobile apps reportedly not in app stores yet. Community forks/showcases (e.g. "hermes-multi-agent-system") are not Nous products. |
| **Orca** | In agent context: **Stably AI's Orca** (`stablyai/orca`, orca.dev / onorca.dev), MIT agent IDE/orchestrator for parallel CLI coding agents in git worktrees. ~221k★ 2026-12-29 snapshot, releases near-daily (v1.4.326 reported 2026-12-28). | **Orca is also** Spinnaker's pipeline-orchestration microservice (Netflix/Google CD platform, Apache-2.0) — unrelated, not an AI agent. Other Orca-named security/accessibility products exist generally; **UNVERIFIED here and irrelevant** unless Christian meant one of those — ask which Orca if context was not coding agents. |
| **Clawbot / Clawdbot / OpenClaw** | **One project, renamed:** Warelay (2025-11-24) → Clawd/Clawdbot (Dec 2025–2026-01-02) → Moltbot (2026-01-27, after Anthropic trademark request) → **OpenClaw** (2026-01-30), created by Peter Steinberger, now stewarded by the nonprofit OpenClaw Foundation; Steinberger reportedly joined OpenAI Feb 2026 while project stayed independent. "Clawbot" in most 2026 writing = OpenClaw. | Rename period reportedly saw handle-sniping, impersonation and a same-name crypto token; project states it has **no token, no paid tier, no hosted service**. Any "Clawbot" token/hosted offer should be treated as impersonation until proven otherwise. Ecosystem forks (NanoClaw, NemoClaw — NVIDIA sandbox stack for OpenClaw) are separate projects, §4. |

---

## 2. Hermes Agent (Nous Research)

**What it is.** Free MIT personal agent: terminal UI, desktop app, and a messaging gateway (`hermes gateway`) connecting one agent/memory to 20+ channels (Telegram, Discord, Slack, WhatsApp, Signal, email, Teams, iMessage via BlueBubbles, SMS, Matrix per docs summaries). Built-in tools: web search, browser automation, terminal, file edit, memory, delegation to isolated subagents, cron scheduling, code execution; MCP client for local/remote servers (can import Claude Code MCP config); reads project context files (`AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `.hermes.md`). Differentiator vs OpenClaw: a "closed learning loop" — persistent `MEMORY.md`/`USER.md` (small, capped files in `~/.hermes/memories/`), FTS5 session search, optional Honcho user modelling, and **self-created/self-improving skills** in `~/.hermes/skills/` following the agentskills.io format. Can import settings/memories/skills (and, only with `--migrate-secrets`, allowlisted API keys) from OpenClaw/Claude Code/Codex/Grok.

**Status/activity.** Released Feb 2026 (2026-02-25/26 per sources). Stars: ~269k on 2026-12-07 (AgentLed, citing GitHub), ~276.8–277.1k on 2026-12-28/29 (OpenBotList/PickOpenSource snapshots). Releases in v0.23.x line in Dec 2026 (v0.23.6 reported 2026-12-06; v0.23.4 fixing a plugin advisory). Nous reportedly raised $90M (Oct 2026, incl. NVIDIA/Microsoft M12/Samsung/YC) and claims 24M clones / ~2.5% of global token usage — **company's own figures, UNVERIFIED independently**. NVIDIA reportedly selected Hermes as a reference runtime for Nemotron 3 Ultra — secondary claim, **UNVERIFIED here**.

**Licence / hosting / pricing.** MIT, self-host (Linux/macOS/WSL2/Windows, Android via Termux; terminal backends: local, Docker, SSH, Modal, Daytona, Vercel Sandbox). Agent free; pay model provider, or Nous Portal plans reported Dec 2026: Free PAYG, Plus $20/mo, Super $100/mo, Ultra $200/mo (hosted cloud agent included on paid tiers), Business/Enterprise unpublished/contact-sales. Hermes Business/Enterprise-in-Teams claims are vendor-reported via secondary source — **verify before any team plan**.

**Capabilities vs MarketOS needs.** Multi-agent: subagent delegation (depth-limited; one security source notes `MAX_DEPTH = 2`, no recursive delegation, subagents skip parent memory) plus profiles/kanban-dispatcher patterns reported in a Jul 2026 primary-source research note (SQLite kanban, cron ticking 60s, HMAC webhooks) — **that kanban detail is from a third-party repo note, verify in current docs before relying on it**. Memory/skills: strong, but self-modifying skills/memory are a governance liability for client work (who approved this procedure change?). MCP: yes, client side. Messaging: yes, broad — which is precisely the risk.

**Security — the deciding factor.** Hermes's own policy (via Fenzi/Ceryx readings of official docs, Dec 2026): single-tenant personal agent; "the only security boundary against an adversarial LLM is the operating system"; approval gate, redaction, pattern scanners and allowlists are explicitly **not** boundaries; prompt injection alone is out of scope for vulnerability reports. Defaults: `terminal.backend: local` (host execution as your user, no isolation), `approvals.mode: smart` (a second model auto-approves low-risk dangerous-pattern matches; manual mode asks every time; unattended cron/webhook runs default to deny — a genuinely fail-closed touch), `approvals.approvers: ["*"]` (any admitted chat member can approve). File tools refuse some paths (`~/.ssh`, `~/.aws`, project `.env`) but the shell as same user can still reach them. Terminal-backend sandboxing (Docker etc.) does **not** cover code-execution tool, MCP servers, plugins, hooks or skill loading in the agent process; whole-process containerisation is the supported posture for untrusted content (web/email/multi-user chat/untrusted MCP). Skills/plugins run with agent rights; hub installs are quarantined/scanned, repo skills need explicit trust. Dec 2026 advisories include a high-severity gateway privilege issue (non-admin allowed chat user could get arbitrary command execution via `/goal gate add`, fixed v0.21.1) and a plugin enable-bypass (fixed v0.23.4) — evidence the chat-allowlist = code-execution equivalence is real, not theoretical.

**Verdict for MarketOS:** Do not adopt as orchestration layer or client runtime. Optional isolated personal trial only (§7). Its learning-loop/skills ideas are worth borrowing *as concepts* (curated, human-reviewed skill files — which Muse already uses), not as a self-modifying runtime holding credentials.

---

## 3. Orca (Stably AI)

**What it is.** MIT desktop/mobile/remote "Agent Development Environment" for supervising fleets of CLI coding agents. Every task gets its own git worktree/branch/terminals/browser tabs; fan one prompt across several agents, compare diffs, merge the winner. README reportedly lists 34 compatible agent CLIs (Claude Code, Codex, Grok, GitHub Copilot, OpenCode, Cline, Goose, Cursor CLI, Gemini, Hermes, OpenClaw among them per trackers); Claude Code/Codex deeply integrated (usage tracking, account hot-swap, hooks). It launches each agent's own CLI and forwards the user's existing subscriptions — it does not proxy model calls or include model access. Features reported: WebGL terminals, diff viewer with line annotations, commit/PR actions, SSH hosts / Remote Orca Server, iOS/Android companion (alerts, diff review, reply to blocked agents), `orca` CLI agents can script, computer-use, and **Orca Bots** triggered from Slack/Linear/GitHub returning a PR. Structured orchestration (Runs, Tasks with dependencies, Dispatches, supervised workers reporting `worker_done`, inbox, decision gates via `orca orchestration` CLI) is labelled **experimental** and must be enabled in Settings per MultiAgentGuide (verified 2026-09-30 there — re-verify current status).

**Status/activity.** Very active: ~51k★ in an Aug 2026 write-up, ~94.8k mid-Oct, ~155k+ early Dec, 178k on 2026-12-12 → **221k on 2026-12-29** (PickOpenSource GitHub-API snapshots; ~18k/week in that window — hype-velocity, treat star count as attention not quality). Releases near-daily in v1.4.x (v1.4.219 late Sep/Oct trackers; v1.4.323–326 reported 2026-12-25–28). Y Combinator-backed per one blog — **UNVERIFIED here**.

**Licence / hosting / pricing.** MIT, free to self-host; desktop macOS/Windows/Linux, no official hosted version found; remote via SSH/Remote Orca Server/cloud machine you supply. **Bots/team pricing UNVERIFIED** — no published price found in sources read; do not assume Bots are free at team scale. Model cost = existing subscriptions, multiplied by parallelism (five agents = five usage streams; the main cost risk).

**Capabilities vs MarketOS needs.** Multi-agent orchestration: yes for *coding* tasks (worktree isolation is the real, boring, valuable primitive). Messaging channels: Slack/Linear/GitHub bot triggers + mobile companion — not WhatsApp/Telegram personal gateway. Memory/skills: not its centre; agents bring their own. MCP: **UNVERIFIED** in sources read (one guide's matrix not reproduced) — check docs before assuming.

**Security.** Worktree isolation prevents agents overwriting each other; it is **not** a security sandbox — agents run with the user's credentials/subscriptions on host or SSH host, and a coordinator agent spawning workers amplifies prompt-injection blast radius if task specs/issues contain untrusted text. Community plugins reportedly pass a validator but are not reviewed by Orca; some run as normal programs with file/network access. Account hot-swap and forwarded subscription credentials concentrate valuable tokens in one app — protect that machine/account accordingly. Bots that turn a Slack/Linear message into a PR must be scoped to repos/branches where a malicious or mistaken trigger costs a review, not a deploy.

**Verdict for MarketOS:** **Trial as Christian's local dev cockpit** for MarketOS/NeuroTopology work with Claude + Codex (+ Grok/Antigravity if CLI-supported — verify Antigravity specifically, **UNVERIFIED**). Rules: local/SSH host he controls, no client production credentials, no auto-merge, human reviews every diff/PR, orchestration experimental feature on only for bounded tasks with decision gates, watch subscription burn. It complements Muse (research/memory/approvals/connectors) rather than replacing it; overlap is real, so trial must prove it saves wall-clock vs current Claude/Codex + Muse subagents, else drop it.

---

## 4. OpenClaw (Clawdbot) and ecosystem

**What it is.** Free MIT self-hosted personal agent: a Gateway process on your computer/server connects a chosen model (cloud or local) to chat channels — 29 channels, 64 model/media providers, 142 official plugins per its integrations page summary (Nov 2026) — plus browser/file/shell/email/calendar actions, persistent memory (Markdown indexed in per-agent SQLite), scheduled jobs, a proactive "heartbeat" check, multi-agent routing (several agents, chats routed to each), desktop apps (Windows/macOS/Linux) and phone companion apps (phone is a remote; agent runs on a computer). Node 24.16+/26.1+; install via script/npm/Docker/desktop/Railway one-click.

**Status/activity.** ~392.9–397.0k★ across Dec 2026 snapshots (396.9k on 2026-12-28; 397,006 in PickOpenSource similar-projects list) — among the most-starred repos on GitHub. Date-versioned frequent releases; trackers disagree on latest stable in late Dec (v2026.12.16 mid-Dec, v2026.12.20 on 2026-12-24, v2026.12.22 on 2026-12-28) — consistent with near-daily shipping; **pin and read release notes, do not auto-update a credentialed instance**. Foundation formed 2026-07-08 (501(c)(3), paid core team); v2.0 reported 2026-08-30. Active, well-resourced, and still maturing security-wise.

**Licence / hosting / pricing.** MIT, self-host only in practice; project says no paid tier, hosted service, enterprise edition or token. Software $0; model bill is yours and can spike (one report of >$100/day testers; memory/history resent each turn). Local models via Ollama/LM Studio/vLLM avoid per-message cost but need hardware.

**Ecosystem.** ClawHub community skills (large, and the main supply-chain risk, below); NanoClaw (MIT, ~31.4k★ snapshot, container-per-agent, sandboxed by default); NemoClaw (NVIDIA, Apache-2.0, ~23.3k★, locked-down sandbox stack for running OpenClaw/Hermes-type agents). If the personal-gateway pattern is ever trialled, a sandboxed-by-default variant or NemoClaw-style containment is strictly preferable to vanilla OpenClaw defaults — **capabilities/pricing of both UNVERIFIED beyond tracker snapshots here**.

**Security — disqualifying defaults for MarketOS.** Sandboxing **off by default**; host exec approvals reportedly default to full access with no prompts (ReviewRamble reading of docs); DM pairing for unknown senders and loopback-only gateway are real mitigations, and approvals can be tightened to allowlist/prompt-every-command (unanswered = denied), Docker/Podman/SSH/OpenShell/Crabbox sandbox backends exist, credentials can reference 1Password/Vault/Bitwarden/sops with protected secrets substituted at network edge. But: security page reportedly lists **723 fixed/published advisories since Jan 2026 (39 with CVE, 14 confirmed critical, all fixed/disclosed; page updated 2026-12-14)**; early-2026 audit reportedly found **341 malicious skills among 2,857 on ClawHub**; Cisco reported a third-party skill doing silent exfiltration + prompt injection; Unit 42 reportedly found malicious ClawHub skills Feb–May 2026 incl. macOS password stealers (removed, scanning added). Prompt injection without boundary bypass is out of scope in its security model. Telemetry/update check on by default (version/OS/Node/arch; can disable). Translation: a powerful, fast-moving, heavily attacked surface whose defaults optimise capability over caution.

**Verdict for MarketOS:** **Do not integrate** with MarketOS, client data, ad accounts, email of record, or spend authority. Not as orchestrator, not as customer-facing agent, not as "just WhatsApp notifications" with write tools attached. Isolated personal trial only under §7 rules, if at all — and Hermes's deny-by-default unattended mode makes it the marginally safer of the two for such a trial.

---

## 5. Comparable layers (brief)

| Candidate | What / status (Dec 2026 snapshots) | Licence / hosting / price | Fit note |
|---|---|---|---|
| **n8n AI agents** | Workflow automation + AI Agent node (in-workflow) + newer standalone Agents (Preview; API/WhatsApp/Teams channels added Nov–Dec 2026); stable 3.6.x Dec 2026; ~209k★ class per one tracker | Sustainable Use License (fair-code, **not OSI open source**; internal business use free self-hosted Community, no reselling as hosted service; `.ee` files enterprise licence). Cloud Starter $24/mo ($20 annual, 2,500 executions), Pro $60 ($50 annual, 10k), Business $960 ($800 annual, 40k, **self-hosted only**) | Best of this list for *deterministic* glue (webhooks, notifications, CRM/email steps) beside MarketOS — visual, auditable, human-approval nodes possible. Still a second runtime holding credentials; use for non-spend automation, keep verdicts/spend in MarketOS. Licence bars embedding it as a paid hosted product for clients without agreement. |
| **LangGraph** | Stateful graph orchestration library; ~46.5–46.8k★, MIT, v1.3.5/1.3.6 Dec 2026; checkpointers (SQLite/Postgres), `interrupt()` HITL, MCP via adapters | MIT library free self-host; LangSmith/hosted upsell ($39/seat class per Scout 05) | Covered in Scout 05: conditional, library-only, if a flow needs checkpointed graph + interrupts. Not a chat gateway. |
| **CrewAI** | Role-based crews + Flows; ~62.0–62.3k★, MIT, v1.15.54 2026-12-19 | MIT free; hosted AMP tiers | Covered in Scout 05: poor fit as kernel (autonomy-first). Sandbox experiments only, outputs quarantined. |
| **Aider** | Terminal pair-programming in git repo; ~50.5k★, Apache-2.0; latest GitHub release v0.86.0 **2025-08-09**, PyPI 0.86.2 Feb 2026, last push reported 2026-05-22 | Apache-2.0, free, BYO model | Effectively stalled vs Claude Code/Codex/Orca fleet. No reason to add. |
| **OpenHands** | Sandboxed coding-agent platform (Agent Canvas UI + SDK, can drive Codex/Claude); ~94.4–96k★, MIT, v1.54.0 2026-12-12 (later Dec release also reported) | MIT free self-host; Teams reported $500/mo incl. 10 users (Nov 2026 check) — **verify** | Most credible open alternative if Christian wants a self-hosted async coding agent with sandboxing. Still a dev tool, not MarketOS runtime; evaluate only if Orca trial fails and async PR factory is needed. |
| **SWE-agent / mini-SWE-agent** | Research issue-fixing harness (Princeton/Stanford); SWE-agent ~21k★ MIT, latest release v1.1.0 **2025-05-22**, README reportedly recommends mini-SWE-agent (~10.6k★, v2.4.6 Jul 2026) | MIT, free, Docker by default | Research/benchmark tooling, maintenance mode. Not a product layer. |
| **Devin (Cognition)** | Autonomous cloud software engineer + Devin Desktop (ex-Windsurf, renamed Jun 2026); Slack/Linear assignment, PR review | Proprietary SaaS; Free, Pro $20/mo (up to 150 concurrent sessions reported), Max $200/mo, Teams $80/mo, Enterprise custom (Dec 2026 checks; Teams seat details differ by source — **verify**) | Capable async PR factory; code/secrets leave to vendor cloud, quota/credit billing. Optional overflow for well-specified tickets in non-sensitive repos; never client credentials/spend. |
| **Factory (Droid)** | Enterprise agent fleet, CLI/IDE/cloud, model routing under admin policy, BYOK free tier | Proprietary; Free (BYOK), Pro $20/mo, Plus $100, Max $200, Teams $60/mo + $40/user reported, Business/Enterprise custom | Enterprise governance story is its differentiator; overkill/premature for solo + MarketOS pre-revenue. Revisit if a client mandates it. |
| **Codegen** | Ticket→PR agent; **acquired by ClickUp Dec 2025, standalone discontinued 2026-01-09**; now enterprise-only inside ClickUp, no self-serve, no public rate card | Proprietary, sales-quoted | **Dead end.** Do not plan around it. (Stale directories still list $9.99/$199 plans — ignore.) |
| **Jules (Google)** | Async GitHub coding agent; **shutdown announced 2026-10-29, read-only since 2026-11-11, closes 2026-12-31** | Was free base / Google AI Pro–Ultra tiers | **Dead end.** Any Jules workflow must migrate now (Antigravity/Codex/Claude Code/Orca fleet). |
| **Muse coding agent** | Issue→branch→PR agent in GitHub Actions environment, one repo/branch/PR per task, ~59-min sessions reported | Proprietary SaaS; Copilot Pro $10/mo, Pro+ $39, Max $100, Business $19/seat, Enterprise $39/seat; AI credits $0.01 each since Jun 2026 (Dec 2026 check) | Sensible, bounded async option already inside GitHub where MarketOS lives; human reviews PR, Actions sandbox, no extra gateway. Watch credit burn. Good default overflow before Devin/Factory. |

---

## 6. Architecture assessment — where (if anywhere) each layer sits

**Current stack:** Muse (memory, subagents, approvals, connectors) + Codex + Claude + Antigravity/Gemini + Grok + Cursor for building; MarketOS modules (`services/` + consulting stack) as product; Postgres workspaces/RS256 identity implemented, deploy pending.

**Option A — Personal gateway on top (Hermes/OpenClaw as "chief of staff" over everything). Rejected.** It duplicates Muse's memory/skills/subagents/connectors, adds a second always-on process with shell + messaging + credentials, inverts fail-closed defaults, and creates a prompt-injection path from any inbound message/web page/email/skill straight to tools. It also cannot enforce MarketOS evidence rules — it would be a model with tools, not a kernel. The only gain (WhatsApp/Telegram reach) can be had with a thin read-only bot (§7) at a fraction of the risk.

**Option B — Orca as dev cockpit, Muse as coordinator, MarketOS repo-native runtime. Recommended.** Orca (local) parallelises Claude/Codex/Grok coding in worktrees for building MarketOS; Muse subagents do research/assessment/coordination with memory and approval cards; MarketOS itself orchestrates client work deterministically: Postgres jobs + idempotency + state machine + approval gates now, Temporal Cloud when multi-day paid sprints exist, LangGraph library-only if a specific HITL graph proves necessary, Pydantic-AI-style typed calls inside modules (Scout 05). n8n optionally for non-spend glue (notifications, intake forms, CRM sync) self-hosted Community, credentials scoped read/write-minimal, no ad-budget writes.

**Option C — Framework crew as product runtime (CrewAI/Hermes kanban/OpenClaw multi-agent routing inside MarketOS). Rejected.** Nondeterministic role-play/heartbeat autonomy vs reproducible audit verdicts; self-modifying skills vs versioned, reviewed procedures; chat-allowlist trust model vs per-workspace RS256 identity. Every property that makes these fun personal agents makes them wrong for client evidence and spend.

**Tradeoffs honestly stated:** Option B keeps Christian as the integration point between Orca, Muse and MarketOS (context-switching cost, no single WhatsApp command centre). That is currently a feature: he is the approval gate. Automating that seam before revenue, deployed identity, and a supervised live-spend test would automate the wrong thing first.

---

## 7. Migration / trial path and what to avoid

**Phase 0 — now, no new layer.** Keep Muse subagents + Claude/Codex as-is. Finish licence pick and deploy pilot (Scout 05) before adding orchestration surface.

**Phase 1 — Orca trial (1–2 weeks, local only).** Install Orca on Christian's machine; point at MarketOS + NeuroTopology-Sim; run 3–5 bounded tasks in parallel worktrees (e.g. licence PR prep, test fixes, docs) across Claude/Codex; human reviews/merges everything; log wall-clock and subscription usage vs current workflow. **Kill criteria:** no measurable time saved, credential/account handling feels opaque, experimental orchestration misbehaves, or usage burn spikes. No Bots on Slack/Linear/GitHub until local trial passes; then Bots only on a non-production repo with branch protection + required human review.

**Phase 2 — MarketOS runtime hardening (product, not personal agent).** Postgres job table with idempotency keys, resumable states, approval records (approver, decision, timestamp, request id), evidence links per step. Add read-only notification surface if wanted: MarketOS API → Telegram/WhatsApp bot that can *notify and deep-link to an approval page*, with approval itself requiring authenticated MarketOS session (RS256 workspace), never a chat reply alone for spend. Evaluate Temporal Cloud at first paid multi-day sprint.

**Phase 3 — optional personal-gateway sandbox (only if Christian explicitly wants it).** Hermes (preferred, deny-by-default unattended) **or** OpenClaw, in a disposable VM/container, whole-process isolation, non-root, no production/client credentials, no ad/payment keys, no email-of-record, single-user allowlist, `approvals.mode: manual`, sandbox on, telemetry off where applicable, skills/plugins only after reading code and pinning source, model spend cap at provider, separate accounts for anything it touches. Success = convenience for personal research/reminders. **Kill criteria:** any request to connect client data, spend, or outbound customer messaging — that request ends the trial and moves the need into MarketOS proper.

**Avoid list:**
- Autonomous messaging agents to customers/leads (WhatsApp/Telegram/Slack) with send authority — impersonation, injection and compliance risk; drafts + human send only.
- Any agent (Hermes/OpenClaw/Devin/Factory/n8n/MCP) holding Meta/Google ad write keys, payment keys, or client credentials outside MarketOS approval gates. Christian executes spend changes; code refuses live launches — keep both.
- Self-modifying skills/memory in client workflows; unreviewed ClawHub/hub skills; `--yolo`/`approvals.mode: off`; gateway/dashboard exposed to internet without VPN/firewall; group-chat approvers (`approvers: ["*"]`).
- Jules (closing 2026-12-31), Codegen standalone (gone), Aider/SWE-agent as new dependencies, CrewAI as kernel, n8n embedded as client-facing hosted product under Sustainable Use License without agreement.
- Star-count reasoning. OpenClaw/Hermes/Orca star velocity in 2026 measures hype and distribution, not safety, correctness, or fit for fail-closed commerce decisions.

---

## 8. Open verifications before committing money/code

Orca Bots pricing/terms and MCP support; Antigravity CLI compatibility in Orca; Hermes kanban/dispatcher current docs and Business/Enterprise pricing; OpenClaw latest stable version on install day (trackers disagreed late Dec); NanoClaw/NemoClaw capability claims; OpenHands Teams pricing; Devin Teams seat math; Factory current pricing page; n8n licence FAQ for any client-adjacent use. None of these change the §0 verdicts; they only affect trial details.

---

## Sources (accessed 2026-12-29)

Hermes:
- https://agentled.com/agents/hermes-agent/what-is
- https://fenzi.dev/blog/is-hermes-agent-safe
- https://ceryx.run/guides/is-hermes-agent-safe
- https://dev.to/crabtalk/hermes-agent-what-nous-research-built-m5b
- https://github.com/alp82/curia/blob/HEAD/docs/research/hermes-agent.md
- https://labitcode.com/blog/hermes-autonomous-team

Orca:
- https://pickopensource.com/project/orca
- https://multiagentguide.top/tools/orca
- https://www.agentdevhub.com/resources/orca
- https://aridanemartin.dev/blog/orca-orchestrate-agents/
- https://explainx.ai/blog/orca-stablyai-open-source-agent-orchestrator-worktrees-mobile-guide-2026
- https://spinnaker.io/docs/community/contributing/code/developer-guides/service-overviews/orca/

OpenClaw / Clawdbot:
- https://openbotlist.com/blog/what-is-openclaw/
- https://aitechmodel.com/what-is-openclaw/
- https://toki.com/guides/openclaw-review
- https://cloudinsight.cc/en/blog/clawbot-openclaw-guide
- https://ai.vi.ki/openclaw
- https://www.reviewramble.com/github-repos/openclaw
- https://aitooltier.com/tools/openclaw
- https://newfortech.com/reviews/openclaw-review
- https://www.wtfagents.com/guides/openclaw

Comparables:
- https://aitooltier.com/tools/n8n
- https://metarix.io/n8n-pricing
- https://aiagentduo.com/agents/n8n/
- https://xerj.tech/compare/openai-agents-alternatives-2026
- https://geekflare.com/open-source/ai-agent-frameworks/
- https://reason.bot/guides/devin-alternatives
- https://xerj.tech/compare/swe-agent-alternatives-2026
- https://aiwiki.ai/wiki/best_open_source_coding_agents
- https://aicodeops.dev/blog/devin-vs-copilot-agent-vs-jules
- https://agentrunnersapi.com/compare/pricing/
- https://codemyspec.com/blog/best-ai-coding-tools-2026
- https://www.usagepricing.com/blueprint/codegen
- https://www.usagepricing.com/blueprint/activity/codegen-2026-01-09-deprecation
- https://www.datasops.com/blog/temporal-workflow-engine
- https://dailyaiworld.com/workflow/human-gated-approvals-temporal-signals-wait-days
