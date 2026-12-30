---
name: supplier-quote-verification
description: "Use when verifying a supplier quote or landed cost for MarketOS product research / unit economics — CJ Dropshipping, Zendrop, Spocket, Printful, AutoDS, AliExpress, Alibaba, or a direct supplier. Trigger on: 'verify this quote', 'landed cost', 'supplier comparison', 'can we sell this at X', before any unit-economics verdict, listing price, or sample/order decision."
---

# Supplier Quote Verification — MarketOS

A unit-economics verdict is only as real as its landed cost. "AliExpress price $X"
without freight is a simulated verdict — refuse it. This skill turns a supplier
listing or quote into verdict-grade evidence, or states exactly why it is not.

## Trigger conditions

- A product candidate needs a landed cost before pricing/verdict.
- Two or more suppliers must be compared for the same variant.
- A quote is stale, freight-less, variant-ambiguous, or from a dry-run/mock client.
- Before recommending a sample order, listing price, or sprint product.

## Inputs required

1. **Exact product + variant:** name, SKU/link, variant attributes (size/colour/spec),
   quantity/MOQ, target country and delivery address type (residential/warehouse).
2. **Quote artefact:** CJ API response (with response/request ID), captured catalogue
   price + shipping table, or written supplier quote (PDF/chat/email) — with timestamp.
   A bare product-page price is an input to verify, not a verified quote.
3. **Selling context:** intended price, channel fees (Shopify/payment/Mercado Pago/
   Stripe MX as applicable), expected return rate if known, currency.
4. **Flag state:** supplier clients run dry-run mock quotes by default
   (`SUPPLIERS_DRY_RUN`, separate orders dry-run). Record whether this quote came
   from live transport, sandbox, or mock. Mock = Class D, full stop.
5. **Constraints:** delivery-time promise the listing will make, branding/packaging
   requirements, compliance (restricted categories, import rules for target country).

## What a verdict-grade quote contains (all fields, or it's a gap)

Per product/variant: supplier, variant, product price, freight to target country
(by shipping method), delivery estimate (processing + transit, stated separately),
fees (platform, warehousing, inbound/outbound/stocking where applicable), MOQ,
timestamp, and source (API response ID / captured quote). Unstated tax/duty is a
missing-evidence gap, never zero. Unstated freight is not "free shipping" unless
the quote says so for that country/method.

Supplier-route notes (scouted 2026-12-29; re-verify before client promises):

- **CJ Dropshipping:** only real programmatic supplier — Open API 2.0, core free,
  pay product+shipping per order. Quoting ≠ ordering; orders have their own dry-run
  gate and required fields. Sandbox unless explicitly disabled.
- **Zendrop / Spocket / Printful / AutoDS / DSers:** no public developer API found
  `[unverified]` — evidence = captured catalogue price + shipping table, timestamped,
  inside the client's store context. Recommend/configure; do not promise API quotes.
- **AliExpress:** DS/affiliate APIs are approval-gated; marketplace price without
  freight-to-country is not a quote. No scraping as evidence.
- **Alibaba / direct:** human negotiation; evidence = written quote filed in the audit,
  plus sample/QC plan before volume. MOQ and payment terms are part of the quote.

## Procedure

1. **Pin the variant.** Match quote variant to listing variant attribute-by-attribute.
   A quote for the base variant does not price the premium variant.
2. **Capture the artefact.** Save API response / screenshot / PDF with access
   timestamp and account context. Record dry-run/sandbox/live state in the same breath.
3. **Build landed cost, line by line:**
   `landed = product + freight (method named) + supplier/platform fees + duty/tax
   (stated or GAP) + payment/channel fees + returns allowance (stated assumption)`.
   Show every line; a single blended number is not verification.
4. **Sanity-check delivery:** processing days + transit days vs the promise the
   listing/ads will make. A cheap quote that breaks the shipping promise is a
   returns/refund liability — price that in or reject the method.
5. **Cross-check at least one alternative** (second supplier or second shipping
   method) for any product heading to a verdict, or state why only one source exists.
