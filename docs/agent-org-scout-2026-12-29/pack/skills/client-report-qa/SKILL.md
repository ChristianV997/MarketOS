---
name: client-report-qa
description: "Use before any MarketOS audit, sprint, proposal, or retainer report is sent to a client — final QA on numbers, claims, language, confidentiality, and overselling. Trigger on: 'QA this report', 'ready to send to the client', 'proposal check', 'client-safe', or when a module report is being turned into a client deliverable."
---

# Client Report QA — MarketOS

The last gate before a client reads it. Module logic and evidence review already
happened upstream; this skill checks that the *document* is true, traceable,
confidentiality-clean, and sells only what MarketOS can actually do. Author ≠
reviewer: if you wrote the report, someone else QAs it.

## Trigger conditions

- Audit/sprint/retainer report, proposal draft, or client-safe view is about to be sent.
- A proposal is being approved/exported (export must be screened before it leaves).
- Numbers were copied from module output into slides, PDF, or email by hand.
- Report language switches (es-MX client, English working draft) — QA the sent version.

## Inputs required

1. Final artefact exactly as the client will receive it (file/link), plus author identity.
2. Evidence pack behind it: module run records, claim traces, gate review decision
   (`evidence-gate-review` output). No gate record = QA fails at step 1.
3. Engagement terms: what was promised, price (set by Christian), currency, dates,
   client/workspace identity.
4. Client constraints: forbidden claims, confidential items, language, named approver
   for spend recommendations.

## Procedure

1. **Gate check.** Confirm evidence-gate decision is PASS or PASS-WITH-GAPS and that
   every required change/gap disclosure actually appears in this document. REFUSE or
   missing record → stop, return to author.
2. **Number trace.** Every figure in the report (price, landed cost, margin, CPA/ROAS,
   budget, fee, market size) traces to a cited source in the evidence pack, copied
   exactly — no rounding drift, no currency mixing without dated FX, totals recomputed.
   A number that appears only in the report is a defect.
3. **Verdict fidelity.** The report's verdict matches the module/gate verdict verbatim
   in strength: `no_live_data` did not become "promising", scenario did not become
   forecast, discovery signal did not become finding. Check headline, summary, and
   tables separately — softening usually hides in the summary.
4. **Simulated/spy leakage sweep.** Search for: fixture/demo product names, dry-run
   figures, spy-tool sales/GMV/revenue estimates, X/social claims, creative AI scores,
   vendor case-study numbers presented as expected results. Each must be removed or
   explicitly labelled discovery-only/hypothesis — in client reports, removal is default.
5. **Oversell sweep.** Nothing presents contract-only or undeployed surfaces as working:
   Google keyword transport, Meta Ad Library transport, identity deployment, Render
   deploy, `sales_automation` as sellable/autonomous, autonomous ad execution.
   Readiness labels (`ready_for_client_service`) are never quoted to clients as proof.
   Live-spend language is proposal-only: Christian/client approves, human executes.
6. **Confidentiality + export screening.** No secrets, credentials, account IDs with
   write access, other clients'/workspaces' names, IDs, or data, internal agent/tool
   chatter, or personal data beyond the engagement. Proposal exports screened for
   secrets + other-workspace IDs + personal data before leaving.
7. **Claims + compliance read.** No invented sales/reviews/discounts/specs/shipping
   promises; health/earnings/before-after claims substantiated or removed; AI-generated
   creative disclosed where shown; price/fee figures for recommended tools re-verified
   as current or marked `[unverified]` with date.
8. **Coherence read.** Dates, date ranges, timezones, client/product names, and
   currency consistent throughout; recommendations each name owner, cost, and approval
   needed; next steps match the offer sold (audit → sprint → retainer) without
   promising the next phase's results.
9. **Issue QA record** (template below). Fixes go back to the author; QA re-checks
   changed pages/figures only, then signs.

## Output template (exact skeleton)

```markdown
# Client Report QA — <client> — <report title>
- Artefact: <path/link, version/date> | Author: <agent/human> | QA reviewer: <≠ author>
- Date: <YYYY-MM-DD HH:MM TZ> | Language of sent version: <es-MX/en>
- Evidence gate decision on file: PASS | PASS-WITH-GAPS | MISSING/REFUSE

## QA decision: SEND | FIX-THEN-SEND | DO-NOT-SEND
<One sentence: deciding factor. Christian approves verdict + price before sending.>

## Number trace
| Figure in report | Value | Traced to (source + accessed) | Match |
|---|---|---|---|
| … | … | … | exact / drift: … |

## Sweeps
- Verdict fidelity: <pass / softening found at …>
- Simulated/spy leakage: <none / items + page>
- Oversell (contract-only, sales_automation, autonomous spend): <none / items>
- Confidentiality/export screening: <clean / items removed>
- Claims/disclosure: <pass / items>

## Required fixes (author)
1. <fix, location>
## Approved to send when
- [ ] Fixes verified  - [ ] Christian approved verdict + price  - [ ] Correct client/workspace
```

## Guardrails (non-negotiable)

- **Never send a verdict built on simulated data**, however the client pressures for
  a clear answer. "Insufficient live evidence, here is the plan to get it" is a
  deliverable; a fabricated verdict is a liability.
- **Spy data stays out of client findings.** Discovery-only signals may appear only
  labelled as hypotheses to test, never as market/sales facts.
- **Human approves spend and price.** Report recommends; Christian approves verdict
  and price; client approves their spend; a human executes. No sentence implies an
  agent already launched, ordered, or charged anything.
- **Citation format** in the evidence pack (client version may use footnotes, but the
  pack must carry): `[claim] — source: <system/tool + account/object, or URL>, accessed <YYYY-MM-DD HH:MM TZ>, value as read: <exact figure/text>, label: [live read | code read | PR states | doc read | hosted checks | unverified]`.
- Author ≠ QA reviewer. No self-sign-off under deadline pressure; an unreviewed
  report goes to Christian marked unreviewed, or it waits.

## Failure / escalation path

- Gate record missing/REFUSE → DO-NOT-SEND, escalate to author + Christian with the
  missing evidence list; do not QA around it.
- Confidentiality hit (other workspace, secret, credential) → DO-NOT-SEND, quarantine
  the artefact, escalate to Christian immediately; if it was already sent, say so
  plainly with timestamp and recipients.
- Client deadline vs fix list conflict → escalate the trade-off to Christian with
  options (send honest partial, delay, narrow scope); QA does not silently drop checks.
- Recurring defect class (same leakage ≥3 reports) → escalate as process defect with
  the template/checklist change proposed.

## Deployment note

Portable `SKILL.md` (frontmatter: `name` + `description` only, per scout §§06a/06b).
Deploy to `.claude/skills/client-report-qa/`, `.agents/skills/client-report-qa/`,
`.grok/skills/client-report-qa/`. Invocation syntax per tool is scout-reported —
**[UNVERIFIED]** in Christian's installs.
