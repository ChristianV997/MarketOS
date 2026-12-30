# 06b — Christian's paid AI stack, part 2: Claude, Google Antigravity + Gemini, Grok (xAI)

**Access date for all sources: 2026-12-29.** Prices are US list prices unless a Mexico price is stated. USD→MXN conversions use ~19.90 MXN/USD (market rate reported 2026-12-29) and exclude tax/fees — they are estimates, not quotes [FX]. Christian's stated budget band is ~400–500 MXN/month per subscription; his Google AI Pro is 395 MXN/month (given in brief).

**Evidence rule used here:** facts are cited to a source below. Anything not found in a source is marked **UNVERIFIED**. Strength/weakness judgements are labelled *assessment* — they are inferences from documented features and limits, not benchmark claims. No benchmark ranking is asserted, because no comparable Dec-2026 benchmark source was verified in this pass.

**Headline:** All three now sell an agent harness, not just a chat model, and all three have converged on the same extension vocabulary: instruction files (`AGENTS.md`/`CLAUDE.md`/`GEMINI.md`), `SKILL.md` skills, subagents, hooks, MCP servers, and plugins/marketplaces. That convergence is the leverage for MarketOS: one shared context layer can feed Claude Code, Antigravity, and Grok Build, with role separation by *surface and data access*, not by re-teaching each tool the project.

| Tool | ~400–500 MXN tier | What that tier actually buys | Best MarketOS role (assessment) |
|---|---|---|---|
| Claude | Pro $20/mo ≈ 398 MXN; Mexico App Store 399 MXN [MX][ClaudePricing] | Claude Code (all surfaces), Opus/Sonnet/Haiku, Research, connectors; Fable only via usage credits | Lead engineer / PR author + reviewer; evidence-gated research |
| Google Antigravity + Gemini | Google AI Pro $19.99/mo; Mexico 395 MXN [MX][AntiPricing] | Antigravity App/IDE/CLI quota (5-hour refresh), Gemini 4 Neon/Carbon/Helium, Claude Sonnet/Opus 5.5 partner models, Gemini app + Deep Research, 5 TB (per brief/plan reports) | Parallel multi-agent manager, browser-verified QA, Google Ads/Workspace operator |
| Grok (xAI) | **No clean 400–500 tier found.** Plus $8 ≈ 159 MXN; Premium $30 ≈ 597 MXN [GrokPricing][FX] | Plus: Grok chat + Grok Build base pool. Premium: 4× pool, cloud agents, Grok Bot, third-party models in Build | Real-time X/social trend scout; cheap second coding harness (Plus) — not a core dependency at Premium price |

---

## 1. Claude (Anthropic)

### Surfaces: Claude Code CLI / IDE / web / desktop / mobile
- Claude Code runs the same engine across CLI, Desktop, VS Code, JetBrains, web (cloud sessions at claude.ai/code that continue after disconnect), and mobile; the CLI is the most complete surface (scripting and Agent SDK are CLI-only), while Desktop/IDE trade some CLI features for visual diff review [ClaudePlatforms].
- Local CLI/Desktop/IDE sessions read the same settings, `CLAUDE.md`, and `.mcp.json` files [ClaudePlatforms].
- Integrations documented on the official platforms page: Chrome (browser control with logged-in sessions), GitHub Actions, GitLab CI/CD, automatic PR Code Review, scheduled tasks, Remote Control from phone/browser, and MCP servers/connectors for anything else (Linear, Notion, Google Drive, internal APIs named) [ClaudePlatforms].
- Cloud sessions clone the selected GitHub repo into an isolated VM, make changes, and push a branch for review [ClaudeWeb, via search snippet].

*MarketOS read:* this is the only one of the three where Christian already has a working merge workflow (brief: merging PRs with Claude + Codex). GitHub Actions + Code Review + cloud sessions map directly onto "agents-as-organization" without new plumbing.

