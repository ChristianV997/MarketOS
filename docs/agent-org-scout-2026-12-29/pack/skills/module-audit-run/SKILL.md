---
name: module-audit-run
description: "Use when running one of the 8 MarketOS service modules for a client audit, validation sprint, or internal pilot — product research, unit economics, ecommerce operator, creative growth, customer intelligence, sales automation, digital products, or profit stack advisor. Trigger on: 'run the audit', 'run product research / unit economics / …', 'pilot audit', 'module run', or when assembling a paid audit deliverable from module outputs."
---

# Module Audit Run — MarketOS

Run one module (or a defined chain) so its output can survive the evidence gate.
The module's logic is real; your job is to feed it live inputs, record provenance,
and refuse to dress simulated output as a client verdict.

## Trigger conditions

- Christian or the coordinator assigns a module run for a named client/pilot/product.
- A paid audit (7,500–25,000 MXN) or validation sprint (25,000–75,000 MXN) needs
  module outputs assembled.
- A module is being rehearsed internally (dry-run allowed, but labelled rehearsal).

## The 8 modules and what each may claim

| Module | Produces | Sellable status | Verdict depends on |
|---|---|---|---|
| `product_research` | Demand, saturation, supplier, landed cost, pricing, provenance table | Client service; drops to `no_live_data` on simulated inputs | Live supplier quote + citable demand evidence |
| `unit_economics` | Margin, break-even CAC/ROAS, scenarios, verdict | Client service (pure math) | Real cost inputs — math is never the gap, inputs are |
| `ecommerce_operator` | Launch guard, contribution-profit reconciliation, kill/scale decisions | Readiness yes; contribution/decision need live data | Real spend + order numbers, not platform self-report alone |
| `creative_growth` | Angles, hook×angle matrix, UGC briefs, calendar gaps, fatigue, next batch | Client service (briefs, not assets) | Verified product truth + claims list; fatigue needs live performance |
| `customer_intelligence` | ICP, segments, lead/publicity strategy, vertical playbooks | Client service | Client's real customer/review data; offline priors are priors, not findings |
| `sales_automation` | Lead qualification, FAQ drafts, handoff scoring, follow-ups | **Internal use only — simulation-only qualification; not sellable** | Human-review drafts only; never autonomous messaging |
| `digital_products` | Offer/funnel/content plan, labelled validation estimate | Client service | Estimate stays labelled a model, never a forecast of revenue |
| `profit_stack_advisor` | Cheapest-sufficient stack recommendation, cost-governance rules | Client service | Current provider pricing — verify freshness before quoting |

Consulting chain (when engaged): signed-in operator → verified workspace → stored
evidence → opportunity review → supplier economics → client-safe view → proposal draft
(`requires_review`). Evidence arrives by import; there is no approved live research
collection transport — do not imply otherwise to a client.

## Inputs required (before running)

1. Engagement brief: client/pilot name, product or business, market/country, currency,
   deliverable promised, deadline, price agreed (Christian sets price — never invent it).
