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
