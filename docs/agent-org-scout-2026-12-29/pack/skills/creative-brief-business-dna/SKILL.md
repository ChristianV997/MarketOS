---
name: creative-brief-business-dna
description: "Use when producing an evidence-gated creative brief for MarketOS creative_growth — Business DNA extraction, hook×angle matrix, UGC briefs, listing/ad copy constraints, or a next-batch plan. Trigger on: 'creative brief', 'Business DNA', 'ad angles/hooks', 'UGC brief', 'creative batch', 'listing copy', or before generating assets in Pomelli, Meta Advantage+ Creative, TikTok Symphony, Shopify Sidekick, Creatify, or Pencil."
---

# Creative Brief + Business DNA — MarketOS

MarketOS does not build creative models or editors — platforms give generation away.
Its layer is the brief: product truth, claims allowed/forbidden, margin constraints,
human approval, asset provenance/disclosure, and creative-to-ROAS feedback. This skill
emulates Google Pomelli's Business DNA workflow inside MarketOS (Pomelli has no public
API; manual operator use only — never scrape or automate its UI).

## Trigger conditions

- A client/product needs ad angles, hooks, UGC scripts, listing copy, or a creative batch.
- An operator is about to generate assets in any external tool and needs the brief first.
- Existing creative is fatiguing and a next batch must be planned from performance data.
- A luxury/brand client needs tone/visual identity extracted before content production.

## Inputs required

1. **Product truth sheet:** verified specs, materials, dimensions, variants, what's in
   the box, shipping time/cost to target country, returns policy — each with source
   (supplier quote, client document). Unknown fields stay blank, never invented.
2. **Economics constraints:** price, landed cost, margin floor, break-even CPA/ROAS
   (from `unit_economics` on live inputs, or marked `[unverified]`).
3. **Brand source material:** website/store URL, existing assets, logo/fonts/colours if
   supplied, tone examples, language (Spanish copy for MX clients — note Pomelli is
   English-only, so its output needs rework, not copy-paste).
4. **Claims register:** claims the client can substantiate, claims forbidden
   (health/earnings/before-after/competitor comparisons need substantiation or they
   are forbidden), required disclosures.
5. **Performance history if any:** live CTR/CPA/ROAS per existing creative from the ad
   account/store — Class A only. No history = say so; do not fabricate fatigue data.
6. **Channel + format targets:** Meta/TikTok/Google/Shopify listing; placements,
   aspect ratios, character limits where known (`[unverified]` if not checked).

## Procedure

1. **Extract Business DNA** from supplied material only: tone (3 adjectives + example
   sentence in-brand / out-of-brand), colours (hex as read), fonts, imagery style,
   recurring motifs, price positioning, audience. Every element cites its source page/
   asset. If Pomelli is used manually by the operator, ingest its exported DNA/assets
   as operator-supplied material with provenance — MarketOS does not call Pomelli.
