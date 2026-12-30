# 06a — Christian's paid AI stack, part 1: OpenAI Codex and Cursor (now Grok Build)

**Access date for all web sources: 2026-12-29** (America/Mexico_City; some crawlers stamp 2026-12-30 UTC).
**Scope:** MarketOS (Python/FastAPI/React, `ChristianV997/MarketOS`), agents-as-organization, fail-closed evidence, human approves spend.
**Method:** Official docs first (OpenAI `learn.chatgpt.com`, SpaceXSI/Grok `docs.grok.com`), then dated secondary pricing/comparison pages where official pages omit dollar prices. Anything not found in a source below is marked **UNVERIFIED**. Christian's actual plan names were not provided to this scout — tier identification below is arithmetic inference, not account verification.

> **Headline changes since the names in the brief:** (1) Codex is no longer a separate product — it lives inside ChatGPT plans, current top model GPT-6.3 Astra (launched 2026-12-11 per secondary sources). (2) **Cursor was renamed Grok Build on 2026-11-30** after SpaceX's August 2026 acquisition, and new customers are sold "The X Subscription" (Plus $8 / Premium $30 / Super $100 / Ultra $200) since 2026-10-12; legacy Pro $20 / Pro+ $60 / Ultra $200 continue only for existing subscribers and switching is "optional and permanent" [official legacy-plans page]. Do not let Christian switch off a legacy Cursor Pro casually — see Cost.

---

## 1. OpenAI Codex

### 1.1 Products / surfaces (verified, official pricing + best-practices pages)

| Surface | What it is | Notes |
|---|---|---|
| Codex CLI | Terminal agent in local repo; open source (`openai/codex`, Apache-2.0 per secondary) | Scriptable via `codex exec`; `codex exec --cloud` for non-interactive cloud runs since CLI 0.175.0 (2026-12-09, secondary); legacy `codex cloud`/`codex apply` removed |
| IDE extension | Chat beside code, open files/selections as context | VS Code, Cursor/Grok Build, Windsurf; Xcode and JetBrains have own integrations (secondary) |
| ChatGPT desktop app | Codex mode in desktop app; visual diff review, worktrees, scheduled tasks, multiple chats | Shares `config.toml` with CLI + IDE extension (official) |
| Codex cloud / web / iOS | Remote workspace per task, keeps working while laptop sleeps; connect GitHub/GitLab, review diff, commit or open PR | Plus and above; **not** in Free/Go, and **not** available to API-key sessions (official) |
| ChatGPT integration | Same account/allowance; from Dec 2026 ChatGPT + Codex share one token-based allowance on Plus/Pro/Business (official pricing page describes shared allowance; exact rollout date per secondary: 2026-12-14) | Heavy ChatGPT reasoning/image use now eats coding capacity; Instant text replies don't count (official) |
| GitHub code review + Slack | Automatic PR reviews or reactive `@Codex` review; Slack integration | Plus+ cloud integrations (official). API-key sessions excluded |
| SDK / app server | Programmatic harness | Codex-as-MCP-server was **removed 2026-09-05** (official blog update) — don't design around it |

Latest CLI: 0.180.0 (2026-12-23, official changelog via search). Release cadence is weekly-ish; pin versions in scripts.

### 1.2 Models, modes, context (verified, official Models + Pricing pages)

| Model | Role per OpenAI | Availability / context |
|---|---|---|
| **GPT-6.3 Astra** | Hardest end-to-end work: trace bug across services, fix, test; coding + visual design + analysis; audio/video input | Plus/Pro/Business/Enterprise/Edu; on Plus reasoning = Light/Medium only (Pro adds higher). Context raisable to **872,000 tokens** via `model_context_window` in `config.toml` |
| **GPT-6.2 Sol** | Everyday coding, writing, multi-source work — recommended default for most tasks | Same plans; also 872k max context. Typical task 2–15 credits (official) |
| GPT-6.1 Terra | Fast/efficient writing, vision, computer use | Plus+ |
| GPT-6 Luna | Focused, repeatable, high-volume tasks (extraction, classification, focused coding); start at High effort | Only model on Free/Go (desktop app, rollout-gated); supports Max, not Ultra |
| GPT-6.1 Sol (additional) | Earlier Sol, 500,000-token default context | Still listed; GPT-5.6 Sol/Terra removed from picker 2026-12-02, GPT-5.5 retired for ChatGPT sign-in 2026-10-14 (API-key sessions unaffected) |