2. Workspace identity: which MarketOS workspace, and confirmation inputs belong to it
   (never mix two clients' data in one run).
3. Live inputs per module (see table): supplier quotes, ad-account exports, store
   orders, review exports, current stack + bills. List what the client supplied vs
   what you must gather.
4. Flag states: every relevant dry-run flag (`SUPPLIERS_DRY_RUN`, `ADLIB_DRY_RUN`,
   `META_DRY_RUN`, `TIKTOK_DRY_RUN`, orders dry-run) recorded before the run.
5. Claims/constraints from the client: forbidden claims, margin floor, budget ceiling,
   brand rules. Unknown = ask, do not assume.

If live inputs for a verdict-bearing module are absent, you may still run in
rehearsal mode — output stamped `REHEARSAL — simulated inputs, no verdict`.

## Procedure

1. **Scope the run.** Name module(s), the exact question the run must answer, and the
   verdict the client is paying for. One run, one question; chain modules explicitly
   (typical audit chain: `product_research` → `unit_economics` → `creative_growth`,
   with `profit_stack_advisor` alongside).
2. **Inventory inputs and grade them** A/B/C/D per `evidence-gate-review`. Spy-tool
   figures and social signals go in a separate "discovery" pile — they may choose
   what to investigate, never what to conclude.
3. **Verify flag states.** Confirm dry-run is off for every feed the verdict needs.
   Google keyword demand and Meta Ad Library are contract/fixture-only in MarketOS —
   their output is Class D until a live transport exists; plan evidence accordingly
   (official ad-library records gathered manually, DataForSEO queries, client exports).
4. **Run the module** via its CLI/API surface. Record: command/route used, timestamp,
   workspace, input file hashes or record IDs, module version/commit if known.
   Do not hand-edit module output numbers; if output is wrong, fix inputs and re-run.
5. **Read the output like a reviewer.** Check: verdict present or correctly withheld?
   Provenance table complete? Simulated inputs labelled? Unstated tax/duty/freight
   shown as gaps, not zeros? Readiness label not oversold as client proof?
6. **Cross-check the money.** Recompute landed cost, margin, break-even CPA/ROAS from
   traced inputs. Confirm currency and FX date. Confirm any budget figure respects
   the profit cap logic (`max($10, 15% of realised net profit)` for MarketOS's own
   dropship trials; client budgets are the client's, approved by the client).
7. **Assemble the run record** (template below) and hand artifact + record to a
   different agent for `evidence-gate-review`. Author ≠ reviewer, always.
8. **Log time and cost.** Agent wall-clock, Christian's minutes needed, any paid data
   calls (e.g. DataForSEO tasks) — audits must know their own unit economics.

## Output template (exact skeleton)

```markdown
# Module Audit Run — <client/pilot> — <module(s)>
- Date: <YYYY-MM-DD HH:MM TZ> | Operator agent: <tool/agent> | Workspace: <id/name>
- Engagement: audit | sprint | internal rehearsal | Price (set by Christian): <MXN>
- Question this run answers: <one sentence>
- Mode: LIVE inputs | REHEARSAL (simulated — no verdict)
- Dry-run flags: <flag=state, …>

## Inputs used
| # | Input | Source (system + record ID/URL) | Accessed | Class |
|---|---|---|---|---|
| I1 | … | … | … | A/B/C/D |

## Discovery-only signals consulted (not evidence)
- <spy/social/score signal, what hypothesis it generated>

## Module output
- Artifact: <path to module report>
- Verdict issued by module: <verbatim> | withheld: <reason>
- Key figures: <landed cost / margin / break-even CPA / break-even ROAS, with currency>

## Gaps
- <missing live input, owner, what it blocks>

## Hand-off
- Evidence gate reviewer: <agent/tool, ≠ author>
- Christian decision needed: <verdict approval / price / spend / none>
- Run cost: <agent time, data-call cost, Christian minutes>
```

## Guardrails (non-negotiable)

- **Never present simulated, dry-run, fixture, or demo output as a client verdict.**
  If inputs are simulated, the deliverable says `no_live_data` and lists what live
  evidence would settle it. This is MarketOS's core promise; breaking it once
  destroys the audit product.
- **Spy data is discovery-only.** WinningHunter/PiPiAds/Kalodata/FastMoss/PPSPY
  sales/GMV/revenue estimates never enter findings, tables of record, or pricing.
  (Kalodata additionally reportedly forbids feeding data to AI — do not ingest it
  into agent workflows until cleared.)
- **Human approves spend.** A module run never launches ads, places supplier orders,
  or buys tools/data beyond a pre-approved cap. Recommendations go to Christian
  (or the client) for approval; a human executes. Live spend in MarketOS is
  disabled by construction (`live_action_approved()` hard-returns False) — do not
  route around it via external tools.
- **Citation format** (house format, AGENTS.md §9):
  `[claim] — source: <system/tool + account/object, or URL>, accessed <YYYY-MM-DD HH:MM TZ>, value as read: <exact figure/text>, label: [live read | code read | PR states | doc read | hosted checks | unverified]`
  for every load-bearing figure in anything client-facing.
- `sales_automation` output is internal-only and simulation-labelled; never sell it,
  never send its messages autonomously — human-review drafts only.
- Client data stays in the client's workspace. No client credentials in agent configs,
  prompts, or run records; partner/operator access only.
- Do not oversell contract-only surfaces (Google keyword, Ad Library transport,
  undeployed identity) as working integrations in any client conversation.

## Failure / escalation path

- Live inputs missing at deadline → deliver the honest partial: findings that are
  Class A, explicit gap list, and the evidence plan to close them. Escalate to
  Christian before promising the client a date for the remainder.
- Module withholds verdict (`no_live_data`) → that is the correct outcome; escalate
  the input gap, not the module. Never override by hand-writing a verdict.
- Inputs contradict each other (supplier quote vs store cost, platform ROAS vs ledger)
  → stop, present both with citations, escalate; contribution/ledger truth wins over
  platform self-report once Christian confirms.
- Run would require client credentials, a new paid tool, or spend → stop and escalate
  with cost; Christian approves purchases and access.

## Deployment note

Portable `SKILL.md` (frontmatter: `name` + `description`, the verified common fields
per scout §§06a/06b). Deploy copies to `.claude/skills/module-audit-run/`,
`.agents/skills/module-audit-run/`, `.grok/skills/module-audit-run/`. Invocation
syntax per tool (`/module-audit-run`, `$module-audit-run`) is scout-reported —
**[UNVERIFIED]** in Christian's installs. Module CLI/API command syntax is likewise
**[UNVERIFIED]** here: read the repo's `docs/SERVICE_MODULES.md` at run time rather
than trusting remembered commands.
