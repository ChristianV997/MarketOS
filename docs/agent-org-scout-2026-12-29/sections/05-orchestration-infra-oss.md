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
