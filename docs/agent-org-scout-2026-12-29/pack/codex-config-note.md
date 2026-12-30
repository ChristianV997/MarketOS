<!-- DRAFT / CONFIG NOTE for Codex in MarketOS. Local pack 2026-12-29, per scout 06a. Nothing here is committed; config snippets are templates to adapt and verify against Christian's installed CLI version. -->

# Codex configuration note — MarketOS

Codex lives inside ChatGPT plans (CLI, IDE extension, desktop app, cloud/web/iOS, GitHub review, Slack). Likely tier: ChatGPT Plus $20/mo ≈ 398–399 MXN [arithmetic inference, UNVERIFIED against Christian's account]. Binding constraint: Plus allowance is small (5-hour + weekly caps) and since Dec 2026 is **shared with ChatGPT** — heavy chat reasoning/image use eats coding capacity. Use the fast/bulk model (Luna-class) for extraction/classification/repeatable transforms (~20× allowance stretch vs flagship at scout time), everyday model (Sol-class) as default, flagship (Astra-class) only for cross-service tracing. Model names churn and retire (GPT-5.5/5.6 removals Oct–Dec 2026) — pin CLI versions in scripts, expect saved configs/scheduled tasks to break on retirements, and re-verify model IDs at use time; do not hard-code scout-time names into repo automation.

## Instruction + skill + MCP conventions (scout 06a, official docs)

| Mechanism | Path | Notes |
|---|---|---|
| Instructions | `AGENTS.md`: global `~/.codex/AGENTS.md`, repo root, nested subdirectories — closer file wins | Root `AGENTS.md` is the MarketOS constitution. Nested `AGENTS.md` only for module-local facts (commands, boundaries), never to relax a root rule. `/init` scaffolds — do not let it overwrite the constitution |
| Review guidance | `code_review.md` referenced from `AGENTS.md` | One review checklist shared by `@Codex` review and `/review` [create in repo; not in this pack] |
| Skills | Repo `.agents/skills/`, global `~/.agents/skills`; folder + `SKILL.md` (name+description frontmatter), optional `scripts/`, `references/`, `assets/` | Same bundles as `.claude/skills/` + `.grok/skills/`. Explicit `$skill-name` or implicit by description. Plugins are the installable distribution unit |
| MCP | `~/.codex/config.toml` (personal) or `.codex/config.toml` (repo); `codex mcp add`, `/mcp`, `/mcp login <name>`; STDIO + Streamable HTTP/OAuth | Every server adds context and consumes allowance — enable per role, disable unused. Read-only tokens; **no ad/supplier/payment tokens** |
| Subagents | First-class; custom agents with own role/tools/MCP; `/subagents` | Native mechanism for one-agent-per-module inside Codex. Role prompts originate in `ROLES.md` |
| Slash commands | `/plan`, `/review`, `/init`, `/model`, `/permissions`, `/approve`, `/agents`, `/subagents`, `/skills`, `/mcp`, `/status`, `/compact`, `/resume`, `/fork`, `/persistent` | `/status` shows usage — the honest basis for upgrade decisions. Persistent/Ultra/Fast modes burn allowance fast; use deliberately |
| Scheduled tasks | ChatGPT desktop app (project + prompt + cadence, local or worktree); CLI has no scheduler — external cron + `codex exec` | Local tasks need machine on/awake [secondary]. Start read-only/reporting (summaries, drift checks); no auto-fix-to-main |
| Memories | Local cross-session context | Convenience, never evidence |

Codex-as-MCP-server was removed 2026-09-05 — do not design around it. API-key sessions lose cloud/GitHub review/Slack and are a separate pay-as-you-go bill; CI automation via API key is a cost decision for Christian, not a default.

## Sandbox / approvals — the fail-closed settings

Two knobs: **approval policy** (`on-request` default, `never`, granular) and **sandbox mode** (read-only → workspace-write → broader). This is the strongest permission story in the stack; configure it like it matters:

- Research/audit agents: **read-only sandbox**, approvals on-request.
- Implementers: **workspace-write**, approvals on-request, one worktree per task (`agent/codex/<module>/<slug>`).
- **Never** `never`/full-access for anything touching spend, supplier orders, ad accounts, client data, or the risk gate.
- Check `/permissions` before assuming a human gate: CLI 0.180.0 reportedly made automatic approval review default for eligible workspace-write sessions [secondary — verify in Christian's install]. Auto-review is not Christian.
- Network off locally by default [secondary — re-verify in config]. Sandbox ≠ spend control: tokens decide that, and spend tokens are not in agent configs at all (constitution §2.7).

Template shape for repo `.codex/config.toml` — **adapt keys to the installed CLI's documented schema before committing; do not commit unverified keys**:

```toml
# MarketOS repo Codex config — template only, verify schema + model IDs at commit time.
# approval_policy = "on-request"        # never "never" in this repo
# sandbox_mode = "workspace-write"      # read-only for research tasks
# model = "<everyday model id>"         # flagship only by explicit task choice
# [mcp_servers.<name>]                  # read-only servers only, pinned versions,
# ...                                   # mirrored from the documented server list
```

## GitHub workflow role

Codex cloud task → branch/PR; automatic PR reviews or `@Codex` on PR (Plus+); `/review` locally vs base branch/uncommitted/commit. In the org loop Codex is **delegated implementer + cross-reviewer**: it authors well-scoped tickets end-to-end (sandbox/cloud → diff → PR with test evidence) and reviews Claude/Cursor-authored PRs. It never solely reviews its own PR and never merges. Christian approves verdicts/prices/spend and merges.

Collision rules: one branch + one worktree per task; draft PR early with scope/files; rebase on merged `main`, never silently stack on another agent's unmerged branch; module ownership per `ROLES.md`; cross-module change = plan first + Christian's OK.

## Cost discipline

Credits beyond allowance and Fast/Ultrafast multipliers are metered extras — buy deliberately, no auto-top-up [auto-purchase behaviour UNVERIFIED]. If Plus caps repeatedly block paid delivery, compare Pro ($100 ≈ 1,990 MXN) vs Cursor/Grok Premium on measured `/status` limit-hits over 2–4 weeks, not vibes. Keep heavy ChatGPT reasoning out of the shared allowance during delivery weeks.
