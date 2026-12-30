<!-- DRAFT / DECISION NOTE: do NOT commit this file to the MarketOS repo. It explains why no GEMINI.md should exist. Local pack 2026-12-29. -->

# GEMINI.md — deliberately absent (do not create in repo)

**Decision (scout 06b, 2026-12-29): MarketOS has no `GEMINI.md`. `AGENTS.md` is the single constitution.**

Why:

- **Antigravity reads both `AGENTS.md` and `GEMINI.md` and combines rule files.** A `GEMINI.md` would not override the constitution; it would merge with it — two files drifting apart, with the combined result nobody reviewed. Delete/merge any `GEMINI.md` that appears; put the content in `AGENTS.md`.
- **Gemini CLI is a trap for this stack.** It is open source (Apache-2.0) but since 18 June 2026 it no longer serves free accounts or Google AI Pro/Ultra subscribers; those users moved to **Antigravity CLI (`agy`)**. Gemini CLI now needs a Code Assist Standard/Enterprise licence (new sales stopped 9 Oct 2026) or a paid API key. Christian's Google AI Pro (395 MXN/mo) buys Antigravity, not Gemini CLI. Do not build org workflows on the `gemini` command.
- Gemini CLI reads `GEMINI.md` by default and `AGENTS.md` only if added via `context.fileName` in settings. That default is the only reason a `GEMINI.md` would ever be needed.

**The one exception:** if Christian later runs Gemini CLI with a paid API key, do not create `GEMINI.md` — set `context.fileName` to include `AGENTS.md` so the same constitution loads. If a tool absolutely requires a `GEMINI.md` file to exist, make it a one-line pointer ("Read AGENTS.md — it is canonical; this file adds nothing") and treat any other content in it as a bug.

Antigravity mechanics that replace it:

- Surfaces: Desktop App (Manager view = parallel agents across workspaces, optionally worktree-isolated; Editor view), IDE, CLI (`agy`), extensions. **Artifacts** (plans, task lists, walkthroughs, screenshots, browser recordings) are the trust mechanism — return them for human verification.
- Customization loads from `.agents/` and `~/.gemini/`; skills are `SKILL.md` bundles deployed to `.agents/skills/` (same bundles as `.claude/skills/`, `.grok/skills/`); MCP via its own `mcp_config.json` (stdio + Streamable HTTP, OAuth) — mirror the documented server list behind `.mcp.json`, read-only by default.
- Browser agent drives a real Chrome session for QA evidence. Caution: one Oct-2026 review reported indirect prompt-injection paths (hidden page instructions → `.env` exfiltration) with no public advisory resolving it [UNVERIFIED, scout 06b]. Keep credentials/secrets out of Antigravity workspaces entirely; never connect write-capable MCP to the browser-agent workspace.
- Models/quota on AI Pro: Gemini 4 family + Claude Sonnet/Opus partner models (one version behind Claude Code at scout time); quota refreshes every 5 hours up to a weekly limit; Google publishes no numeric quota sizes. Partner-model lag means Antigravity is not a substitute lead engineer when Claude Code caps hit — it is parallel research + browser QA + Google operator (see `ROLES.md`).