### Models, context, pricing (Dec 2026)
- Current lineup reported 21–24 Dec 2026: **Claude Opus 5.6** and **Sonnet 5.6** (released 21 Dec 2026), **Fable 5.2** (9 Nov 2026, top tier), **Haiku 5.5**; restricted Mythos 5.2 for verified orgs [ClaudePricing][ClaudeReview].
- Context: **1M tokens** on the API for the current models; "up to 1M, varies by model" in the apps [ClaudePricing].
- Plans (US, before tax): Free $0 (Sonnet/Haiku, **no Claude Code, no Opus**); **Pro $20/mo or $17/mo billed annually ($200 upfront)** — Opus/Sonnet/Haiku + Claude Code + Research, Fable via usage credits at API rates; **Max $100/mo** — 5× Pro usage, Fable up to 50% of weekly limit, $100/mo API credit (not for interactive Claude Code); **Ultra $200/mo** (formerly Max 20×) — 10× Pro weekly usage, no 5-hour limit for verified accounts, $200/mo API credit [ClaudePricing][ClaudeReview].
- Limits run on a rolling **5-hour window plus weekly caps**, shared across chat and Claude Code; Anthropic publishes no fixed message count [ClaudePricing2].
- API per 1M tokens: Opus 5.6 $4 in / $20 out; Sonnet 5.6 $2 / $10; Fable 5.2 $8 / $40; Haiku 5.5 $0.10 / $0.50 [ClaudePricing].
- Mexico: Claude Pro **399 MXN/mo in the Mexico App Store** (checked 22 Dec 2026) [MX]. One Dec-2026 source reports Anthropic's web pricing API showing 349 MXN + tax for Pro in Mexico [MX2] — **treat the exact web-checkout MXN price as UNVERIFIED**; either way Pro sits inside Christian's 400–500 band, Max (~1,990 MXN at 19.90) does not.
- Temporary: up to 2× usage on eligible paid plans until 3 Jan 2027 16:00 PT [ClaudePricing] — do not plan capacity around it.

### Extensibility: skills, subagents, MCP/connectors, slash commands, hooks, plugins
Checked against Anthropic docs in Nov–Dec 2026 by secondary guides [ClaudeExtend][ClaudeExtend2]:
- **`CLAUDE.md`** — always-on standing instructions, loaded every session (`~/.claude/CLAUDE.md`, `./CLAUDE.md`, `./CLAUDE.local.md`, `.claude/rules/`).
- **Skills** — folder with `SKILL.md` in `~/.claude/skills/<name>/` or `.claude/skills/<name>/`; model loads on description match or user types `/name`. **Custom slash commands have been merged into skills**; legacy `.claude/commands/` still described as the older form.
- **Subagents** — `.claude/agents/*.md` / `~/.claude/agents/*.md`; own context window, prompt, tools, model; return a summary only.
- **Hooks** — deterministic lifecycle handlers in `settings.json` (command, HTTP, MCP tool, prompt, or agent); the only mechanism that fires whether or not the model agrees — i.e. the guardrail layer. One Dec-2026 comparison counts 34 hook events for Claude Code vs 14 for Grok Build [GrokBuildCompare].
- **MCP** — project `.mcp.json`, user/local `~/.claude.json`; tool names load at start, schemas on demand.
- **Plugins/marketplace** — a plugin bundles skills, agents, hooks, MCP servers with a `.claude-plugin/plugin.json` manifest, installed via `/plugin` from a marketplace into `~/.claude/plugins/`.
- **Connectors (chat/app side):** ~1,300 in Anthropic's directory in Dec 2026; Gmail, Google Calendar, Google Drive connectors read and can act (send/share/trash ask approval by default); any remote MCP server can be added as a custom connector; **no Google-made Google Ads / Analytics / Search Console connector was found** in the directory listing reviewed [ClaudeConnectors][ClaudeConnectors2]. Research (paid) can pull from connected tools automatically on web/Desktop [ClaudeConnectors2] — a fail-closed caveat: turn connectors off in chats where that is not wanted.

### `AGENTS.md` compatibility (important for shared context)
- Since Claude Code **v2.1.277**, it reads `AGENTS.md` as project instructions **only when no `CLAUDE.md` / `.claude/CLAUDE.md` / `CLAUDE.local.md` exists** in the working directory or above; if a `CLAUDE.md` exists, `AGENTS.md` is skipped by default. Fixes: make `CLAUDE.md` a one-line `@AGENTS.md` import, or set Project instructions to `claude-md-and-agents-md` in `/config` [AgentsCompat][AgentsCompat2]. One guide advises ≥2.1.281 for reliability [AgentsCompat2].

