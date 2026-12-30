# MarketOS as an Agent-Operated Service — Assessment

**Date:** 26 December 2026 · **Repo:** github.com/ChristianV997/MarketOS, main at `7843347` (merge of PR #554, 2026-12-26) · **Method:** read-only inspection of the repo tree, service docs, deploy config, and open PRs. No code was run, nothing modified. Christian is actively merging remaining PRs with Claude/Codex; this assesses the repo as it stands mid-merge-train.

**Question:** Can MarketOS be run here in Muse with multiple agents, each operating one module as a service — research, supplier/economics, listing/creative, ads allocation, reporting — delivering paid audits/sprints/retainers?

**Short answer: Yes for the audit, with conditions for the sprint, not yet for autonomous ads.** The repo has grown far beyond the November assessment: it now has a real service layer (`services/`, 8 modules + consulting stack) with CLI + API + report persistence, workspace isolation, a live-mode safety checklist, and an agentic-company governance layer. That maps unusually well onto Muse subagents. The blockers are no longer "does the analysis exist" but: live integrations unverified, no identity provider wired (per PR #557), Render deploys failing, no LICENSE, and no client data yet.

---

## 1. Repo state today

### Structure (actual, verified from tree)
- **`services/`** — the sellable layer. 8 modules with CLI (`marketos/cli.py`), API routes (`api/routes/services.py`), markdown report persistence (`services/reporting/`), and honest commercial status labels (`services/status.py`): `product_research`, `unit_economics`, `ecommerce_operator`, `creative_growth`, `customer_intelligence`, `sales_automation`, `digital_products`, `profit_stack_advisor`. Plus a consulting stack built since November: `consulting_offers`, `consulting_engagement`, `consulting_economics`, `consulting_evidence_register`, `consulting_delivery`, `consulting_portfolio`, `consulting_proposal_draft`, `market_research`, `market_research_evidence`, `supplier_logistics_research`, `geographic_opportunity`, `opportunity_discovery`, `validation_experiments`.
- **`backend/`** — very large (~70 subpackages): `commercial/` (product_research, customer_intelligence, profit_stack_advisor cores), `discovery/` (opportunity pipeline, evidence registries, validation sprints), `decision/` (budget allocator, capital policy, portfolio engine), `optimization/` (budget actuator/scaling), `agents/` (allocator, domain agents, self-healing), `commerce/` (catalog, launch, orders, live_authority, owner reports), `integrations/` (shopify_client, meta_ads_client, tiktok_ads, stripe_mx, mercado_pago_mx, chatwoot, supabase, medusa, woocommerce, postiz, mautic, n8n…), `identity/` (principal, roles, workspaces, operator gates), `workspaces/` (client_workspace, credential_scope, live_mode_checklist), `governance/` (approval policy, proposals), `organization/` (departments, agent roles, planner/executor/reviewer), `execution_cockpit/` (approval, payload guard), `ledger/`, `events/`, `research/`, `signals/` + `adapters/` (TikTok/YouTube/Reddit/Amazon/MercadoLibre/Alibaba trends).
- **`agents/`** (top-level) — ads_agent, creative_optimizer, auto_kill, human_gate, execution/{ads,creative,funnel,product}_agent.
- **`frontend/`** — React/Vite/Tailwind, Services page wired to `/api/services/*`, extensive frontend tests.
- **`docs/`** — 150+ docs including `SERVICE_MODULES.md`, `LIVE_MODE_SAFETY.md`, `AGENTIC_COMPANY_ARCHITECTURE.md`, `CONSULTING_REVENUE_PLAYBOOK.md`, `CLIENT_WORKSPACE_ISOLATION.md`, `RENDER_RAILWAY_WOOCOMMERCE_BOUNDARY.md`.
- **Stack:** Python (FastAPI `backend/api.py`), DuckDB, Qdrant vector layer, Supabase canonical events (staging), Docker Compose variants, deploy packs for Render/Railway/Vercel/Fly/Cloudflare/AWS/Supabase.
- **Tests/CI:** large `tests/` tree (services, integration, security, identity, commerce_canonical…), 17 GitHub workflows (ci, strict_ci, lightweight_ci, codeql, semgrep, agentic-quality-gate…). PR bodies cite focused test packets passing locally; hosted CI state per-PR is Christian's merge train to verify — unverified here.
- **No LICENSE file** still (only `THIRD_PARTY_NOTICES.md`, `docs/oss/LICENSE_MANIFEST.yml`). November blocker unchanged.

### Open PRs (19, as of 2026-12-26 evening)
13 draft, 6 ready. The important one: **#557** "Fix post-merge defects, gate open action routes and stop the CI queue flood" — its own description is the most honest status document in the repo: worker commerce launcher ignored kill switch/daily cap (fixed in PR), live TikTok launches sent placeholder video ids (now refused), several anonymous action routes (now gated), **"the API kill switch answers 503 because no identity provider is wired."** Others: #528 gate automatic ad budgets on verified contribution evidence, #527 fail closed on unverified inventory/storefront authority, #541 block caller-asserted validation-sprint authorization, #522 block unverified live execution in Browser Use worker, #508 read-only Meta Marketing Insights evidence, #509 Google Ads keyword demand adapter, #490 CJ supplier discovery. Direction of travel is consistently fail-closed — good for client work, and it confirms live paths are being hardened precisely because they were not safe.

### Render failures
`deploy/render/render.yaml`: single Python web service, `pip install -r requirements.txt`, `uvicorn backend.api:app`, health `/health`, MVP mode on, public commerce runs off. 19+ build failures 2026-12-26 morning across unrelated merges points to build-config/environment (requirements resolution, Python version, or a dependency advisory break — PR #558/#538 mention a Pillow advisory blocking the optional OSS profile and Streamlit dependency surgery in flight), not to any single PR. Exact error line is in the Render log, not determinable read-only from the repo — unverified. Note the agent-operated model below does not depend on Render: agents can run the CLI locally in Muse's workspace; Render only matters for a client-facing dashboard/API.

---

## 2. Module-by-module agent mapping

Autonomy scale: **Full** = agent runs it, human reviews output · **Approve** = agent prepares, human approves before external effect · **Not yet** = do not operate for clients today.

| Module (real path) | Agent operator does | Inputs → Outputs | Tools/connectors needed | Autonomy today | Blockers |
|---|---|---|---|---|---|
| Product/market research — `services/product_research`, `services/market_research`, `backend/discovery/`, `backend/adapters/*_trends.py`, `backend/signals/` | Runs discovery/validation pipeline, gathers trend/competitor evidence, writes opportunity audit with real-vs-mock provenance table | product/category/price → `ProductAuditResult` + markdown report | Muse web research + browser (Meta Ad Library, MercadoLibre, TikTok), repo CLI | **Full** (analysis only) | Trend adapters' live data quality unverified; evidence freshness depends on agent research discipline |
| Supplier/economics — `services/unit_economics`, `services/supplier_logistics_research`, `backend/validation/suppliers.py`, `backend/economics/` | Collects supplier quotes (CJ/AliExpress/web), computes margin, break-even CAC/ROAS, scenarios, verdict | cost/price/shipping → margins, required ROAS, verdict | Browser research, spreadsheets, repo CLI; CJ credentials for live probe (PR #490) | **Full** | Supplier quotes are agent-gathered, need source citation per quote; no live supplier ordering (correctly blocked) |
| Customer intelligence — `services/customer_intelligence` (7 vertical playbooks incl. luxury_products, clinic_wellness, coaching) | ICP, segments, lead/publicity strategy, vertical playbook | business type/geo → sprint report | Web research, repo CLI | **Full** | Priors from offline datasets "when populated" — check population state before selling numbers |
| Listing/creative — `services/creative_growth`, `backend/creative_intelligence/`, `backend/creation/` | Ad angles, hook×angle matrix, UGC briefs, content calendar, fatigue analysis; Muse adds image/video generation | product/signals → creative plan + assets | Muse media tools, Instagram/Facebook connectors for publishing drafts | **Full** for generation; **Approve** for publishing | Claim-safety module exists (`claim_safety.py`) — use it; publishing to client accounts needs their access + approval |
| Ads allocation — `backend/decision/budget_allocator.py`, `backend/optimization/`, `agents/ads_agent.py`, `agents/auto_kill.py`, `services/ecommerce_operator` (kill/scale) | Reads campaign performance, reconciles contribution profit, recommends kill/iterate/scale; prepares budget changes | spend/revenue/orders → `ScaleDecision` with reason | Meta Ads connector (Muse has meta_ads), TikTok (no Muse connector — browser), client ad account access | **Approve** for recommendations; **Not yet** for autonomous spend changes | Live Meta/TikTok paths unverified against real accounts; #557 shows kill-switch defects only now being fixed; #528 (gate auto budgets on verified evidence) still draft. Human must approve every spend change |
| Ecommerce operator / sprint — `services/ecommerce_operator`, `backend/commerce/` | Launch-readiness gate, experiment envelope, contribution-profit reconciliation from ledger | validation+economics+kill criteria → readiness + decisions | Shopify connector (Muse) read-only first; client store access | **Approve** | `needs_live_data` by design — trustworthy only with client's real numbers; storefront publish manual per boundary doc |
| Sales automation — `services/sales_automation` | Lead qualification simulation, FAQ from supplied context, handoff scoring, Chatwoot draft staging | scripted leads → session + handoff | Chatwoot credentials | **Not yet** as client service (repo's own label: `ready_for_internal_use`) | No autonomous outbound messaging — by design; sell only as setup plan |
| Profit stack advisor — `services/profit_stack_advisor`, `backend/stack_planner/`, `backend/costs/` | Recommends cheapest sufficient stack (Woo vs Shopify, Stripe MX vs Mercado Pago) with cost governance | business model/revenue → stack recommendation | Repo CLI | **Full** | None material; good add-on to audits |
| Digital products — `services/digital_products` | Offer/funnel/content plan + validation estimate | offer/price/audience → launch plan | Repo CLI, media tools | **Full** | Validation estimate is a model, label as such |
| Reporting/orchestration — `services/reporting/`, `backend/deliverables/`, `backend/organization/`, `backend/governance/` | Assembles client report package, evidence register, approval ledger | module outputs → client deliverable | Muse artifacts/docs, Drive/Gmail for delivery | **Full** | Uniform output envelope deferred (documented); agent layer must normalize |

The repo's own status labels agree with this mapping: 6 modules `ready_for_client_service`, ecommerce operator split ready/needs-live-data, sales automation internal-only, SaaS `future_saas`.

---

## 3. Orchestration design

**What Muse provides natively:** subagents (one per module, parallel), browser tasks (research, platform UIs), connectors (Shopify, Meta Ads, Instagram, Facebook, Gmail, Drive, GitHub), media generation, scheduled checks (cron — e.g. daily ads performance pull during a sprint), approval cards for external sends/spend, persistent workspace + memory per client, artifact reports.

**What MarketOS code provides:** the deterministic math (unit economics, break-even, allocator, bandit), structured schemas/envelopes, workspace isolation (`backend/workspaces/`, verified by `tests/services/test_workspace_isolation.py`), live-mode checklist (`backend/workspaces/live_mode_checklist.py` — journaled, fail-closed), governance proposals/approvals (`backend/governance/`), evidence registers, report rendering. This division is the right one: agents do judgment/research/communication; MarketOS does arithmetic and guardrails. Never let an agent free-hand a margin calculation the kernel can do.

**Proposed operating structure per client engagement:**
- **Coordinator agent** (main chat): owns client brief, intake, pricing, final QA, client communication. Only agent that talks to the client.
- **Module agents** (subagents): Research, Economics/Supplier, Creative, Customer, Ads (sprint/retainer only), Reporting. Each gets a scoped brief, the client workspace folder, and returns structured output + report file.
- **Shared state:** one folder per client in Muse workspace mirroring MarketOS workspace id; module outputs as JSON + markdown (the repo already persists both); evidence register as the single source for every external claim/quote with source + date.
- **Approval gates (non-negotiable):** (1) Christian approves audit verdict before delivery; (2) client approves sprint budget + kill criteria before any spend; (3) Christian approves every live campaign/budget change during sprint/retainer — agents recommend, human clicks; (4) no client credential ever enters chat — connector OAuth or client-side access grants only; (5) MarketOS live-mode checklist must pass in code before any live action the code performs.
- **Cadence:** audit = one parallel burst (hours). Sprint = daily cron pull of ad/store metrics → Ads agent decision memo → Christian approval → change. Retainer = weekly cycle of the same + creative batch.

---

## 4. Gaps ranked by severity (for first paid audit/sprint)

1. **No live proof / no case study.** Still true since November. Mitigation already planned: luxury brand as client #1 sample audit. Without it, sell analysis + decision, never ROAS.
2. **Live ads paths unverified + safety defects just fixed in #557** (kill switch ignored, placeholder TikTok video ids, anonymous action routes). Until #557/#528/#527 merge and a supervised live test runs on Christian's own ad account with a tiny budget, agents must not execute spend. Recommendation-only mode.
3. **No identity provider wired** (API kill switch 503, per #557). Fine for agent-operated CLI work; blocks any client-facing API/dashboard. Do not expose the Render API publicly until auth lands — the boundary doc already says private API, simulated default.
4. **Render deploys failing.** Blocks dashboard demo; does not block CLI/agent delivery. Fix or park it — don't let it gate revenue.
5. **No LICENSE.** A pilot client (or their lawyer) will ask. Pick MIT or Apache-2.0 before outreach; service delivery itself doesn't require it, but the question will come.
6. **Data provenance discipline.** Research modules mix real adapters, fixtures, and priors; the provenance table exists — agents must populate it honestly and cite every supplier quote/competitor price with source+date. This is the main quality risk in agent operation.
7. **Client data access.** Audit needs only intake numbers (price, cost, current spend/ROAS if any). Sprint needs: ad account access (Meta Business Manager partner access preferred over credentials), store read access (Shopify collaborator / Woo API keys via secure flow), ground-truth revenue (orders export) for contribution reconciliation — platform self-reports alone are explicitly distrusted by the operator module, correctly.
8. **Uniform envelope / API polish** — documented deferral; agent layer normalizes outputs, minor.
9. **Sales automation not sellable yet** — exclude from offers until real messaging adapter + approval controls exist.

**Simulation vs live, plainly:** analysis modules are real deterministic code over supplied/agent-gathered inputs (not simulation). The autonomous commerce loop (discover→launch→optimize spending real money) remains simulation/dry-run by default with live paths implemented but unverified. The audit sells the first; the sprint tests the second under human control; nobody should sell the third yet.

---

## 5. Verdict and first pilot

**Verdict: Feasible now for paid audits; feasible with named conditions for a supervised sprint; not yet for autonomous ads operation or SaaS.**

### Pilot: one client audit, end-to-end
Use the luxury watch brand as client #1 (known numbers: 20 watches, 150,000 MXN retail, ~10,000 MXN commission/sale, ad break-even under 10,000 MXN/sale if Christian-funded) — or first external client at 7,500–15,000 MXN for one product.

1. **Intake (coordinator, 30 min):** product, price, cost-to-deliver, current spend/sales, goal. Create client workspace.
2. **Parallel module burst (agents, 2–4 h wall clock):** Research agent (demand, competitors, Meta Ad Library angles), Economics agent (supplier/cost evidence + `unit-economics` CLI run, break-even CAC/ROAS), Customer agent (ICP + luxury playbook), Creative agent (angles/hooks/UGC briefs + 2–3 sample assets), Profit-stack agent if store setup is in scope.
3. **Synthesis (reporting agent + coordinator, 1 h):** verdict launch/fix/kill, test budget + kill/scale rules, evidence register, client report artifact.
4. **Christian QA gate (30–60 min):** check every number traces to evidence or kernel output; approve verdict.
5. **Delivery + sprint offer:** report walkthrough; sprint quoted 25,000–75,000 MXN only if verdict is launch.

**Honest numbers:** agent wall-clock ~half a day; Christian time ~1.5–2.5 h per audit (intake, QA, delivery). At 7,500–25,000 MXN/audit that's the margin story — the constraint is client acquisition and QA, not production. Sprint adds daily 15–30 min Christian approval time plus client's ad budget at risk; retainer 15,000–40,000 MXN/month needs the sprint to have produced a result first. AI subscription overhead (~2,000–2,500 MXN/month across 5 tools) is already sunk cost.

**Conditions before first sprint:** #557 merged; one supervised live test on Christian's own Meta account (small budget, agent recommends, Christian executes, kill switch verified); client partner-access (not passwords); written kill criteria + budget ceiling signed by client.

---

## 6. Risks

- **Ad spend authority:** the single largest risk. #557 proves spend-safety defects existed in code paths an agent might have invoked. Policy: agents never hold spend authority; every budget change is a human-approved action with ceiling + kill criteria pre-agreed. MarketOS live-mode checklist + kill switch are second lines, not substitutes.
- **Platform ToS:** Meta/TikTok/Shopify automation must use official APIs/connectors and client-granted access; browser automation on client accounts risks bans — use Muse's Meta Ads/Shopify connectors and partner access. Scraping trend sources (adapters) should stay within each platform's terms; prefer official libraries (Meta Ad Library) and cited public data.
- **Credentials:** client credentials via OAuth/partner grants/secure vault only, scoped per workspace (`backend/workspaces/credential_scope.py` models this); never in chat, never in agent briefs, never shared across clients. Workspace isolation test exists — keep client folders equally separated in Muse.
- **Quality control:** agent research can hallucinate supplier prices/competitor claims. Controls: evidence register with source+date for every external number, provenance table in every report, kernel-only math, Christian QA gate, claim-safety check on creative. Sell decision quality, label model estimates as estimates.
- **Expectation risk:** no live ROAS proof exists. Contracts/pitches must say analysis + supervised test, not guaranteed returns — the November offer sheet already frames this correctly; keep it.
- **Repo churn risk:** 19 open PRs and daily merge trains mean module interfaces may shift under the agents. Pin engagements to CLI/API surfaces (stable, documented in `SERVICE_MODULES.md`), not internal backend functions.

---

*Sources: repo tree and docs at main `7843347` (2026-12-26), `docs/SERVICE_MODULES.md`, `docs/LIVE_MODE_SAFETY.md`, `docs/AGENTIC_COMPANY_ARCHITECTURE.md`, `docs/RENDER_RAILWAY_WOOCOMMERCE_BOUNDARY.md`, `deploy/render/render.yaml`, open PR list incl. #557/#528/#527 descriptions, November offer sheet. Unverified: hosted CI status, Render error line, live adapter data quality, dataset-prior population state — none were run or executed for this assessment.*