- **No third-party models in Codex** (no Claude/Gemini) — secondary, consistent with official model list.
- **Modes:** Plan mode (`/plan` or Shift+Tab — gather context, ask clarifying questions, plan before coding); reasoning efforts Light/Low → Medium → High → Extra High; **Max** = more reasoning time on one task; **Ultra** = subagents in parallel on parts of a task; **Persistent mode** (Astra, ∞ toggle / `/persistent`) = works through several stages alone, "can use substantially more tokens" (official). Fast mode = same model, faster tokens, 2–2.5× allowance; Ultrafast 6–8×, Pro $200 (Sol only) / Pro $500 (official speed page via search + secondary).
- **Subagents:** first-class; custom agents with different roles/tools/MCP; `/subagents` to switch threads; `codex exec --subagents/--no-subagents` (0.179.0, secondary). This is the native mechanism for "one agent per MarketOS module" inside Codex.
- Default context window for Astra/Sol when not raised: **UNVERIFIED** in pages read (only the 872k ceiling and GPT-6.1 Sol's 500k default are stated). Don't quote a default.

### 1.3 Skills, MCP, AGENTS.md, slash commands, automations (verified, official)

| Mechanism | Verified facts |
|---|---|
| `AGENTS.md` | Open-format "README for agents", auto-loaded before work. Layers: global `~/.codex/AGENTS.md`, repo root, nested subdirectories — closer file wins. `/init` scaffolds it. Keep small; cover layout, run/build/test/lint commands, PR expectations, do-not rules, definition of done. Reference a `code_review.md` from it for consistent review. Pair with pre-commit/linters/type-checkers — instructions alone don't enforce |
| Skills | Folder with required `SKILL.md` (name+description frontmatter) + optional `scripts/`, `references/`, `assets/`. Global `~/.agents/skills`, repo `.agents/skills`. Progressive disclosure: metadata first, body on selection. Explicit (`$skill-name` / `/skills` browser) or implicit by description match. `$skill-creator` scaffolds. **Plugins** are the installable distribution unit bundling skills+connectors |
| MCP | STDIO and Streamable HTTP with OAuth. `codex mcp add`, `/mcp` / `/mcp verbose` / `/mcp login <name>`. Config in `~/.codex/config.toml` (personal) or `.codex/config.toml` (repo). Warning (official): every MCP server adds context and consumes allowance — disable unused ones |
| Slash commands (CLI, official page via search) | `/plan`, `/review` (vs base branch / uncommitted / commit / custom), `/init`, `/model`, `/permissions`, `/approve` (retry auto-review denial), `/agents`, `/subagents`, `/skills`, `/mcp`, `/status` (usage/session; monthly spend since 0.179), `/compact`, `/resume`, `/fork`, `/experimental`, `/apps`, `/debug-config`, `/persistent`. Desktop app adds `/goal`, `/worktree`, `/local`, `/cloud` (secondary cheat-sheet — verify in-app) |
| Scheduled tasks / automations | In ChatGPT desktop app: Scheduled page → project + prompt + cadence + local vs dedicated Git worktree; prompt can invoke skills. Good for commit summaries, bug scans, CI-failure checks, release notes. Caveat (secondary): local-folder tasks need the machine on/awake with app running. CLI has no built-in scheduler — use external cron + `codex exec` (secondary) |
| Memories | Local context carried across sessions (official customization page); treat as convenience, not evidence |

### 1.4 Sandboxing / approvals (verified, official)

- OS-level sandboxing with two knobs: **approval policy** (when to ask: `on-request` default, `never`, or granular per-category) and **sandbox mode** (read-only → workspace-write → broader; what files/network are reachable). Secondary comparison states network is off locally by default — **treat as likely but re-verify in Christian's config**.
- Approvals reviewer: `user` (default) or `auto_review`; CLI 0.180.0 reportedly made automatic approval review the default for eligible workspace-write sessions (secondary review) — check `/permissions` before assuming a human gate. `/approve` retries a denied action; 0.179.0 requires separate approval before retrying a sandboxed command outside the sandbox.
- **MarketOS fit:** this is the strongest fail-closed story of the two tools — read-only sandbox for research/audit agents, workspace-write + on-request approvals for coders, never `never`/full-access for anything touching spend, supplier orders, or ad accounts. Sandbox ≠ spend control: a sandboxed agent with a Meta/Shopify MCP token can still spend; keep those tokens out of agent configs entirely (human executes spend changes, per org design).

### 1.5 Pricing (USD list, before tax; official page omits dollars — prices from dated secondary pages reading OpenAI's pages 2026-12-26/29)

| Plan | Price/mo | Codex included |
|---|---|---|
| Free | $0 | GPT-6 Luna, desktop app only, rollout-gated |
| Go | $8 | Same, lightweight |
| **Plus** | **$20** | Web, CLI, IDE, iOS, cloud, GitHub review, Slack; Astra/Sol/Luna; credits to extend |
| Pro | $100 / $200 / $500 | More weekly usage per tier, **no 5-hour limit**; Ultrafast from $200 |
| Business Standard | $25/seat ($20 annual, 2+ seats) | Same 5-hour estimates as Plus; admin/SSO/MFA, larger cloud VMs, no training by default |
| Business Premium | $125/seat ($100 annual) | More usage, weekly limit only |
| Enterprise/Edu | Quote / flexible credits | No fixed rate limits on flexible pricing |
| API key | Pay-as-you-go | CLI/SDK/IDE only, **no cloud/GitHub review/Slack**. Astra $8 in / $0.40 cached / $40 out per 1M tokens; GPT-6.2 Sol $2 / $0.10 / $10 (official pricing page) |

Plus/Standard-Business estimated local messages per 5 hours (official, estimates not caps; weekly limit also applies; cloud tasks may use more): Astra 18–150, GPT-6.2 Sol 17–180, GPT-6.1 Terra 35–285, Luna 350–3,000. Credits beyond allowance: Astra 200/10/1,000 and Sol 50/2.5/250 credits per 1M in/cached/out (official).

**Which tier is ~400–500 MXN?** At 19.8971 MXN/USD (2026-12-29 reference rate), $20 = **~398 MXN** → **ChatGPT Plus**, almost exactly (consistent with the 399 MXN Apple-billed ChatGPT Plus already in Christian's records). $25 Business-annual-equivalent = ~497 MXN is arithmetically possible but Business needs 2+ seats and is a workspace product — **UNVERIFIED and unlikely**. Pro $100 = ~1,990 MXN is out of the stated band. So: plan around Plus limits — a few focused sessions/week per OpenAI's own framing, 5-hour + weekly caps shared with ChatGPT. That is the binding constraint on Codex as an always-on org member; Luna for bulk/repeatable work stretches it ~20× vs Astra.

### 1.6 Strengths / weaknesses for MarketOS (secondary comparisons + official positioning; label: opinion-grade)

- **Strengths:** delegated-task workflow (describe outcome → sandbox/cloud → review diff/PR) fits PR-based merging Christian already does with Claude+Codex; cloud tasks + GitHub `@Codex`/automatic review; worktrees + subagents for parallel module work; strongest permission model; AGENTS.md/skills are open formats shared with Cursor (below); Astra positioned for cross-service bug tracing — directly relevant to MarketOS's service layer. One July 2026 study (data to Nov 2025, so pre-GPT-6) found 90.0% of Codex agent PRs merged vs 53.8% Cursor, but adjusted gap (73.5% vs 63.9%) was **not significant (p=0.164)** — do not quote the raw gap as proof.
- **Weaknesses:** OpenAI-models-only; no Tab-style inline completion (weakest keystroke-level loop); Plus allowance is small and now shared with ChatGPT; model churn/retirements break saved configs and scheduled tasks (GPT-5.5, 5.6 removals in Oct–Dec 2026); API-key mode loses cloud/review features, so CI automation is a separate bill; Persistent/Ultra/Fast modes burn allowance fast — needs spend discipline.

---

## 2. Cursor — now Grok Build (SpaceXSI)

### 2.1 What it is now (verified: official docs + dated secondary)

Renamed **Grok Build 2026-11-30**; `cursor.com/pricing` redirects to `grok.com/pricing`; `@Cursor` in Slack/GitHub/Linear/Jira replaced by `@Build` from 2026-12-07 (secondary). Surfaces: VS Code-based desktop editor (Tab + Agent), **Agents Window** (agent-first workspace, rewritten version in open beta from 2026-11-30), **Cloud Agents** (formerly Background Agents; isolated remote VMs, multi-repo, web/desktop/Slack/GitHub entry), **Grok Build TUI** (terminal companion), **Bugbot** (PR review), Automations, Marketplace (plugins/skills/MCP/templates), TypeScript/Python SDK (`@cursor/sdk` — package name unchanged per official evals page), iOS app (legacy Start page mentions it; general availability **UNVERIFIED**).

### 2.2 Agent modes (secondary docs-mirrors + guides, consistent across sources; official mode page not directly read — treat names as verified, shortcuts as likely)

| Mode | Edits? | Use |
|---|---|---|
| Tab | On accept | Multi-line completion, next-edit prediction while Christian types; rules don't affect it |
| Agent | Yes | Default: multi-file edits, terminal, browser, MCP, checkpoints/restore |
| Plan | Not until Build approved | Research codebase, clarifying questions, editable Markdown plan (`.cursor/plans/`); MCP available |
| Ask | No | Read-only exploration/explanation — the safe research mode |
| Debug | Instrumentation first, then fix | Hypotheses + logging + runtime evidence before targeted fix |
| Design (Agents Window browser) | Yes | Point at running UI (Cmd+Shift+D) — useful for MarketOS React surfaces |
| Multitask | Yes | Parallel background subagents in one chat (one secondary source; **UNVERIFIED** in official docs read) |

Mode ≠ model: separate pickers. Each mode starts its own context (switching mid-task ≈ fresh start — start a new chat per task).

### 2.3 Models and context (verified, official Available-models page, updated 2026-12-03)

- **First-party (included pool):** Grok 4.7 (flagship, hardest/longest tasks; **256k context, 500k long-context** at 2× standard / 3× Fast rates; $2/$6 per 1M in/out standard, $4/$12 Fast), Grok 4.6, Grok 4.5, **Composer 2.5** (fast, cost-efficient, interactive coding; **200k context**; $0.50/$2.50 per 1M, Fast variant $3/$15). Free/Plus get only these.
- **Third-party (Premium+ / Teams / Enterprise / legacy Pro, Pro+, Ultra):** Claude Haiku/Sonnet/Opus 5.5, Claude Fable 5.1/5.2, Gemini 4 Carbon/Hydrogen/Argon, Gemini 3.8 Flash, Muse Wonder, GPT-5.6 Terra/Luna (note: older GPT than Codex's GPT-6.3 — verify picker), GLM 5.2, Kimi K3 — via direct pick or **Router** (Cost/Balance/Intelligence auto-routing; routed model identity hidden by default). Billed at API list price, no markup claimed; on The X Subscription from prepaid credit, **not included**; on legacy plans from the included "Other Models" monthly pool.
- **Auto** balances intelligence/cost/reliability. BYO API keys supported (Settings > Models).
- Context ceilings vary by model (Composer 200k; Grok 4.7 256k/500k; Claude Opus 5.5 offers 300k/1m in automations per official automations page). A generic "200k per chat" figure appears in secondary guides — **do not treat as universal**.

### 2.4 Rules, MCP, skills/plugins, Bugbot, automations (verified, official docs)

| Mechanism | Verified facts |
|---|---|
| Rules | Project rules `.cursor/rules/*.mdc` (version-controlled; types: Always Apply, Apply Intelligently, glob-scoped, Manual; `@rule-name` to mention). User rules global; Team Rules org-wide. **Rules apply to Agent chat only — not Tab, not Bugbot** (official). Legacy `.cursorrules` deprecated |
| `AGENTS.md` | Plain-Markdown alternative, auto-picked-up from root; nested files combine, most specific wins (secondary). Grok Build also reads `CLAUDE.md` the same way (official rules page) — big for sharing instructions with Claude Code |
| MCP | External tool servers for Agent + Cloud Agents + Automations; marketplace of vetted servers; team allowlists (local vs cloud lists, `server:tool` syntax, per-server tool restriction + network policy on Enterprise). Connecting a server grants **every** tool it exposes (official warning); if MCP auth fails in an automation, the run **continues without those tools** — a fail-open behavior MarketOS must design around (evidence agents must check tool presence, not assume it) |
| Skills | Open Agent Skills standard, `SKILL.md` folders, auto-discovered; project `.agents/skills/` **and** `.cursor/skills/`, user `~/.cursor/skills/`; invoke with `/`. Built-ins include `/create-rule`, `/create-skill`, `/migrate-to-skills`, `/review`, `/review-bugbot`, `/automate`. Publish to team marketplace to share |
| Plugins / Marketplace | Plugin bundles MCP servers + skills + subagents + rules + hooks; team/private marketplaces; review before installing (official hardening page). VS Code extensions carry over (editor is VS Code-based) |
| Cloud Agents | Remote isolated VMs, multi-repo, open PRs; `&` prefix in CLI pushes a conversation to cloud; Agents Window moves agents local↔cloud. Premium+ on new plans; included on legacy Pro/Pro+/Ultra |
| Bugbot | Automated PR review for bugs/quality; `.cursor/BUGBOT.md` for custom rules (secondary); Autofix (secondary); managed agents also include Security Review, Vulnerability Remediation, PR Routing & Approval (can approve low-risk PRs — **disable auto-approve for MarketOS**; human merges). Bugbot reviews only with team-allowed models; if all blocked, check finishes `neutral` (official) — a silent no-review state to watch |
| Automations | Cloud agents on schedule (cron) or events: GitHub/GitLab/Bitbucket PR+push triggers (GitHub richest: labels, CI completed, review submitted, workflow completed…), Slack, webhooks, Linear, Sentry, PagerDuty. Tools: comment/approve PR, request reviewers, Slack, MCP, memories (`MEMORIES.md` across runs — caution with untrusted input), computer use. Billed as cloud-agent usage at model API pricing. Fork PRs not supported. Terraform provider exists (`cursor_platform_workflow`) |

Approvals/execution: Settings > Agents > Approvals & Execution — Auto-review or Allowlist (secondary guide); terminal + MCP calls need approval by default (secondary comparison); `.cursorignore` exclusions; TUI has permission/sandbox settings, and an Agent SDK local sandbox that "fails closed" on approval-needing calls (official SDK page). Exact default posture in Christian's install: **UNVERIFIED** — check before trusting.

### 2.5 Pricing (USD list before tax)

**New customers — The X Subscription** (official legacy page confirms structure; dollar figures from secondary pages reading grok.com/pricing 2026-12-24/25):

| Plan | Price/mo | Annual | Included |
|---|---|---|---|
| Free | $0 | — | Limited Agent/Chat, first-party models only |
| Plus | $8 | $80/yr | Base **weekly** pool, first-party only (Grok 4.7/4.6/4.5, Composer 2.5); Grok/X benefits; no cloud agents/Bugbot per secondary |
| **Premium** | **$30** | $300/yr | 4× Plus pool; Cloud Agents, Automations, Bugbot, Origin hosting; third-party models at API list (prepaid credit) |
| Super | $100 | $1,000/yr | 15× pool, priority access |
| Ultra | $200 | $2,000/yr | 50× pool, earliest access |
| Teams | $30/$100/$200 per seat | Monthly only | Premium/Super/Ultra seat each; pools don't share between seats |
| Enterprise | Custom | — | Pooled usage, SCIM, audit logs, invoicing |

**Legacy (existing subscribers only, official):** Hobby free; Start ₹649 (India only); **Pro $20**, **Pro+ $60**, **Ultra $200**; Teams Standard $40/seat, Premium $120/seat (5× Standard). Legacy = two **monthly** pools (first-party + Other Models included third-party usage); Pro/Pro+/Ultra include unlimited Tab, Bugbot, Cloud Agents, Automations, Origin, SDK. On-demand overage off by default for individuals (set spend limit); on by default for Teams. Switching to X Subscription is optional and **permanent**, drops included third-party allowance, moves to one weekly first-party pool shared with Grok apps.

**Which tier is ~400–500 MXN?** $20 = ~398 MXN → **legacy Cursor Pro $20** fits exactly. Alternatives: Premium annual $300/yr = $25/mo equivalent = ~497 MXN/mo (but billed $300 upfront ≈ 5,969 MXN — wouldn't look like a 400–500 monthly charge); Plus $8 = ~159 MXN is too low unless topped up with third-party credit. **UNVERIFIED which Christian holds** — if it's legacy Pro, it is now a grandfathered asset: same money buys included Claude/GPT/Gemini pool + Bugbot + cloud agents that new buyers need $30/mo **plus** API-list credit for. Recommendation: do not switch/unify without a written comparison against his actual usage.

### 2.6 Strengths / weaknesses for MarketOS (opinion-grade, sources as §1.6)

- **Strengths:** best interactive loop (Tab + Agent beside the diff) for React/FastAPI work Christian steers himself; multi-provider model choice in one editor (Claude/GPT/Gemini/Grok/Composer) — useful second opinions without another subscription, *if* legacy pool or credit covers it; Composer 2.5 fast/cheap for routine edits; Plan/Ask/Debug modes map cleanly to org roles; Bugbot + automations are the richest PR-event automation surface; reads `AGENTS.md` **and** `CLAUDE.md`; `.agents/skills` shared with Codex.
- **Weaknesses:** pricing/ownership churn (acquisition, rename, repricing in one quarter) — plan terms can move under him; third-party models now metered at API list on new plans (cost surprises; Router hides which model ran by default — bad for evidence provenance unless visibility is turned on); rules don't bind Tab/Bugbot; MCP-auth failure in automations fails open (continues without tools); autonomous multi-file mode can overshoot intent/incidental rewrites (secondary) — needs tight scope + review; editor-centric: parallel org work needs Agents Window/cloud discipline, not one chat.

---

## 3. Together in one repo: GitHub workflow, shared config, collision avoidance

### 3.1 GitHub PR workflow (verified features; workflow design is recommendation)

| | Codex | Cursor / Grok Build |
|---|---|---|
| Create PR | Cloud task → commit/PR; CLI/desktop via git/`gh` | Cloud Agent/automation → PR (default-on tool); local Agent via git/`gh` |
| Review PR | Automatic reviews or `@Codex` on PR (Plus+); `/review` locally vs base branch | Bugbot automatic review; `/review-bugbot` locally; automations on PR opened/pushed/CI-completed/review-submitted |
| Fix review comments | Agent session addressing feedback (secondary) | Marketplace template "fixing PR review comments"; automation triggers on review comments |
| Merge | Human (no auto-merge feature found — **UNVERIFIED** as a negative) | PR Routing & Approval can approve low-risk — **keep off**; human merges |

Recommended MarketOS loop: one agent authors on a branch → CI (tests/lint/typecheck) → the *other* tool reviews (Codex review on Cursor-authored PRs and vice versa; never author = sole reviewer) → Christian approves verdict/price/spend and merges. Both review bots are advisory evidence, not gates; required status checks + branch protection are the gate.

### 3.2 Shared instruction files and MCP (verified paths)

- **`AGENTS.md` is the shared constitution**: Codex reads it natively (root + nested, closer wins); Grok Build reads it automatically; Claude Code reads `CLAUDE.md`, which Grok Build also reads. Keep one canonical `AGENTS.md` (layout, test commands, fail-closed rules: no simulated-data verdicts, no spend execution, evidence citations required, module boundaries) and make `CLAUDE.md` a thin pointer to it — or vice versa; do not maintain two divergent copies. `.cursor/rules/*.mdc` are Cursor-only (Codex won't see them — inference from official docs listing only AGENTS.md; **UNVERIFIED** as explicit negative), so anything safety-critical must live in `AGENTS.md`, with `.mdc` rules only for editor-specific, glob-scoped style guidance.
- **Skills:** repo `.agents/skills/` is read by **both** Codex and Grok Build — the shared workflow library (audit checklist, PR-review routine, module runbooks). Cursor-only extras can live in `.cursor/skills/`.
- **MCP:** same servers, different config files — Codex `~/.codex/config.toml` / `.codex/config.toml`; Cursor `.cursor/mcp.json` (secondary) + dashboard/integrations for cloud. Maintain a single documented server list (name, transport, auth, allowed tools) in the repo and generate both configs from it; pin versions; read-only tokens for research agents; **no ad-account, supplier-order, or payment MCP tokens in any agent config**. Remember each MCP server costs Codex allowance/context — enable per-role, not globally.
- **Provenance:** turn on Grok Router model-visibility if available on his plan, and record model + tool + prompt-file version in every PR description — evidence architecture needs to know who/what produced a claim. (Visibility toggle verified for team admins; individual-plan availability **UNVERIFIED**.)

### 3.3 Collision avoidance (recommendation built on verified mechanisms)

1. **One branch + one worktree per agent task.** Codex desktop/CLI worktrees and Cursor Agents Window/cloud VMs exist precisely for this; official Codex guidance: don't run live tasks on the same files without worktrees. Naming: `agent/<tool>/<module>/<slug>`.
2. **Module ownership map in `AGENTS.md`:** each MarketOS service module has one owning agent role at a time; cross-module changes require a plan first (Codex Plan mode / Cursor Plan mode) and Christian's OK.
3. **No two agents on the same files concurrently**, even in different tools — serialize by PR: second agent rebases on merged main, never merges the first agent's unmerged branch into its own without noting it.
4. **Draft PRs early** as the coordination signal (who is touching what), with scope + files-touched list; automations trigger on draft-opened if wanted.
5. **Fail-closed checks:** CI must pass; review bot `neutral`/skipped (Bugbot model-block, MCP auth failure) counts as *no review*, not approval; agents must state tests run with output, or "not run" — never implied.
6. **Spend firewall:** neither tool gets credentials that can spend (Meta/TikTok/Shopify/supplier). Agents propose; Christian executes. Set on-demand/credit spend limits in both dashboards (Cursor legacy: off by default for individuals — keep it off or capped; Codex credits: buy deliberately, not auto-top-up — auto-purchase behavior **UNVERIFIED**).

---

## 4. Role recommendation in the multi-tool org

| Org role | Primary tool | Why / settings |
|---|---|---|
| Coordinator / intake (Christian + Muse) | — | Assigns module, scope, evidence bar; approves verdicts, prices, merges, all spend |
| **Implementer (delegated, well-scoped tickets)** | **Codex** (Sol everyday, Astra for cross-service) | Sandbox + cloud + worktrees; workspace-write, approvals on-request; PR + test evidence as deliverable |
| **Implementer (interactive, UI/React, steering line-by-line)** | **Cursor/Grok Build Agent + Tab** (Composer 2.5 routine, Grok 4.7 hard) | Editor loop, Design mode for running UI; Plan mode before multi-module changes |
| **Reviewer** | The tool that did **not** author: Codex `@Codex`/automatic review ↔ Bugbot + `/review` | Independent second model family; `code_review.md` referenced from `AGENTS.md`; human merges |
| **Researcher / auditor (read-only)** | Codex read-only sandbox or Cursor Ask mode; Luna/Composer for bulk extraction | No write access, no spend tokens; cited sources or "unverified" labels; MCP read-only |
| **Debugger** | Cursor Debug mode (runtime evidence) or Codex Astra trace-across-services | Whichever reproduces first; fix lands as its own PR |
| **Maintenance automations** | Cursor automations (PR/CI events) + Codex scheduled tasks (daily summaries, drift checks) | Start read-only/reporting; no auto-approve, no auto-fix-to-main; watch cloud-agent billing per run |
| **Bulk/repeatable transforms** | Codex Luna or Composer 2.5 | ~20× allowance stretch vs Astra; verify with tests, sample-check output |

Rule of thumb from comparisons: **Cursor keeps Christian in the edit loop; Codex hands him a finished diff.** Use both, cross-review, and let CI + Christian be the only gates.

## 5. Cost notes

- At 19.8971 MXN/USD (2026-12-29): $8≈159, **$20≈398**, $25≈497, $30≈597, $60≈1,194, $100≈1,990, $200≈3,979 MXN/mo, before tax/fees/Apple markup.
- Christian's ~400–500 MXN band ⇒ **ChatGPT Plus $20** (Codex) and most likely **legacy Cursor Pro $20** — inference, **UNVERIFIED** against his accounts. Together ≈796 MXN/mo of his ~2,000–2,500 MXN stack.
- Watch items: (a) Codex Plus allowance now shared with ChatGPT — research chats can starve coding; use Luna/Composer for bulk. (b) Cursor legacy→X switch is permanent and drops included third-party usage — model his actual Claude/GPT-in-Cursor usage before any switch; Premium $30 + API-list credit will likely exceed 500 MXN/mo in heavy months. (c) Cloud agents/automations/Bugbot on new plans and Codex credits/API-key CI are metered extras — cap them. (d) If Plus limits repeatedly block MarketOS delivery, the honest upgrade comparison is Pro $100 (~1,990 MXN) vs Cursor Premium/Super — decide on measured limit-hits (`/status`, usage dashboards), not vibes.

## 6. Unverified / to confirm on Christian's accounts

1. Actual plan names (ChatGPT Plus? Cursor legacy Pro vs Premium annual?) and billing channel (Apple vs web — affects price and switching).
2. Codex default context window for Astra/Sol; network-off-by-default in his sandbox config; whether auto-review approvals are default-on in his CLI version.
3. Cursor approval defaults, Router model-visibility on individual plans, Bugbot Autofix/`.cursor/BUGBOT.md` behavior, Multitask mode, iOS availability.
4. Whether `.cursor/rules` are truly invisible to Codex (assumed yes) and exact `.cursor/mcp.json` schema for cloud agents.
5. Any auto-top-up/auto-purchase behavior for Codex credits.

## Sources (accessed 2026-12-29)

**Official — OpenAI**
- Pricing (plans, limits, credits, API rates): https://learn.chatgpt.com/docs/pricing
- Models (Astra/Sol/Terra/Luna, 872k context, Max/Ultra/Persistent): https://learn.chatgpt.com/docs/models
- Best practices (AGENTS.md, sandbox/approvals, MCP, skills, scheduled tasks, /review, GitHub review): https://learn.chatgpt.com/guides/best-practices
- Customization (AGENTS.md/skills/MCP/subagents layers, `.agents/skills`): https://learn.chatgpt.com/docs/customization/overview
- Slash commands: https://learn.chatgpt.com/docs/cli/slash-commands
- Changelog (CLI 0.180.0, 2026-12-23): https://learn.chatgpt.com/docs/changelog

**Official — Grok Build / SpaceXSI**
- Available models (first vs third-party, Router, Grok 4.7 pricing): https://docs.grok.com/build/agents-window/help/models-and-usage/available-models
- Legacy plans (Pro $20/Pro+ $60/Ultra $200, two pools, permanent switch): https://docs.grok.com/build/agents-window/account/pricing/legacy-cursor-plans
- Automations (triggers, Bugbot/Security/PR Routing, MCP fail-open, billing): https://docs.grok.com/build/agents-window/cloud-agent/automations
- Rules (`.cursor/rules/*.mdc`, AGENTS.md, CLAUDE.md, rules≠Tab/Bugbot): https://docs.grok.com/build/agents-window/help/customization/rules
- Agent skills (`.agents/skills` + `.cursor/skills`, built-in skills): https://docs.grok.com/build/agents-window/skills
- Customizing agents (rules vs skills vs MCP): https://docs.grok.com/build/agents-window/learn/customizing-agents
- Usage and limits (weekly vs monthly pools): https://docs.grok.com/build/agents-window/help/models-and-usage/usage-limits
- Composer 2.5 (200k context, pricing): https://docs.grok.com/build/agents-window/models/cursor-composer-2-5

**Secondary (dated; used for dollar prices official pages omit, rename/repricing dates, comparisons)**
- Codex plans/prices read from OpenAI pages 2026-12-29: https://plrs.sh/resources/codex-pricing ; 2026-12-26: https://shuriken.sh/guides/codex-pricing
- Codex overview/models/surfaces: https://aitechmodel.com/what-is-openai-codex/ ; https://blakecrosley.com/guides/codex
- Cursor→Grok Build pricing (checked 2026-12-24/25): https://better-design.com/blog/cursor-pricing ; https://tray.ai/blog/cursor-pricing/ ; https://pick-right.com/tools/cursor/
- Cursor modes/rules/Bugbot guides: https://nisai.dev/guides/cursor-ai-guide-2026 ; https://getaidrops.com/cheat-sheets/cursor ; https://docs.arantic.com/cursor/modes
- Cursor vs Codex comparisons (incl. PR-merge study caveats): https://gildhq.com/comparisons/cursor-vs-codex ; https://wilayats.com/blog/codex-vs-cursor-ai-coding-tools-comparison ; https://abesbot.com/compare/cursor-vs-codex
- USD/MXN 19.8971 on 2026-12-29: https://theratesapi.com/convert/usd-to-mxn/
