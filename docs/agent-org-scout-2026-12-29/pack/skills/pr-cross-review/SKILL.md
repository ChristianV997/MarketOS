---
name: pr-cross-review
description: "Use when reviewing a MarketOS pull request written by a different agent/tool — Claude-authored reviewed by Codex/Bugbot, Codex-authored by Claude, Cursor/Grok Build-authored by either. Trigger on: 'review this PR', 'cross-review', before Christian merges, or when a PR touches the risk gate, spend paths, identity/workspace, evidence refusal, adapters, or dependencies/licences."
---

# PR Cross-Review — MarketOS

Author ≠ reviewer is law. The tool that wrote a change is never its sole reviewer;
review bots are advisory evidence, CI + Christian are the gate, and Christian merges.
Merge velocity has left defects before — this review exists to catch the ones that
spend money, leak data, or launder simulated verdicts.

## Trigger conditions

- A PR is opened (draft or ready) by another agent/tool or by Christian.
- A PR touches: `backend/risk/` (gate, profit cap, kill switch, spend lock),
  `backend/dropship/` launch policy, identity/workspace binding, evidence/verdict
  logic, supplier-order paths, dry-run defaults, adapters with write capability,
  dependencies, or licence-relevant code.
- Christian asks "is this safe to merge?"

If you authored any commit in the PR, you are not the reviewer. Hand it to another
tool/agent and say so. Self-review comments are allowed as author notes, never as
the cross-review.

## Inputs required

1. PR number/link, branch name (`agent/<tool>/<module>/<slug>` expected), author
   tool + model (provenance), scope statement, files touched.
2. Diff vs `main`, plus linked plan if cross-module / risk / identity / spend.
3. Hosted CI check results (CodeQL, Semgrep, test, build, container-smoke,
   stack-boot, dependency-audit as applicable) — read the checks, not the PR body's
   claim about them. PR-body test counts are claims, not proof.
4. Author's statement: tests run with results, or "not run" and why; what remains
   unverified; licence/ToS check for anything added.
5. Baseline: what `main` does today in the touched area (read the code, not memory).

Missing provenance or test statement = request changes before deep review.

## Procedure

1. **Scope check.** Diff matches the stated scope? One concern per PR? Drive-by
   refactors, dependency bumps, or formatting churn hiding a behaviour change?
   Cross-module/risk/identity/spend change without a pre-approved plan → block.
2. **Spend-safety check (stop-the-line).** Does anything weaken: `live_action_approved()`
   refusal, profit cap `max($10, 15% of realised net profit)`, committed-budget
   counting, one-trial-at-a-time, kill switch, ask-before-launch/scale/kill,
   cross-process spend lock, drawdown stop, dry-run defaults? Any flag combination
   that can re-send a real supplier order or double-spend? Quoting must stay ≠ ordering.
   A weakening without Christian's explicit pre-approval = BLOCK, escalate.
3. **Evidence-discipline check.** Simulated/fixture/undated data still labelled and
   verdict-refused? No silent demo-fixture fallback, no placeholder IDs/fake data in
   shipped paths, no invented claims in generated listings/ads, unstated tax/duty
   treated as gap not zero, mock data cannot pass as real?
4. **Identity/workspace check.** Routes still gated and bound to the verified
   workspace; no workspace selection by request body; no cross-workspace leak
   (including WebSocket/session state); unconfigured identity still fails closed
   (503), never falls open for a demo.
5. **Commerce correctness.** Paid-only supplier orders, webhook accepted once,
   multi-item/refund/cancel handling, tax not counted as profit, spend counted once.
   Idempotency on retries/restarts mid-launch or mid-order?
6. **Secrets + data check.** No keys/tokens/client credentials/ad-account write IDs
   in code, configs (`.mcp.json`, skills), fixtures, or PR text. No other workspace's
   IDs or personal data in exports/fixtures. New MCP/tool config is read-only by
   default; no spend-capable tokens in agent configs.
7. **Licence/ToS check.** Every added dependency/dataset/snippet: licence identified,
   recorded (`THIRD_PARTY_NOTICES.md` / `docs/oss/LICENSE_MANIFEST.yml`), not
   AGPL/SSPL/ELv2/`ee/` vendored into MarketOS; ComfyUI GPL internal-only; model-weight
   licences checked separately. Repo has no LICENSE — PR must not add one or share
   code externally without Christian's pick.
