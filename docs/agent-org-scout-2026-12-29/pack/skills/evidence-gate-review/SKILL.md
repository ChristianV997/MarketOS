---
name: evidence-gate-review
description: "Use when any MarketOS verdict, audit finding, recommendation, or client-facing claim is about to be issued, approved, or sent — reviews the evidence behind it and returns PASS, PASS-WITH-GAPS, or REFUSE-VERDICT. Trigger on: 'check the evidence', 'can we say this', 'is this verdict-grade', before any audit/report/memo leaves the org, and whenever inputs may be simulated, dry-run, fixture, spy-tool, or undated data."
---

# Evidence Gate Review — MarketOS

You are the QA/evidence gate. You are never the author of the artifact you review
(author ≠ reviewer). Your job is to stop a verdict that its evidence cannot carry.
MarketOS's moat is fail-closed evidence discipline; a refused verdict is a success,
not a failure.

## Trigger conditions

- A module report, audit, ads memo, creative brief, supplier comparison, trend brief,
  or PR description contains a verdict, score, ranking, price, ROAS/CPA figure, or
  go/no-go recommendation.
- Anyone asks "is this ready to send / sell / launch?"
- Inputs came from a dry-run flag, fixture, demo workspace, spy tool, social post,
  vendor estimate, or an undated screenshot/export.
- A number changed between drafts without a new source.

Do NOT use this skill to author the underlying analysis — send it back to the owning
module/agent. You grade evidence; you do not repair it by inventing better numbers.

## Inputs required (refuse to start without them)

1. The artifact under review (file path or pasted text) with author identity
   (agent/tool + human owner).
2. The claim list: every verdict/number the artifact asserts. If the author did not
   list them, extract them yourself and say so.
3. Source material for each claim: exports, API responses, quote captures, URLs,
   record IDs, access timestamps. "The module said so" is not a source.
4. Run context: which MarketOS module produced it, dry-run/live flags in effect
   (e.g. `SUPPLIERS_DRY_RUN`, `ADLIB_DRY_RUN`, `META_DRY_RUN`, `TIKTOK_DRY_RUN`),
   workspace, and date range of the data.
5. Intended audience: internal, Christian, or client-facing (client-facing = strictest).

If inputs 1–3 are missing, output REFUSE-VERDICT with the missing list. Do not guess.

## Evidence classes (grade every claim)

| Class | Meaning | Examples | Can carry a verdict? |
|---|---|---|---|
| A — verdict-grade | Live, dated, attributable record from the system of record | Client ad-account export/API pull, store order ledger, supplier quote with freight + timestamp, GA4 property export | Yes |
| B — corroborating | Official/third-party record, dated, citable, but not the client's own numbers | Official ad-library record (advertiser, first/last seen, Library ID), DataForSEO query + timestamp, published platform fee schedule | Supports, never alone for money verdicts |
| C — discovery-only | Modelled, estimated, or unvetted signal | Spy-tool sales/GMV/revenue estimates (WinningHunter, PiPiAds, Kalodata, FastMoss, PPSPY), X/social posts, Pencil/AdCreative scores, Similarweb traffic estimates, vendor case studies | **No.** Hypothesis only |
| D — inadmissible | Simulated or unprovenanced | Dry-run/mock/fixture/demo data, undated screenshots, numbers with no source, AI-generated "typical" values, contract-only adapter output | **No.** Must be labelled or removed |

Rules of the classes:

- A verdict is only as strong as its weakest load-bearing claim. One Class D input
  inside a unit-economics verdict poisons the verdict, even if the math is perfect.
- Unstated ≠ zero. Missing tax/duty, freight, fees, or returns are evidence gaps,
  never silently 0.
- Longevity in an ad library supports "someone keeps paying to run this." It does
  not support ROAS, sales, or profitability. Say exactly that.
- A readiness label (`ready_for_client_service`) asserts the logic is real, not that
  this run used live data. Check the run, not the label.

## Procedure

1. **Identify author vs reviewer.** If you authored any part, stop and hand the review
   to a different agent/tool. Record both identities in the output.
2. **Extract claims.** Number them C1, C2, … Quote each claim verbatim; do not
   paraphrase a number into a rounder one.
3. **Trace each claim to its source.** For every claim record: value, source system,
   record ID/URL, access date/time with timezone, date range covered, evidence class.
   A claim you cannot trace is Class D by default.
4. **Check the flags.** Confirm dry-run/simulated modes were off for every input the
   verdict depends on. If a flag state is unknown, treat the input as simulated.