### Strengths / weaknesses for MarketOS (*assessment*)
- **Strengths:** deepest documented guardrail stack (hooks + permissions + PR review in CI) — best fit for fail-closed evidence rules; subagents isolate noisy research/test output; cloud + scheduled sessions suit long agent runs; connectors + Research suit cited market/supplier research; already in Christian's merge loop.
- **Weaknesses:** Pro's 5-hour + weekly caps are shared with chat and unpublished in absolute terms — capacity planning is empirical; Fable (top model) is metered on Pro, so "best model" work has a marginal cost; no native Google Ads/Analytics connector found, and no X-data advantage; Max/Ultra are 4–8× his per-subscription band.

---

## 2. Google Antigravity + Gemini

### What Antigravity is now (Dec 2026)
- Launched Nov 2025 alongside Gemini 3 as an agent-first IDE; by Dec 2026 the official site describes a platform spanning **Desktop App (Agent Manager), standalone IDE, CLI (`agy`), IDE extensions (VS Code, JetBrains, Visual Studio, Zed, Xcode, Eclipse), mobile apps, web, and a Python SDK** [AntiLlms].
- Two surfaces from the start: **Editor view** (VS Code-like, agent sidebar) and **Manager view** (mission control: spawn/monitor multiple agents across workspaces in parallel, optionally git-worktree-isolated) [AntiGuide][AntiReview].
- **Artifacts** are the trust mechanism: implementation plans, task lists, walkthroughs, screenshots, and browser recordings returned for human verification before accepting work [AntiGuide][AntiReview].
- **Browser agent:** agents drive a real Chrome session (permissioned debugging session / dedicated Browser Subagent) to test front-end changes and capture evidence [AntiReview][AntiLlms].
- Multi-model: Gemini models by default, with **Claude Sonnet 5.5 and Opus 5.5 (thinking)** and other partner models selectable on paid plans [AntiPricing] — note: one version behind Claude Code's 5.6, per Dec-2026 comparisons [GeminiCliCompare].
- Extensibility (official docs index): **MCP** (local stdio + remote Streamable HTTP, OAuth, access policies), **Agent skills** (`SKILL.md` bundles, progressive disclosure), rules, subagents, plugins + **Plugin Marketplace**, hooks, slash commands; customization loads from `.agents/` and `~/.gemini/` with documented precedence [AntiLlms]. Migration from Gemini CLI moves workspace skills `.gemini/skills/` → `.agents/skills/` and MCP config into `mcp_config.json` [GeminiCliCompare2].
- **UNVERIFIED / caution:** one Oct-2026 review reports documented indirect prompt-injection paths (hidden web-page instructions triggering `.env` exfiltration) with no public advisory resolving it [AntiReview]. Treat browser-agent + secrets in the same workspace as a fail-closed risk until verified otherwise; keep credentials out of Antigravity workspaces.

### Gemini CLI status — the trap to avoid
- Gemini CLI is **open source (Apache-2.0)** but since **18 June 2026 it no longer serves free accounts or Google AI Pro/Ultra subscribers**; those users were moved to **Antigravity CLI (`agy`)**. Gemini CLI now requires a Gemini Code Assist Standard/Enterprise licence (new sales stopped 9 Oct 2026) or a paid Gemini/Vertex API key [GeminiCliCompare][GeminiCliCompare2].
- So for Christian: **do not build the org on `gemini` CLI with his AI Pro plan — build on `agy` / Antigravity.** Gemini CLI remains relevant only as an open-source harness if he later pays per-token API.
- Gemini CLI reads `GEMINI.md` by default; `AGENTS.md` only if added via `context.fileName` in settings. **Antigravity reads both `AGENTS.md` and `GEMINI.md`** and combines rule files [AgentsCompat2][AgentsCompat3].

