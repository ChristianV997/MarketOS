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