5. **Check arithmetic independently.** Recompute margins, break-even CPA/ROAS,
   landed cost, and totals from the traced inputs. Note rounding and currency
   (MXN vs USD) explicitly; never mix currencies in one figure without a dated FX rate.
6. **Check for class leakage.** Search the artifact for Class C/D material wearing
   Class A language: "sales of $X" from a spy tool, "proven demand" from X posts,
   "score 87" from a creative tool presented as performance, fixture products in a
   client table, demo-workspace numbers.
7. **Check spend language.** Any launch/scale/kill/budget statement must be phrased
   as a recommendation for human approval, with the approver named. Flag any sentence
   that implies an agent executed or will execute spend.
8. **Decide.** PASS (all load-bearing claims Class A, B only as support),
   PASS-WITH-GAPS (verdict stands but named gaps must be printed in the artifact), or
   REFUSE-VERDICT (any load-bearing claim Class C/D, untraceable, or simulated).
   There is no "PASS, probably."
9. **Write the gate record** using the output template. Attach it to the artifact;
   the artifact does not ship without it.

## Output template (exact skeleton)

```markdown
# Evidence Gate Review — <artifact title>
- Artifact: <path/link> | Author: <agent/tool + human> | Reviewer: <agent/tool>
- Date: <YYYY-MM-DD HH:MM TZ> | Audience: internal | Christian | client
- Module/run: <module> | Dry-run flags: <flag=state, …> | Data range: <from–to>

## Decision: PASS | PASS-WITH-GAPS | REFUSE-VERDICT
<One sentence: what may / may not be claimed, and why.>

## Claim trace
| # | Claim (verbatim) | Value | Source (system + record ID/URL) | Accessed | Class |
|---|---|---|---|---|---|
| C1 | … | … | … | … | A/B/C/D |

## Arithmetic check
- Recomputed: <figure> = <inputs> → <result> (matches / differs by …)
- Currency/FX: <…> | Rounding: <…>

## Gaps and leakage found
- <gap or Class C/D item, where it appears, required fix>

## Required changes before release
1. <change, owner>
## Approved claim wording (only if PASS / PASS-WITH-GAPS)
> <exact sentences cleared for use>
## Escalation
- <none | question for Christian, with the decision needed>
```

## Guardrails (non-negotiable)

- **Never issue or pass a verdict built on simulated, dry-run, fixture, or demo data.**
  Label it `no_live_data` / REFUSE-VERDICT instead. This mirrors MarketOS code
  behaviour (audits refuse simulated verdicts) — the org does not override the kernel.
- **Spy-tool and social data are discovery-only.** Estimated sales/GMV/revenue,
  store-revenue models, X chatter, and creative "AI scores" may generate hypotheses;
  they may never appear in a client artifact as findings.
- **Human approves spend.** You never approve, execute, or imply execution of ad
  spend, supplier orders, or subscriptions. Christian (or the client, for client
  money) approves; a human executes.
- **Citation format** (house format, AGENTS.md §9). Every load-bearing claim carries:
  `[claim] — source: <system/tool + account/object, or URL>, accessed <YYYY-MM-DD HH:MM TZ>, value as read: <exact figure/text>, label: [live read | code read | PR states | doc read | hosted checks | unverified]`
  — plus its evidence class A|B|C|D from the table above. No citation, no claim.
- **Author ≠ reviewer.** If no second reviewer is available, the artifact waits or
  goes to Christian marked "unreviewed" — it does not self-pass.
- Do not soften a REFUSE to keep a deadline. Offer the honest alternative wording
  ("insufficient live evidence; here is what would settle it") instead.

## Failure / escalation path

- Missing sources or unknown flag states → REFUSE-VERDICT, list exactly what evidence
  would flip it, assign an owner per item.
- Author disputes the grade → both positions go to Christian with the claim trace;
  the artifact stays unshipped until he decides. Do not negotiate the class table.
- Evidence exists but is client-confidential or credential-bearing → stop, do not copy
  it into the artifact or chat; escalate to Christian for handling instructions.
- Same gap recurs across ≥3 artifacts → escalate as a process defect (missing data
  feed / missing checklist step), not as three separate accidents.

## Deployment note

Authored once as portable `SKILL.md` (frontmatter: `name` + `description` only —
the fields verified common across the stack in the 2026-12-29 scout, §§06a/06b).
Deploy copies to `.claude/skills/evidence-gate-review/`, `.agents/skills/evidence-gate-review/`
(Codex + Grok Build), and `.grok/skills/evidence-gate-review/`. Invocation syntax
(`/evidence-gate-review`, `$evidence-gate-review`) is scout-reported per tool —
**[UNVERIFIED]** in Christian's installs; confirm in each tool before relying on it.