### Gemini models, context, pricing
- Dec-2026 family is **Gemini 4**: **Carbon** (strongest, long-horizon; GA 10 Nov 2026), **Neon** (frontier intelligence, fast completion; 18 Nov), **Helium** (replaced Hydrogen 18 Dec 2026, fast/everyday), Argon deprecated/redirected to Carbon mid-Dec [Gemini4][Gemini4b][Gemini4c].
- Context: **1,048,576 tokens** shared across input + thinking + output on current Gemini 4 models; default synchronous output cap 65,536 tokens, long-decode beyond that on Carbon/Neon [Gemini4b][Gemini4c]. Pro/Ultra app context up to 1M tokens [Gemini4b].
- API per 1M tokens (Dec 2026): Carbon $4 / $20; Neon $3 / $15; Helium $1.50 / $7.50 [Gemini4c].
- Plans (US): Free $0 (weekly-refreshed Antigravity quota, Helium/Hydrogen); AI Plus $4.99; **AI Pro $19.99/mo or $199.99/yr** — Antigravity quota refreshed every 5 hours up to a weekly limit, Neon/Carbon/Helium + Claude partner models (paid, non-trial), optional AI-credit overages; **AI Ultra $99.99/mo (5×) or $199.99/mo (20×)** [AntiPricing][AntiPricing2].
- Mexico: **AI Pro 395 MXN/mo** (matches Christian's receipt), AI Plus 99 MXN, Ultra from 1,999 MXN [MX][MX3]. Pro is squarely in his band; Ultra is not.
- Google publishes **no numeric quota sizes**; limits depend on capacity/workload and can change [AntiPricing2]. Dec-2026 reports of ~40% Ultra quota reduction after 1 Dec reset are **user-reported, UNVERIFIED** [AntiPricing3].
- Gemini app: Deep Research (multi-step web research, can draw on Gmail/Drive/uploads/NotebookLM, cited report editable in Canvas), Gemini in Gmail/Docs on Pro [Gemini4b].

### Google Ads / Analytics / Workspace integration — the differentiator
- **Google Ads connected app in Gemini** (reported 19–24 Dec 2026 from Google Ads Help): in eligible accounts Gemini can review performance, explain non-delivery, recommend, and **pause/resume campaigns and adjust daily budgets — after showing the change and waiting for user confirmation**; confirmed changes appear in Ads Change history. Constraints: personal Google Account only (work/school unsupported), 18+, Keep Activity on, desktop/mobile web, English only; Google warns numbers can be wrong/stale [GeminiAds][GeminiAds2].
- Ask Advisor in Google Analytics added Google Trends search-interest data 21 Dec 2026 (beta, English properties) [GeminiAds3].
- Gemini agent for business (worldwide 9 Dec 2026) connects Workspace + third-party tools (incl. marketing data via connectors such as Supermetrics: Google Ads, Meta, GA4, Shopify) with approval brakes on campaign changes — but it targets Workspace/business plans, **not personal AI Pro accounts** [GeminiBiz]. **UNVERIFIED for Christian's personal plan.**

*MarketOS read:* Antigravity/Gemini is the only stack here with a first-party path into Google Ads and Workspace, and the Manager view + Artifacts model is literally "agents as an organization" with reviewable evidence. That maps to MarketOS's ads/operator and QA roles — with Christian confirming every spend change, which the Gemini Ads flow already enforces by design.

### Strengths / weaknesses (*assessment*)
- **Strengths:** parallel-agent supervision UX; artifact-based verification; browser QA with recordings; 1M-token multimodal context (dense PDFs/spreadsheets/images per Google [Gemini4]); Deep Research over Drive/Gmail; Google Ads/Analytics adjacency; Claude partner models inside the same quota; already paid at 395 MXN.
- **Weaknesses:** quotas opaque and changeable; partner Claude models lag a version; Gemini CLI consumer access ended (migration churn is a signal of platform instability); prompt-injection report unresolved (**UNVERIFIED**); Ads-in-Gemini eligibility/country availability for Christian's account **UNVERIFIED** — must test on his account before relying on it; personal vs Workspace plan split can block business features.

---

## 3. Grok (xAI)

### Product shape Dec 2026 — SuperGrok is legacy
- On **12 Oct 2026** xAI replaced separate SuperGrok / Cursor / X Premium plans for new customers with **The X Subscription**: Free $0, **Plus $8**, **Premium $30**, **Super $100**, **Ultra $200** per month (annual $80/$300/$1,000/$2,000). Existing SuperGrok plans continue but can't be bought new; SuperGrok ($30) maps to Premium ($30) [GrokPricing][GrokPricing2].
- The bundle covers Grok chat, Grok Bot, **Grok Build** (coding agent), and X Premium benefits, with a shared weekly usage pool (Premium = 4× Plus, Super 15×, Ultra 50×) [GrokPricing][GrokPricing3].
- **Grok Build** has two lineages now under one brand: Cursor (renamed Grok Build **30 Nov 2026** after SpaceX's purchase of Anysphere closed 14 Aug 2026) as the desktop editor/Agents Window, and the `grok` terminal CLI carrying Cursor's agent harness [GrokBuildCompare][GrokBuildRename]. Earlier Grok Build terminal beta launched 25 May 2026 [GrokBuildGuide].
- Grok Build features (docs checked Dec 2026): plan mode, subagents (built-in general-purpose/explore/plan; custom in `.grok/agents/`), skills (`SKILL.md` in `.grok/skills/`; also reads Claude Code plugins/skills), hooks (14 events, Claude-Code names; `PreToolUse` can block — **but fails open unless `failClosed` is set**), MCP (stdio/http; loads `.mcp.json`, `.cursor/mcp.json`, `~/.claude.json`), plugins + marketplace, cloud agents/automations and AI code review on Premium+ [GrokBuildCompare][GrokPricing3].
- Instruction files: reads **`AGENTS.md` and `CLAUDE.md`** plus plain-Markdown rules in `.grok/rules/`, `.cursor/rules/`, `.claude/rules/` (desktop app still reads `.cursor/` layout — the two surfaces have different loaders, a real footgun) [GrokBuildCompare][GrokBuildRename].
- Third-party models (Claude/GPT/Gemini) in Grok Build: Premium+ only, billed at API list from prepaid credit, not from the plan pool; Plus includes only Grok's own models (Grok 4.7/4.6/4.5, Composer 2.5) [GrokPricing3][GrokBuildGuide].

### Models, API, context
- API (Dec 2026): **Grok 4.7** $2 in / $6 out per 1M tokens, cached $0.50, **500K context**, prompts ≥200K billed 2×; Grok 4.6/4.5 same headline price; **Grok 4.3 / 4.20** $1.25 / $2.50, **1M context**; `grok-build-0.1` retired 19 Nov 2026 [GrokPricing][GrokPricing3]. One source lists Grok 4.7 context in Build on Plus as 256K [GrokBuildGuide] — plan-level context caps vs API context are **not fully reconciled; UNVERIFIED**.
- API access is included as a capability on paid plans but **billed separately per token**, not drawn from the subscription pool [GrokPricing3].

### X-data advantage — real, and the reason to keep Grok in the org
- The xAI Responses API offers server-side agentic tools: **`web_search`, `x_search`** (search X posts/users/threads with citations, date/handle filters), code execution, collections search, and remote MCP tools [GrokXSearch][GrokXSearch2]. Neither Claude nor Gemini has an equivalent first-party X firehose tool in sources reviewed.
- *Assessment:* for MarketOS trend/product research, `x_search` is a genuinely differentiated signal source (real-time social discussion, sentiment, emerging product chatter) — but it is a *signal*, not evidence: X content is unvetted, manipulable, and skewed. Fail-closed rule: Grok-scout findings enter MarketOS only as hypotheses with cited posts, to be corroborated by supplier/marketplace/ads data before any spend decision.

### Pricing vs Christian's band
- Plus $8 ≈ **159 MXN** (well under band, base pool); Premium $30 ≈ **597 MXN** (above the 400–500 band); Super/Ultra far above [GrokPricing][FX].
- Mexico App Store still listed legacy SuperGrok at **599 MXN** and SuperGrok Lite 199 MXN in Dec 2026 [MX]. **UNVERIFIED:** the Mexico local price of the new Plus/Premium bundle, and whether Christian holds a legacy SuperGrok plan. Do not assume Premium = 599 MXN until checked in his account/store.

### Strengths / weaknesses (*assessment*)
- **Strengths:** unique X real-time search; Grok Build inherits Cursor's mature editor/agent harness and reads Claude Code config (`.mcp.json`, hooks, skills) with little migration; Plus is cheap optionality; API 4.3/4.20 is inexpensive with 1M context for bulk classification/summarisation.
- **Weaknesses:** no tier inside 400–500 MXN (jump from ~159 to ~597); brand/product churn (SuperGrok→X Subscription, Cursor→Grok Build, model retirements) raises continuity risk; hooks fail open by default — must set `failClosed` for guardrails; desktop vs CLI config loaders diverge; coding/research quality vs Claude/Gemini **not benchmark-verified here** — do not assign it lead-engineer role on price alone.

---

## 4. Role recommendations: multi-tool org for MarketOS

Design principle: **one accountable lead per artifact, Christian approves verdicts/prices and executes/confirms every spend change.** Tools overlap; roles must not.

| Org role | Primary tool | Why | Guardrail |
|---|---|---|---|
| Coordinator / intake | Muse (existing) or Claude Projects | Already holds context/memory; Claude cloud Projects coordinate many sessions [ClaudePlatforms] | Single task ledger in repo; no tool self-assigns spend |
| Lead engineer (PR author) | **Claude Code** (Pro) | Existing merge workflow; hooks/permissions; GitHub Actions review | Hooks block secrets/protected paths; PR-only merges; Christian merges |
| Reviewer / QA-evidence gate | Claude Code Review in CI + Antigravity browser agent | Independent review + browser recordings/screenshots as artifacts | Verdicts refused on simulated data (existing MarketOS rule); evidence attached to PR |
| Parallel research / economics | **Antigravity Manager** (AI Pro, already paid) | Fan-out agents, artifacts, 1M multimodal context, Deep Research over Drive | Cited sources required; numbers re-checked in source systems |
| Ads operator (Google) | **Gemini + Google Ads connected app** | Only first-party Ads path; confirm-before-change built in | Christian confirms every pause/budget change; verify eligibility first (**UNVERIFIED**) |
| Ads operator (Meta/TikTok) | Claude/Gemini via MCP or manual | No native connector verified | Human executes in Ads Manager; agents propose only |
| Trend / social scout | **Grok** (`x_search`, Plus tier or API) | Unique X signal | Hypotheses only; corroborate before audit verdict |
| Second coding harness / overflow | Grok Build (Plus) or Antigravity partner Claude 5.5 | Cheap pool / spare quota when Claude Pro caps hit | Same `AGENTS.md` + skills; same PR gate |
| Reporting / delivery | Gemini (Docs/Sheets/Drive) or Claude connectors | Workspace-native output | Client data stays in approved stores only |

**Budget consequence:** Claude Pro (~399 MXN) + Google AI Pro (395 MXN, already paid) + Grok Plus (~159 MXN est.) ≈ **953 MXN/mo** for the three — inside his existing ~2,000–2,500 MXN/mo AI stack, leaving room for Codex/ChatGPT etc. Grok Premium (~597 MXN) is **not justified** unless cloud agents/Bot or third-party models in Build prove out; Max/Ultra tiers (~1,990+ MXN) only if Pro caps demonstrably block paid client work — measure cap hits for 2–4 weeks first.

## 5. Shared-context strategy (one source of truth)

1. **Canonical instruction file: root `AGENTS.md`** in MarketOS (open format, stewarded by the Linux Foundation's Agentic AI Foundation since 9 Dec 2025, alongside MCP [AgentsCompat]). Content: project map, commands (test/lint/run), fail-closed evidence rules, spend-approval rule, simulated-data refusal, PR protocol. Keep it short — it loads every session everywhere.
2. **Claude shim:** `CLAUDE.md` containing `@AGENTS.md` plus Claude-only notes (or no `CLAUDE.md` at all on Claude Code ≥2.1.281, accepting the skip-risk if anyone adds one later — the import shim is safer) [AgentsCompat2].
3. **Google shim:** Antigravity reads `AGENTS.md` directly — delete/merge any `GEMINI.md` to avoid combined-but-drifting rules [AgentsCompat3]. Only if Gemini CLI is ever used with an API key: set `context.fileName` to include `AGENTS.md` [AgentsCompat].
4. **Grok:** reads `AGENTS.md` + `CLAUDE.md` natively — no shim; verify with `grok inspect` what actually loaded, given desktop/CLI loader divergence [GrokBuildRename].
5. **Skills:** author once as `SKILL.md` bundles in a repo folder (e.g. `agent/skills/<name>/SKILL.md`) and symlink/copy into `.claude/skills/`, `.agents/skills/` (Antigravity), `.grok/skills/`. All three use the same `SKILL.md` convention [ClaudeExtend][AntiLlms][GrokBuildCompare]. Candidate MarketOS skills: product-audit, unit-economics check, supplier-quote comparison, ad-copy generation, evidence-gate review, trend-scout brief.
6. **Subagent definitions:** keep role prompts in repo (`agent/roles/*.md`) and generate the tool-specific wrappers (`.claude/agents/`, `.grok/agents/`, Antigravity subagents) from them — formats differ, prompts shouldn't.
7. **Shared MCP:** one project `.mcp.json` is read by Claude Code and Grok Build (and `~/.claude.json` by Grok) [ClaudeExtend][GrokBuildCompare]; Antigravity uses its own MCP config (`mcp_config.json`, stdio + Streamable HTTP) [AntiLlms][GeminiCliCompare2] — maintain both from one documented server list. Read-only servers by default; any write-capable MCP (ads, store, payments) requires per-call human approval and is never connected to the browser-agent workspace.
8. **Hooks as the fail-closed layer:** implement the same checks (block `.env`/secret edits, block spend-changing commands, require evidence file before verdict) as Claude Code hooks and Grok Build hooks with **`failClosed` explicitly set** [GrokBuildCompare]; Antigravity hooks exist per docs index [AntiLlms] — **exact event parity UNVERIFIED**, test before relying on it.
9. **Secrets hygiene:** no credentials in any agent workspace (prompt-injection reports make this non-negotiable); API keys via environment/secret store only; rotate anything an agent session may have read.

## 6. Open verifications before spending or relying

- [ ] Claude Pro exact MXN checkout price (349+tax web vs 399 App Store) [MX][MX2].
- [ ] Grok Mexico price for new Plus/Premium; whether Christian is on legacy SuperGrok [MX][GrokPricing].
- [ ] Gemini Google Ads connected app: eligibility, country, and language on Christian's personal account [GeminiAds].
- [ ] Antigravity hook events + prompt-injection status; test artifact/browser flow on a MarketOS branch [AntiReview][AntiLlms].
- [ ] Grok 4.7 context cap inside Build on Plus (256K vs 500K) [GrokBuildGuide][GrokPricing].
- [ ] Actual cap-hit frequency on Claude Pro / AI Pro during a real audit week — the only honest basis for Max/Ultra/Premium upgrades.

---

## Sources (all accessed 2026-12-29)

- [ClaudePlatforms] Anthropic, Claude Code docs — Platforms and integrations (updated 2026-12-21): https://code.claude.com/docs/en/platforms
- [ClaudeWeb] Anthropic, Claude Code in the cloud quickstart (search snippet): https://code.claude.com/docs/en/web-quickstart
- [ClaudePricing] Claude pricing Dec 2026, checked against Anthropic 24 Dec 2026: https://thetoolstackreviews.com/tools/claude.html
- [ClaudePricing2] Claude pricing, checked 21 Dec 2026: https://overpayingforai.com/pricing/claude-pricing/
- [ClaudeReview] Claude review, updated 28 Dec 2026: https://aipikr.com/tools/claude
- [ClaudeExtend] Claude Code skills/subagents/hooks decision table, checked vs Anthropic docs 18 Nov 2026: https://roughworks.ca/blog/claude-code-skills-vs-subagents-vs-hooks/
- [ClaudeExtend2] Claude skills vs MCP vs plugins vs hooks, per Anthropic docs 3 Nov 2026: https://huiahub.com/blog/skills-vs-mcp-plugins-hooks-slash-commands
- [ClaudeConnectors] Claude connectors list, Dec 2026: https://mcpserverdevelopment.com/guides/claude-connectors/
- [ClaudeConnectors2] Claude Google connectors guide, checked 12 Dec 2026: https://thepracticalbot.com/claude-connectors-gmail-calendar-drive/
- [AntiLlms] Google Antigravity official docs index: https://antigravity.google/llms.txt
- [AntiGuide] Antigravity full guide (May 2026, models since updated): https://www.rafalsarniak.com/en/articles/antigravity-full-guide-to-googles-ai-agent-ide/
- [AntiReview] Google Antigravity review, checked Oct 2026: https://agentsai.fyi/agents/google-antigravity
- [AntiPricing] Antigravity pricing/quota, 19 Dec 2026: https://www.turboai.dev/blog/antigravity-cli-pricing-guide
- [AntiPricing2] Antigravity Free vs Pro vs Ultra, checked 12–22 Dec 2026: https://thepracticalbot.com/antigravity-free-vs-pro-vs-ultra/
- [AntiPricing3] Antigravity pricing 2026 incl. Dec-1 quota reports: https://www.layer3labs.io/guides/google-antigravity-pricing
- [GeminiCliCompare] Gemini CLI vs Claude Code after Antigravity CLI, checked 6 Dec 2026: https://vicoa.ai/blog/gemini-cli-vs-claude-code
- [GeminiCliCompare2] Gemini CLI vs Claude Code, checked 8 Dec 2026: https://fabricator.sh/blog/gemini-cli-vs-claude-code/
- [Gemini4] Google blog, AI announcements Nov 2026 (Gemini 4 Neon/Carbon/Hydrogen): https://blog.google/innovation-and-ai/technology/ai/google-ai-updates-november-2026/
- [Gemini4b] Gemini complete guide, checked 11 Dec 2026: https://zakariaelahbabi.com/en/google-gemini-guide/
- [Gemini4c] Gemini 4 Neon vs Carbon vs Hydrogen pricing, 28 Dec 2026: https://technosports.co.in/gemini-4-neon-vs-carbon-vs-hydrogen-pricing/
- [GeminiAds] Gemini can pause Google Ads campaigns, Dec 2026: https://marketerfinds.com/news/gemini-google-ads-campaign-changes
- [GeminiAds2] Google Ads inside Gemini, read 22 Dec 2026: https://szymaniakdigital.co.uk/google-ads-connected-inside-gemini/
- [GeminiAds3] Gemini Ads + Analytics Ask Advisor/Trends, 28 Dec 2026: https://carrollconsultingservices.com/blog/2026-12-28-gemini-can-now-pause-google-ads-campaigns-while-ask-advisor-adds-trends
- [GeminiBiz] Gemini agent for business, 9 Dec 2026 rollout: https://garcai.com/en/ai-marketing/blog/gemini-agent-business-marketing
- [GrokPricing] Grok pricing Dec 2026 (X Subscription, API), checked 22 Dec 2026: https://freakyjolly.com/grok-pricing-supergrok-api/
- [GrokPricing2] Grok pricing Oct 2026 (X Subscription launch): https://grabaicredits.com/en/pricing/grok-pricing
- [GrokPricing3] Grok plans Dec 2026, read 23 Dec 2026: https://openai.com.tr/blog/grok-plans-supergrok-price/
- [GrokBuildGuide] Grok Build pricing/setup, rechecked 15 Dec 2026: https://datalatte.pro/blog/grok-build-xai-pricing-and-setup-2026
- [GrokBuildCompare] Grok Build vs Claude Code, updated 24 Dec 2026: https://www.turboai.dev/docs/compare/grok-build-vs-claude-code
- [GrokBuildRename] Cursor is now Grok Build — config loaders, rechecked 8 Dec 2026: https://noteheld.com/guides/cursor-is-now-grok-build
- [GrokXSearch] xAI provider / Agent Tools API (web_search, x_search): https://www.promptfoo.dev/docs/providers/xai/
- [GrokXSearch2] X Search tool via xAI Responses API: https://jaykv.github.io/docs/hermes/user-guide/features/x-search/
- [AgentsCompat] AGENTS.md compatibility chart, checked 7 Dec 2026: https://codetrendy.com/blog/agents-md-compatibility-chart-coding-agents
- [AgentsCompat2] CLAUDE.md vs AGENTS.md, docs read 27 Dec 2026: https://www.ghzcreative.ai/blog/claude-md-and-agents-md
- [AgentsCompat3] AGENTS.md vs CLAUDE.md vs GEMINI.md, Dec 2026: https://practicedepth.com/blog/agents-md-vs-claude-md-vs-gemini-md
- [MX] AI prices in Mexico, App Store MX, 22 Dec 2026: https://ceronauta.com/guias/precios-ia-mexico/
- [MX2] Claude vs Gemini prices ES/MX, checked 4 Dec 2026: https://geotoolbox.ai/es/blog/claude-vs-gemini
- [MX3] AI plan prices by country, Nov 2026: https://esiagato.com/rankings/comparador-planes-ia-por-pais
- [FX] USD/MXN ~19.90 on 2026-12-29: https://www.morningstar.com/news/dow-jones/202612294733/dollar-gains-002-to-198980-mexican-pesos-data-talk
