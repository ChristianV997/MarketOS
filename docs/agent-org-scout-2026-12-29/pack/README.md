# MarketOS Agent-Org Contribution Pack — README

**What this is:** a local, ready-to-review pack for running MarketOS as an organization of AI agents — one constitution, assigned roles, shared skills, gated tool access, and decision briefs for the choices only Christian Villegard can make. Written 2026-12-29 from the external-leverage scout (`~/workspace/marketos-external-leverage-scout-2026-12-29.md` + `~/workspace/marketos-scout-sections/`).
**What this is not:** nothing here has been committed to `github.com/ChristianV997/MarketOS`, no PR has been opened, no account connected, no money spent. Every file is a draft for Christian to approve, edit, or reject. Items marked **[UNVERIFIED]** must be checked against the repo / Christian's accounts before use.

## Why this pack exists

MarketOS today (scout 00, main `9f7749b`): a fail-closed decision engine whose guardrails are genuinely ahead of external tools — profit-capped launch policy, kill switch, spend lock, evidence refusal on simulated data — with live spend impossible by construction (`live_action_approved()` hard-returns `False`, #624 operator grant draft/on hold). Its gaps are not logic: live data, live transport proof, deployment (Render unverified, $0 build-pipeline limit until 2027-01-01; Vercel previews frontend only), identity (RS256 implemented, not deployed), no LICENSE, and no proof asset to sell against.

Christian already pays ~2,000–2,500 MXN/mo for AI subscriptions (Claude, ChatGPT/Codex, Google AI Pro/Antigravity, Grok/Cursor-Grok Build, Muse). This pack turns that sunk cost into an org with contracts: agents research, implement, and review under one constitution; **Christian approves verdicts and prices, merges, and executes every spend change.** The sellable offers it serves: audit 7,500–25,000 MXN, validation sprint 25,000–75,000 MXN, retainer 15,000–40,000 MXN/mo.

## File map

| File | What it is | Where it lands (after Christian approves) |
|---|---|---|
| `AGENTS.md` | The constitution: fail-closed rules, module map, work protocol, definition of done, evidence citation format. Wins over every tool-specific file | Repo root `AGENTS.md` |
| `CLAUDE.md` | One-line `@AGENTS.md` shim + Claude-only mechanics (skills/subagents/hooks paths, plan reality). Exists so Claude Code doesn't shadow the constitution | Repo root `CLAUDE.md` |
| `GEMINI.md` | **Decision note: do not commit.** Explains why no `GEMINI.md` should exist (Antigravity combines it with `AGENTS.md`; Gemini CLI no longer serves AI Pro) and the Antigravity mechanics that replace it | Stays in this pack |
| `cursor-rules.md` | Convention note + starter rules for Cursor/Grok Build (`.cursor/rules/*.mdc`, Bugbot, fail-open traps, `failClosed` hooks) | Rules created under repo `.cursor/rules/`; note stays in pack |
| `codex-config-note.md` | Codex conventions: `AGENTS.md` layers, `.agents/skills`, `.codex/config.toml` MCP, allowance discipline | Note stays in pack; config applied per `MCP-SETUP.md` |
| `ROLES.md` | Org chart: one accountable lead per artifact (coordinator, lead engineer, implementer, interactive/UI, research/QA, Google operator, trend scout), plus Hermes/OpenClaw/Orca verdicts | Pack reference; role prompts wrapped per tool from it |
| `WORKFLOWS.md` | End-to-end workflows (audit, sprint, retainer, PR loop, evidence handling) under the non-negotiables | Pack reference |
| `PROMPTS.md` | Paste-ready prompts for the top recurring tasks, guardrails embedded in each | Pack reference; use as-is in the named tool |
| `MCP-SETUP.md` | Shared MCP plan: server roster (GitHub, Google Ads/Analytics read, Meta write-capable gated, WinningHunter, DataForSEO, Shopify, CJ), per-tool config locations/formats, credential handling, Green/Amber/Red approval gates, placeholder example configs, rollout order + cost per server | Configs applied locally per tool; only secret-free files ever committed |
| `RISKS-AND-GATES.md` | Decision briefs: licence (hybrid proprietary kernel + Apache-2.0 surfaces recommended; exact files; never AGPL/SSPL/ELv2), #624 operator grant (options + safeguards), own-account live-test protocol (100–200 MXN/day, proves plumbing not ROAS), Render $0 merge-batching until 2027-01-01 | Decisions recorded by Christian; implementation PRs follow |
| `FIRST-WEEK.md` | Day-by-day plan Thu 31 Dec 2026 → Wed 6 Jan 2027 (31 Dec is a Thursday — corrected), Christian 2–4 h/day, approvals and costs flagged per day | Execute or shift as a block |
| `skills/` | 8 shared `SKILL.md` bundles, authored once, deployed to `.claude/skills/` + `.agents/skills/` + `.grok/skills/` | Repo skill folders per tool |

**Skills in `skills/`** (written in parallel with this README; verify each `SKILL.md` exists before deploying): `evidence-gate-review`, `module-audit-run`, `supplier-quote-verification`, `trend-scout-brief`, `creative-brief-business-dna`, `ads-recommendation-memo`, `client-report-qa`, `pr-cross-review`.

## Adoption order

Do these in order; each step is safe to stop after.

1. **Read `AGENTS.md` + `RISKS-AND-GATES.md` §5.** Make or explicitly defer the 5 decisions (licence, #624, live test, Render, DataForSEO). Nothing else in the pack overrides a deferred decision — it just routes around it.
2. **Verify the pack against reality** (`FIRST-WEEK.md` Thu): repo test/lint commands, #624/#632–#635 current state, Christian's actual plan tiers, Render $0 cap + auto-deploy state. Replace every `[UNVERIFIED]` that can be settled read-only.
3. **Commit the constitution** (Christian merges): `AGENTS.md` + `CLAUDE.md` shim to repo root, in the post-reset batch. No `GEMINI.md`. Starter `.cursor/rules/*.mdc` from `cursor-rules.md` in the same or next batch.
4. **Deploy skills** to `.claude/skills/`, `.agents/skills/`, `.grok/skills/` — same bundles, no forks. A skill change is a PR, never runtime self-modification.
5. **Connect free read-only MCP** (GitHub read, Google Ads, GA4) per `MCP-SETUP.md` §7; prove the fail-closed behaviour when a server is missing. DataForSEO $50 top-up (~995 MXN) when approved.
6. **Land the decision PRs** Christian chose: licence files (`RISKS-AND-GATES.md` §1.3), #624 safeguards (§2.3). Merging either is a precondition, not an action — no code shared, no grant issued, until Christian separately says so.
7. **Prove plumbing**: live CJ quote, tracking (pixel+CAPI dedup, GA4), paused creation, gate refusal, kill-switch drill — then, only if every precondition passes, the capped own-account live test (§3).
8. **Sell the audit** with the proof folder as the asset. WinningHunter ($79/mo) and other paid research only against a signed engagement.

## 30 / 60 / 90-day plan

### Days 0–30 (to ~28 Jan 2027) — Prove and package

- Constitution + skills live in repo; read-only MCP evidence flowing; DataForSEO balance in use.
- Licence decided and landed (hybrid recommended); #624 decided (safeguarded grant or human-click permanently).
- Deploy home decided and one production deploy proven with a real log (Render post-reset or Railway); identity issuer chosen (Clerk/WorkOS), wired or explicitly deferred to first client.
- Own-account plumbing test completed or honestly blocked with named findings; evidence folder exists.
- Audit offer finalised (scope, price, what it refuses to promise); pilot target list built; first pilot outreach sent **after** licence + offer approval.
- **Cost envelope:** subscriptions sunk (~2,000–2,500 MXN/mo) + DataForSEO $50 one-time + test spend 300–1,000 MXN + optional Railway $5/Vercel Pro $20/Shopify Basic $29 per month if chosen. No WinningHunter yet.
- **Exit criterion:** one pilot audit delivered (paid or explicitly-scoped pilot) with cited live evidence — or a written no-verdict that proves the gate. Either is a proof asset; simulated-data theatre is not.

### Days 31–60 (to ~27 Feb 2027) — First revenue, first live proof with a client

- 1–3 paid audits at 7,500–25,000 MXN; WinningHunter Standard ($79/mo ~1,572 MXN) subscribed only while an audit needs it, cancelled between engagements.
- First supervised validation sprint scoped (25,000–75,000 MXN) with verdict-grade budget maths (Meta ≈ break-even CPA × 50/7/day, ≥7 days) — client-funded spend, Christian executes, kill criteria pre-registered.
- Meta Advanced Access / Business Verification started **only if** multi-client operation is real (it is the long pole: days-to-weeks, **[UNVERIFIED]** timelines); until then, agency-operator model under client-granted roles.
- Identity live against a real issuer for the first client workspace; Stripe MX direct for invoicing (payment links/Billing); no Lemon Squeezy (closing 2027-03-31), no Clerk Billing from Mexico (reported unavailable — verify before relying).
- Pydantic AI pilot in one `services/` module (typed evidence outputs, fail-closed validation, Langfuse free-tier tracing) — measured against current implementation before spreading.
- **Exit criterion:** first audit fee collected; sprint either running under guardrails or declined with honest budget maths. Revenue, not features.

### Days 61–90 (to ~29 Mar 2027) — Retainer or repeat, then decide SaaS

- Convert sprint/audit clients to creative/operator retainer (15,000–40,000 MXN/mo) or repeat audits; client-funded tools (Birch/Madgicx rules, Triple Whale, Stape) on client bills, never bundled.
- Postgres job/idempotency layer hardened; Temporal Cloud only when a paid multi-day sprint actually needs durable waits/retries.
- Read-only MarketOS MCP server (audit status, evidence, verdicts) as Apache-2.0 distribution surface — only under the hybrid licence and only if clients/agents will actually call it.
- Domain eval fixtures in CI (simulated-data refusal, evidence completeness, verdict-vs-outcome) before any eval-vendor spend.
- **Decision point at day 90:** services business compounding (audits → sprints → retainers) vs SaaS build (billing, onboarding, Advanced Access, multi-tenancy). Default: services, until retainer revenue proves demand a product would serve. No autonomous ads, no bidding engine, no attribution/MMM product — platform automation and client-funded tools own those layers.
- **Exit criterion:** recurring revenue or a clear, evidence-based reason it isn't there yet — with the next single priority named.

## Standing rules (summary — `AGENTS.md` is authoritative)

- No verdict on simulated/fixture/undated/spy-tool/social data. Evidence cited with source + timestamp, or marked unverified.
- Christian approves verdicts/prices, merges everything, executes every spend change. Agents never hold spend-capable tokens.
- Author ≠ reviewer; skipped review = no review; CI + Christian are the gate.
- No secrets in repo, configs, skills, or prompts. Env vars / secret store only.
- Never vendor AGPL/SSPL/ELv2/`ee/` code; no LICENSE added or code shared externally without Christian's pick.
- Contract-only/undeployed surfaces (Google keyword demand, Meta Ad Library, identity, Render) are never described as working integrations.
- `sales_automation` is internal-only, not sellable. No autonomous customer messaging.

## Highest-leverage first action

**Christian makes the licence + #624 decisions and verifies the Render $0 cap (30 minutes, `RISKS-AND-GATES.md` §5), then the pack's first week runs as written.** Every other step — constitution commit, MCP evidence, plumbing proof, pilot audit — is agent-executable once those gates are decided; without them, agents can only prepare. The single most valuable artifact the week produces is proof (watched build log, live CJ quote, tracking + paused-creation + gate-refusal evidence), because proof is what converts MarketOS from "logic is real" into an audit a client can buy.