2. **Freeze product truth + claims.** Build the allowed/forbidden claims table before
   writing a single hook. No invented sales, reviews, discounts, specs, materials, or
   shipping promises (repo rule #601). AI-generated scenes must be compared against
   supplier truth photos; colour/logo/texture alteration = reject or label.
3. **Build the hook×angle matrix.** Angles from customer intelligence/VOC evidence
   (review verbatims, support themes) where available; mark angles derived from
   priors/spy tools as hypotheses. Each cell: hook (first 3 seconds / headline),
   angle, proof element (must map to allowed claims), format, CTA.
4. **Write UGC/asset briefs** per selected cell: script beats, on-screen text, shot
   list, presenter/avatar requirements, disclosure line (AI-generated/avatar content
   must be disclosed per platform rules), do-not-say list.
5. **Route production** (recommend, human approves any paid tool): platform-native
   free first (Meta Advantage+ Creative, TikTok Symphony, Shopify Sidekick for
   listings), Pomelli manually, then specialist (Creatify app/MCP, Photoroom/Claid
   photo APIs, Pencil operator seat). Record which Advantage+/Symphony enhancements
   are on/off per ad as evidence. Note asset lock-in: Meta-generated assets may be
   restricted to Meta platforms — verify current terms before cross-channel reuse.
6. **Register every asset** before launch: asset ID, brief cell, tool + model if known,
   prompt/script version, claims used, disclosure applied, approver, channel. No
   registry entry, no launch recommendation.
7. **Close the loop.** After live spend (human-executed), record CTR/CPA/ROAS per
   asset from account/store data into the creative-to-ROAS registry. Fatigue verdicts
   require live performance; a tool's predictive score (Pencil etc.) is never evidence.

## Output template (exact skeleton)

```markdown
# Creative Brief — <client/product> — <channel>
- Date: <YYYY-MM-DD HH:MM TZ> | Author agent: <tool/agent> | Approver: Christian/client
- Product truth source: <quote/doc> | Economics: price <…>, break-even CPA <…>, label: [live read|unverified]
- Language: <es-MX/en> | Formats: <placements, ratios>

## Business DNA
- Tone: <3 adjectives> | In-brand: "<example>" | Out-of-brand: "<example>"
- Colours: <hex as read + source> | Fonts: <…> | Imagery: <…>
- Positioning/audience: <…> — source: <URL/asset>, accessed <date TZ>

## Claims register
| Allowed (substantiated) | Source | Forbidden |
|---|---|---|
| … | … | … |

## Hook × angle matrix
| # | Hook | Angle | Proof (allowed claim) | Format | CTA | Evidence basis |
|---|---|---|---|---|---|---|
| H1 | … | … | … | … | … | VOC/prior/spy-hypothesis |

## Asset briefs
### <asset ID> (from H#)
- Script/beats: … | On-screen text: … | Shots: …
- Disclosure: <AI/avatar line> | Do-not-say: …
- Production route: <tool> | Registry entry: <ID>

## Approval gate
- [ ] Claims checked against register  - [ ] Truth-photo comparison (AI scenes)
- [ ] Disclosure applied  - [ ] Human approved batch before any spend
## Gaps / unverified
- <…>
```

## Guardrails (non-negotiable)

- **No invented claims, ever.** Sales figures, review counts, discounts, specs,
  materials, shipping promises, and before/after results come from the truth sheet
  or they do not appear. Generated copy that invents them is rejected, not edited soft.
- **Never a verdict on simulated data.** "This angle will convert" is not claimable
  from priors, spy tools, or AI scores. Briefs propose tests; live results decide.
  Spy/social creative sightings are discovery-only hypotheses.
- **Human approves spend.** Free creative never justifies unapproved spend. Batch
  approval ≠ launch approval; Christian/client approves launch and budget, a human
  executes. Disable any tool's auto-launch/optimise agent (e.g. Creatify Ad Agent).
- **Citation format:** `[claim] — source: <system/tool + object, or URL>, accessed <YYYY-MM-DD HH:MM TZ>, value as read: <exact figure/text>, label: [live read | code read | PR states | doc read | hosted checks | unverified]`.
- **ToS:** Pomelli manual-only, no scraping/UI automation; check output/commercial
  terms and avatar likeness/voice rights before client use; AI disclosure on every
  generated asset; regulated categories (health, finance) get opt-out defaults for
  platform generative enhancements.
- Author ≠ reviewer: a second agent/human checks claims + disclosure before the
  batch is recommended for launch.

## Failure / escalation path

- Product truth incomplete → brief ships with blanks flagged; asset production for
  affected claims stops until the client/supplier supplies truth. Escalate to Christian
  if the client pressures for unsubstantiated claims.
- Brand material contradicts product truth (site says "leather", supplier says PU) →
  stop, cite both, escalate; truth sheet wins only after Christian/client confirms.
- Tool terms/licence unclear for client commercial use → do not generate client assets
  there; escalate with the specific term in question.
- No live performance data but client wants a fatigue verdict → refuse the verdict,
  offer the measurement plan (registry + first live batch) instead.

## Deployment note

Portable `SKILL.md` (frontmatter: `name` + `description` only, per scout §§06a/06b).
Deploy to `.claude/skills/creative-brief-business-dna/`,
`.agents/skills/creative-brief-business-dna/`, `.grok/skills/creative-brief-business-dna/`.
Tool invocation syntax (`/creative-brief-business-dna`, `$creative-brief-business-dna`)
and external-tool UI/API details (Pomelli, Creatify MCP, Pencil) are scout-reported as
of 2026-12-29 — **[UNVERIFIED]** at time of use; re-check terms/pricing before client work.
