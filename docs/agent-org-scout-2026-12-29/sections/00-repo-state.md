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
