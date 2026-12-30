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