6. **Feed unit economics.** Hand landed cost + provenance to `unit_economics`;
   recompute margin and break-even CPA/ROAS. If any landed line is a gap, the
   economics output is scenario-labelled, not a verdict.
7. **Set quote expiry.** Prices/freight move; stamp `valid as read <date>`, and a
   re-verify date (default: before listing, before sprint launch, or 14 days,
   whichever is first — state the choice).
8. **Hand to evidence gate** (author ≠ reviewer) when the quote carries a client verdict.

## Output template (exact skeleton)

```markdown
# Supplier Quote Verification — <product / variant>
- Date: <YYYY-MM-DD HH:MM TZ> | Verifier agent: <tool/agent> | Target country: <…>
- Supplier: <name> | Route: API | captured catalogue | written quote
- Artefact: <response ID / file / URL> | Mode: live | sandbox | dry-run mock
- Variant pinned: <attributes> | MOQ: <…> | Quantity priced: <…>

## Landed cost (currency: <…>, FX rate/date if converted: <…>)
| Line | Amount | Source | Label |
|---|---|---|---|
| Product | … | … | [live read/unverified] |
| Freight (<method>) | … | … | … |
| Supplier/platform fees | … | … | … |
| Duty/tax | … or GAP — unstated | … | … |
| Payment/channel fees | … | … | … |
| Returns allowance | … (assumption stated) | … | … |
| **Landed cost / unit** | **…** | | |

## Delivery
- Processing: <days> + transit: <days> (<method>) vs listing promise: <…> → OK | RISK

## Alternative checked
- <supplier/method, landed cost, delivery, why not chosen>

## Economics hand-off
- Intended price: <…> | Margin at landed: <…> | Break-even CPA/ROAS: <from unit_economics run ID>
## Verdict on the quote: VERDICT-GRADE | SCENARIO-ONLY | REJECTED
<Reason. Gaps listed. Re-verify by: <date/trigger>.>
## Approval needed
- Sample/order/spend: <none proposed | proposal for Christian/client to approve + execute>
```

## Guardrails (non-negotiable)

- **Never a verdict on simulated quotes.** Dry-run/mock/sandbox numbers are labelled
  and cannot carry pricing, margin, or go/no-go claims.
- **Freight, duty, and fees are never silently zero.** Unstated = gap = scenario-only.
- **Spy-tool "winning product" data does not verify a supplier.** Discovery-only;
  the quote artefact is the evidence.
- **Human approves spend.** Verification never places an order, pays a sample, or
  commits MOQ. Propose; Christian/client approves and a human executes. Quoting and
  ordering are separate gates — a verified quote authorises neither.
- **Citation format:** `[claim] — source: <system/tool + account/object, or URL>, accessed <YYYY-MM-DD HH:MM TZ>, value as read: <exact figure/text>, label: [live read | code read | PR states | doc read | hosted checks | unverified]`.
- No supplier credentials in agent configs/prompts; API keys via secret store only.
  No scraping supplier/marketplace sites as evidence.

## Failure / escalation path

- Quote cannot be obtained live (no API, no account, approval-gated) → SCENARIO-ONLY
  with the access needed named; escalate to Christian before promising a client date.
- Supplier terms conflict with listing promise (delivery, branding, returns) →
  escalate with both texts cited; do not average or assume.
- Landed cost kills margin at every viable price → that is a valid finding; report it
  as kill evidence for `product_research`, with the alternative-supplier check attached.
- Price/freight changed between capture and verdict → re-verify; stale quote = gap.

## Deployment note

Portable `SKILL.md` (frontmatter: `name` + `description` only, per scout §§06a/06b).
Deploy to `.claude/skills/supplier-quote-verification/`,
`.agents/skills/supplier-quote-verification/`, `.grok/skills/supplier-quote-verification/`.
Invocation syntax and supplier API details are scout-reported 2026-12-29 —
**[UNVERIFIED]** at time of use; check CJ/supplier docs and MarketOS
`backend/validation/suppliers.py` state before relying on any field or endpoint.
