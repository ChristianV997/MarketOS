<!-- DRAFT: commit to MarketOS repo root as CLAUDE.md, alongside AGENTS.md. Local pack 2026-12-29; not committed. -->

@AGENTS.md

# Claude Code — MarketOS notes (shim, not a second constitution)

Everything binding lives in `AGENTS.md` (imported above). This file exists because Claude Code reads `CLAUDE.md` first and, since v2.1.277, reads `AGENTS.md` **only when no `CLAUDE.md` exists** — so a `CLAUDE.md` without the `@AGENTS.md` import would silently shadow the constitution (scout 06b; ≥2.1.281 advised for reliability). Never copy rules here; if a rule matters, it goes in `AGENTS.md` where Codex, Cursor/Grok Build, Antigravity, and Grok also read it. (Grok Build reads `CLAUDE.md` too — another reason this file must stay a shim.)

Claude-only mechanics:

- **Skills:** `.claude/skills/<name>/SKILL.md` — deploy the same bundles that live in `.agents/skills/` and `.grok/skills/`; author once, copy/symlink, never fork content.
- **Subagents:** `.claude/agents/*.md` (own context/tools/model, summary-only return). Role prompts originate in `ROLES.md`; wrappers here must not diverge.
- **Hooks:** `settings.json` — the deterministic guardrail layer (block `.env`/secret edits, block spend-changing commands, require evidence before verdict). Hooks fire whether or not the model agrees; that is their point.
- **MCP:** project `.mcp.json` (shared with Grok Build), user/local `~/.claude.json`. Read-only servers by default; no ad/supplier/payment write tokens ever (see `AGENTS.md` §2.7).
- **Review:** Claude Code Review in CI reviews PRs Claude did not author. Claude-authored PRs go to Codex/Bugbot. Author ≠ reviewer, always.
- **Connectors/Research caution:** connected tools can be pulled into Research automatically — turn connectors off in chats where client data must not flow. No Google-made Google Ads/Analytics connector was found in the directory at scout time [06b]; do not promise one.
- **Plan reality:** Claude Pro (~399 MXN/mo Mexico App Store at scout time; exact web-checkout MXN [UNVERIFIED]) includes Claude Code; 5-hour + weekly caps shared with chat, no published message count; top model (Fable) metered via usage credits on Pro. Report measured cap-hits; do not plan capacity around temporary promotions.
