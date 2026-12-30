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
