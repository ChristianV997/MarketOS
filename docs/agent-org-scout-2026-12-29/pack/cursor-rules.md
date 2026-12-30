<!-- DRAFT / CONVENTION NOTE: Cursor/Grok Build project rules live in .cursor/rules/*.mdc in the repo. This note explains the convention and gives starter rule files to create there. Do not commit this note as a rule. Local pack 2026-12-29, per scout 06a/06b. -->

# Cursor / Grok Build rules — actual convention

Cursor was renamed **Grok Build** on 2026-11-30 (SpaceX acquisition of Anysphere); the editor, Agents Window, Cloud Agents, Bugbot, and TUI continue under the new brand. Config loaders diverge between desktop app (still reads `.cursor/` layout) and `grok` CLI (`.grok/`) — verify what actually loaded (`grok inspect`) instead of assuming.

## What loads where (scout 06a/06b, verified 2026-12-29)

| Mechanism | Path | Notes |
|---|---|---|
| Constitution | `AGENTS.md` (root, nested combine, most specific wins) **and** `CLAUDE.md` | Both auto-picked up. Our `CLAUDE.md` is an `@AGENTS.md` shim, so both paths land on the same rules |
| Project rules | `.cursor/rules/*.mdc` | Version-controlled. Types: Always Apply, Apply Intelligently, glob-scoped, Manual (`@rule-name`). **Rules apply to Agent chat only — not Tab, not Bugbot** (official). Legacy `.cursorrules` is deprecated; do not create one |
| Grok CLI rules | `.grok/rules/` (plain Markdown); also reads `.cursor/rules/`, `.claude/rules/` | Desktop vs CLI loader divergence is a footgun — keep safety rules in `AGENTS.md`, which every surface reads |
| Skills | `.agents/skills/` **and** `.cursor/skills/` (project), `~/.cursor/skills/` (user); Grok CLI: `.grok/skills/` | Open Agent Skills `SKILL.md` standard. Deploy the shared bundles to `.agents/skills/` + `.grok/skills/`; `.cursor/skills/` only for editor-only extras |
| MCP | `.cursor/mcp.json` (desktop; cloud via dashboard/integrations); Grok CLI also loads `.mcp.json`, `~/.claude.json` | Connecting a server grants **every** tool it exposes. If MCP auth fails in an automation, the run **continues without those tools** — fail-open; evidence agents must check tool presence |
| Bugbot | `.cursor/BUGBOT.md` for custom review rules [secondary source — verify] | Bugbot does not read `.cursor/rules`. If all review models are blocked, the check finishes `neutral` = no review, not approval |
| Subagents (Grok CLI) | `.grok/agents/` | Role prompts originate in `ROLES.md` |
| Hooks (Grok CLI) | 14 events, Claude-Code names; `PreToolUse` can block | **Fails open unless `failClosed` is set — set it** on every guardrail hook |
| Exclusions | `.cursorignore` | Keep secrets/client data out of indexing entirely |

## Rule-writing policy for MarketOS

1. **No safety rule lives only in `.mdc`.** Codex does not read `.cursor/rules` [inference from official docs; explicit negative UNVERIFIED], Claude Code does not, Tab and Bugbot do not. Anything fail-closed (evidence, spend, secrets, licence, ToS) goes in `AGENTS.md`. `.mdc` files carry editor-specific, glob-scoped guidance only.
2. Keep the set tiny. Every Always-Apply rule costs context on every Agent chat.
3. Turn on Router model-visibility if the plan allows [individual-plan availability UNVERIFIED] and record the model in PR descriptions — a hidden routed model is unusable provenance.
4. Disable PR Routing & Approval auto-approve. Christian merges. Bugbot is advisory cross-review, never the gate.
5. Approvals: terminal + MCP calls need approval by default [secondary]; Christian's actual install defaults are [UNVERIFIED] — check Settings > Agents > Approvals & Execution before trusting. Keep on-demand overage off or hard-capped.
6. **Plan warning:** legacy Cursor Pro ($20/mo ≈ 398 MXN) is the likely tier [inference, UNVERIFIED] and is now a grandfathered asset — included third-party model pool + Bugbot + Cloud Agents that new X Subscription buyers get only at Premium ($30) plus API-list credit. Switching legacy → X Subscription is **optional and permanent**. Do not switch/unify without a written comparison against actual usage.

## Starter `.cursor/rules/` files (create in repo, glob-scoped, style-only)

`.cursor/rules/react-ui.mdc` — glob `**/*.tsx` [adjust to repo's actual frontend path — UNVERIFIED]: component conventions, no silent demo-fixture fallback (honest empty/error states, per #612), session/workspace isolation in UI state, AI-content disclosure labels on generated creative.

`.cursor/rules/python-services.mdc` — glob `services/**/*.py`: deterministic logic over LLM calls in verdict paths; simulated inputs labelled at the type/envelope level; readiness labels from `services/status.py`, never hard-coded strings; reports persist via `services/reporting/`.

`.cursor/rules/tests.mdc` — glob `**/test_*.py`, `**/*.test.*` [UNVERIFIED paths]: tests off network (#603); fakes/fixtures labelled simulated; a test must never flip a dry-run flag toward live.

Each starter file needs YAML frontmatter per Cursor's `.mdc` format (`description`, `globs`, `alwaysApply`) — confirm current frontmatter keys in Grok Build docs at creation time; do not copy frontmatter from memory into the repo unverified.

## Modes mapped to org roles

Tab = Christian typing, completion only (rules don't bind it). Agent = interactive implementation beside the diff (Composer-class model routine, flagship for hard tasks). Plan = research + editable plan before multi-module change (`.cursor/plans/`). Ask = read-only exploration, the safe research mode. Debug = hypotheses + instrumentation + runtime evidence before fix. Design (Agents Window) = point at running UI for React surfaces. Cloud Agents = isolated VM, opens PRs — same PR gate, metered billing, watch per-run cost.