8. **Contract-vs-transport honesty.** New adapter surface labelled correctly:
   real transport dry-run live-untested vs contract-only (Google keyword, Meta Ad
   Library) vs parked (Browser Use worker). Docs/UI must not present contract-only
   or undeployed surfaces as working integrations.
9. **Tests + CI.** Tests exist for changed behaviour or absence is justified; hosted
   checks actually green (a cancelled/neutral check — e.g. Codacy cancelled, Bugbot
   model-block, MCP auth failure — counts as **no check**, not a pass). Reproduce or
   spot-check the riskiest claim where feasible; state what you did not run.
10. **Write the review** (template below): verdict APPROVE (advisory — Christian
    merges), REQUEST-CHANGES, or BLOCK-ESCALATE, with findings ranked by severity
    and file/line references.

## Output template (exact skeleton)

```markdown
# PR Cross-Review — #<n> <title>
- Author: <tool + model> | Reviewer: <tool + model, ≠ author> | Date: <YYYY-MM-DD HH:MM TZ>
- Branch: <agent/tool/module/slug> | Scope as stated: <…> | Files touched: <n>
- Hosted checks read: <check: pass/fail/cancelled/neutral, …>
- Tests: author ran <…> | reviewer ran <…> | not run: <…>

## Verdict: APPROVE (advisory) | REQUEST-CHANGES | BLOCK — ESCALATE TO CHRISTIAN
<One paragraph: merge readiness and the deciding factor. Christian merges.>

## Stop-the-line findings (spend / evidence / data leak)
- <file:line — issue — required fix> | none found, checks performed: <…>

## Findings
| # | Severity | File:line | Issue | Required change |
|---|---|---|---|---|
| 1 | blocker/major/minor | … | … | … |

## Checks performed
- [ ] Scope  - [ ] Spend safety  - [ ] Evidence discipline  - [ ] Identity/workspace
- [ ] Commerce correctness  - [ ] Secrets/data  - [ ] Licence/ToS  - [ ] Transport honesty
- [ ] Tests/CI read from hosted checks, not PR body

## Unverified remainder
- <what this review could not settle read-only>
## Escalation
- <none | decision needed from Christian>
```

## Guardrails (non-negotiable)

- **Author ≠ reviewer; Christian merges.** No auto-merge, no auto-approve
  (disable PR Routing & Approval-type automation), no approving your own PR.
  A skipped/`neutral` review counts as no review.
- **Never approve a spend-gate weakening** — risk gate, profit cap, kill switch,
  spend lock, dry-run defaults, `live_action_approved()` — without Christian's
  explicit, named pre-approval quoted in the PR. "Refactor" is not approval.
- **No verdict on simulated evidence in PRs either:** test counts, "works live",
  and integration claims need hosted checks or cited live reads, labelled
  `[live read | code read | PR states | doc read | hosted checks | unverified]`.
- **Spy/social/vendor claims** in PR descriptions are discovery-only signals, not
  justification for merging spend-adjacent code. Human approves spend and Christian
  merges — a review never authorises either.
- **Citation format:** `[claim] — source: <system/tool + object, or URL>, accessed <YYYY-MM-DD HH:MM TZ>, value as read: <exact figure/text>, label: [live read | code read | PR states | doc read | hosted checks | unverified]`.
- Review the diff that exists, not the PR you wish existed. Do not push fix commits
  to another agent's branch without noting it — findings first, author fixes.

## Failure / escalation path

- Stop-the-line defect found (can spend, double-order, leak workspace, pass simulated
  as real) → BLOCK, escalate to Christian same day with file/line and blast radius;
  do not just request changes quietly.
- CI red/cancelled for reasons unclear → verdict is "not mergeable yet", name the
  check, assign owner; never wave through on PR-body claims.
- Licence/ToS ambiguous → BLOCK the added component, escalate with the licence text
  cited; the rest of the PR can proceed only if separable.
- Author disputes a blocker → both positions, with code citations, go to Christian;
  PR stays unmerged until he decides.

## Deployment note

Portable `SKILL.md` (frontmatter: `name` + `description` only, per scout §§06a/06b).
Deploy to `.claude/skills/pr-cross-review/`, `.agents/skills/pr-cross-review/`,
`.grok/skills/pr-cross-review/`. Review invocation syntax per tool (`/review`,
`@Codex`, Bugbot triggers) is scout-reported — **[UNVERIFIED]** in Christian's
installs; exact test/lint commands must be read from the repo config at review time,
never invented.
