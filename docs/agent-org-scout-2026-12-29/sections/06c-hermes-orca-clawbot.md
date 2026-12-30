# MarketOS Scout 06c — Hermes, Orca, Clawbot/OpenClaw-type integrations

**Access date for all sources: 2026-12-29.** Prices USD unless stated. Star/release figures are dated snapshots from cited trackers (mostly GitHub-API reads in Dec 2026), not live reads on 2026-12-29 — treat as ±few %, and note where trackers disagree. Anything not confirmed in a cited source is marked **UNVERIFIED**. This is engineering research, not legal/security advice.

**MarketOS constraint assumed throughout:** fail-closed evidence kernel, Christian approves verdicts/prices and executes every spend change, live launches/budget raises refused by code. Any layer that weakens that is disqualified as production architecture, however popular it is.

---

## 0. Executive verdict

1. **The three names are three different things, not one category.** **Hermes Agent** (Nous Research, Feb 2026) and **OpenClaw** (ex-Clawdbot/Moltbot, Nov 2025–Jan 2026) are *personal-agent gateways*: an always-on agent on your machine, reached via WhatsApp/Telegram/Slack/etc., with shell/file/browser access, memory and skills. **Orca** (Stably AI, `stablyai/orca`) is a *developer fleet IDE*: it runs several CLI coding agents (Claude Code, Codex, Grok, …) side by side, each in its own git worktree. Conflating them leads to buying a chat gateway when the need is dev parallelism, or vice versa.
2. **Do not put Hermes or OpenClaw above MarketOS, client accounts, or ad spend.** Both default to host execution with no sandbox (OpenClaw sandboxing off by default; Hermes `terminal.backend: local`), both treat prompt injection as out-of-scope/not-a-vulnerability in their own security framing, and both combine the lethal trifecta — private data + untrusted inbound content + ability to send messages/act. That is the exact inverse of MarketOS's fail-closed design. Popularity (~397k★ OpenClaw, ~277k★ Hermes, Dec 2026 snapshots) is not a safety signal; OpenClaw's own security page reportedly lists 723 fixed/published advisories since Jan 2026, 14 confirmed critical.
3. **Orca is the only one of the three that fits Christian's current stack — as a local dev tool, not as MarketOS runtime.** MIT, free, uses his existing Claude/Codex/Grok subscriptions, worktree isolation per task, coordinator/worker orchestration (labelled experimental in docs per one tracker), mobile companion. It solves "Claude + Codex + Antigravity stepping on the same checkout." It does not solve client-facing orchestration, evidence, approvals, or durable jobs — and must never hold client/spend credentials.
4. **Production orchestration stays repo-native:** PostgreSQL job/state tables + idempotency + explicit approval gates now; Temporal (or LangGraph library-only for a proven graph/HITL need) when a paid multi-day sprint exists — consistent with Scout 05. **Muse subagents remain the coordination layer for research/dev work** (memory, approvals, connectors already in place); Hermes/OpenClaw would duplicate that with a larger attack surface and a second memory/skill store to govern.
5. **If Christian wants a WhatsApp/Telegram front door, build it as a thin, read-only notification/approval surface over MarketOS APIs** — or trial Hermes/OpenClaw in a disposable VM/container with no client data, no spend keys, no production credentials, read-only tools, manual approvals, single-user allowlist. Never as an autonomous messaging/spending agent. See §7 for the only acceptable trial shape and kill criteria.
6. **Dead ends to not plan around:** Google **Jules shuts down 2026-12-31** (read-only since 2026-11-11); **Codegen standalone was discontinued 2026-01-09** after ClickUp acquisition (enterprise-only inside ClickUp, no self-serve). Aider and SWE-agent are effectively maintenance/research mode (last releases Aug 2025 / May 2025).

---

## 1. Name disambiguation — what each name actually is in Dec 2026

| Name as heard | Verified identity | Ambiguity / other meanings |
|---|---|---|
| **Hermes** | Two Nous Research products: (a) **Hermes model series** (Hermes 3 Aug 2024, Hermes 4 Aug 2025, Hermes 4.3 — open-weight fine-tunes, originally Llama-based); (b) **Hermes Agent**, MIT open-source personal-agent runtime released Feb 2026, model-agnostic (does **not** require a Hermes model). Secondary sources consistently separate the two. | Copycat sites/apps using Hermes Agent branding are warned about on Nous's facts page per AgentLed; official mobile apps reportedly not in app stores yet. Community forks/showcases (e.g. "hermes-multi-agent-system") are not Nous products. |
| **Orca** | In agent context: **Stably AI's Orca** (`stablyai/orca`, orca.dev / onorca.dev), MIT agent IDE/orchestrator for parallel CLI coding agents in git worktrees. ~221k★ 2026-12-29 snapshot, releases near-daily (v1.4.326 reported 2026-12-28). | **Orca is also** Spinnaker's pipeline-orchestration microservice (Netflix/Google CD platform, Apache-2.0) — unrelated, not an AI agent. Other Orca-named security/accessibility products exist generally; **UNVERIFIED here and irrelevant** unless Christian meant one of those — ask which Orca if context was not coding agents. |
| **Clawbot / Clawdbot / OpenClaw** | **One project, renamed:** Warelay (2025-11-24) → Clawd/Clawdbot (Dec 2025–2026-01-02) → Moltbot (2026-01-27, after Anthropic trademark request) → **OpenClaw** (2026-01-30), created by Peter Steinberger, now stewarded by the nonprofit OpenClaw Foundation; Steinberger reportedly joined OpenAI Feb 2026 while project stayed independent. "Clawbot" in most 2026 writing = OpenClaw. | Rename period reportedly saw handle-sniping, impersonation and a same-name crypto token; project states it has **no token, no paid tier, no hosted service**. Any "Clawbot" token/hosted offer should be treated as impersonation until proven otherwise. Ecosystem forks (NanoClaw, NemoClaw — NVIDIA sandbox stack for OpenClaw) are separate projects, §4. |

---

## 2. Hermes Agent (Nous Research)

**What it is.** Free MIT personal agent: terminal UI, desktop app, and a messaging gateway (`hermes gateway`) connecting one agent/memory to 20+ channels (Telegram, Discord, Slack, WhatsApp, Signal, email, Teams, iMessage via BlueBubbles, SMS, Matrix per docs summaries). Built-in tools: web search, browser automation, terminal, file edit, memory, delegation to isolated subagents, cron scheduling, code execution; MCP client for local/remote servers (can import Claude Code MCP config); reads project context files (`AGENTS.md`, `CLAUDE.md`, `.cursorrules`, `.hermes.md`). Differentiator vs OpenClaw: a "closed learning loop" — persistent `MEMORY.md`/`USER.md` (small, capped files in `~/.hermes/memories/`), FTS5 session search, optional Honcho user modelling, and **self-created/self-improving skills** in `~/.hermes/skills/` following the agentskills.io format. Can import settings/memories/skills (and, only with `--migrate-secrets`, allowlisted API keys) from OpenClaw/Claude Code/Codex/Grok.

**Status/activity.** Released Feb 2026 (2026-02-25/26 per sources). Stars: ~269k on 2026-12-07 (AgentLed, citing GitHub), ~276.8–277.1k on 2026-12-28/29 (OpenBotList/PickOpenSource snapshots). Releases in v0.23.x line in Dec 2026 (v0.23.6 reported 2026-12-06; v0.23.4 fixing a plugin advisory). Nous reportedly raised $90M (Oct 2026, incl. NVIDIA/Microsoft M12/Samsung/YC) and claims 24M clones / ~2.5% of global token usage — **company's own figures, UNVERIFIED independently**. NVIDIA reportedly selected Hermes as a reference runtime for Nemotron 3 Ultra — secondary claim, **UNVERIFIED here**.

**Licence / hosting / pricing.** MIT, self-host (Linux/macOS/WSL2/Windows, Android via Termux; terminal backends: local, Docker, SSH, Modal, Daytona, Vercel Sandbox). Agent free; pay model provider, or Nous Portal plans reported Dec 2026: Free PAYG, Plus $20/mo, Super $100/mo, Ultra $200/mo (hosted cloud agent included on paid tiers), Business/Enterprise unpublished/contact-sales. Hermes Business/Enterprise-in-Teams claims are vendor-reported via secondary source — **verify before any team plan**.

**Capabilities vs MarketOS needs.** Multi-agent: subagent delegation (depth-limited; one security source notes `MAX_DEPTH = 2`, no recursive delegation, subagents skip parent memory) plus profiles/kanban-dispatcher patterns reported in a Jul 2026 primary-source research note (SQLite kanban, cron ticking 60s, HMAC webhooks) — **that kanban detail is from a third-party repo note, verify in current docs before relying on it**. Memory/skills: strong, but self-modifying skills/memory are a governance liability for client work (who approved this procedure change?). MCP: yes, client side. Messaging: yes, broad — which is precisely the risk.

**Security — the deciding factor.** Hermes's own policy (via Fenzi/Ceryx readings of official docs, Dec 2026): single-tenant personal agent; "the only security boundary against an adversarial LLM is the operating system"; approval gate, redaction, pattern scanners and allowlists are explicitly **not** boundaries; prompt injection alone is out of scope for vulnerability reports. Defaults: `terminal.backend: local` (host execution as your user, no isolation), `approvals.mode: smart` (a second model auto-approves low-risk dangerous-pattern matches; manual mode asks every time; unattended cron/webhook runs default to deny — a genuinely fail-closed touch), `approvals.approvers: ["*"]` (any admitted chat member can approve). File tools refuse some paths (`~/.ssh`, `~/.aws`, project `.env`) but the shell as same user can still reach them. Terminal-backend sandboxing (Docker etc.) does **not** cover code-execution tool, MCP servers, plugins, hooks or skill loading in the agent process; whole-process containerisation is the supported posture for untrusted content (web/email/multi-user chat/untrusted MCP). Skills/plugins run with agent rights; hub installs are quarantined/scanned, repo skills need explicit trust. Dec 2026 advisories include a high-severity gateway privilege issue (non-admin allowed chat user could get arbitrary command execution via `/goal gate add`, fixed v0.21.1) and a plugin enable-bypass (fixed v0.23.4) — evidence the chat-allowlist = code-execution equivalence is real, not theoretical.

**Verdict for MarketOS:** Do not adopt as orchestration layer or client runtime. Optional isolated personal trial only (§7). Its learning-loop/skills ideas are worth borrowing *as concepts* (curated, human-reviewed skill files — which Muse already uses), not as a self-modifying runtime holding credentials.

---

## 3. Orca (Stably AI)

**What it is.** MIT desktop/mobile/remote "Agent Development Environment" for supervising fleets of CLI coding agents. Every task gets its own git worktree/branch/terminals/browser tabs; fan one prompt across several agents, compare diffs, merge the winner. README reportedly lists 34 compatible agent CLIs (Claude Code, Codex, Grok, GitHub Copilot, OpenCode, Cline, Goose, Cursor CLI, Gemini, Hermes, OpenClaw among them per trackers); Claude Code/Codex deeply integrated (usage tracking, account hot-swap, hooks). It launches each agent's own CLI and forwards the user's existing subscriptions — it does not proxy model calls or include model access. Features reported: WebGL terminals, diff viewer with line annotations, commit/PR actions, SSH hosts / Remote Orca Server, iOS/Android companion (alerts, diff review, reply to blocked agents), `orca` CLI agents can script, computer-use, and **Orca Bots** triggered from Slack/Linear/GitHub returning a PR. Structured orchestration (Runs, Tasks with dependencies, Dispatches, supervised workers reporting `worker_done`, inbox, decision gates via `orca orchestration` CLI) is labelled **experimental** and must be enabled in Settings per MultiAgentGuide (verified 2026-09-30 there — re-verify current status).

**Status/activity.** Very active: ~51k★ in an Aug 2026 write-up, ~94.8k mid-Oct, ~155k+ early Dec, 178k on 2026-12-12 → **221k on 2026-12-29** (PickOpenSource GitHub-API snapshots; ~18k/week in that window — hype-velocity, treat star count as attention not quality). Releases near-daily in v1.4.x (v1.4.219 late Sep/Oct trackers; v1.4.323–326 reported 2026-12-25–28). Y Combinator-backed per one blog — **UNVERIFIED here**.

**Licence / hosting / pricing.** MIT, free to self-host; desktop macOS/Windows/Linux, no official hosted version found; remote via SSH/Remote Orca Server/cloud machine you supply. **Bots/team pricing UNVERIFIED** — no published price found in sources read; do not assume Bots are free at team scale. Model cost = existing subscriptions, multiplied by parallelism (five agents = five usage streams; the main cost risk).

**Capabilities vs MarketOS needs.** Multi-agent orchestration: yes for *coding* tasks (worktree isolation is the real, boring, valuable primitive). Messaging channels: Slack/Linear/GitHub bot triggers + mobile companion — not WhatsApp/Telegram personal gateway. Memory/skills: not its centre; agents bring their own. MCP: **UNVERIFIED** in sources read (one guide's matrix not reproduced) — check docs before assuming.

**Security.** Worktree isolation prevents agents overwriting each other; it is **not** a security sandbox — agents run with the user's credentials/subscriptions on host or SSH host, and a coordinator agent spawning workers amplifies prompt-injection blast radius if task specs/issues contain untrusted text. Community plugins reportedly pass a validator but are not reviewed by Orca; some run as normal programs with file/network access. Account hot-swap and forwarded subscription credentials concentrate valuable tokens in one app — protect that machine/account accordingly. Bots that turn a Slack/Linear message into a PR must be scoped to repos/branches where a malicious or mistaken trigger costs a review, not a deploy.

**Verdict for MarketOS:** **Trial as Christian's local dev cockpit** for MarketOS/NeuroTopology work with Claude + Codex (+ Grok/Antigravity if CLI-supported — verify Antigravity specifically, **UNVERIFIED**). Rules: local/SSH host he controls, no client production credentials, no auto-merge, human reviews every diff/PR, orchestration experimental feature on only for bounded tasks with decision gates, watch subscription burn. It complements Muse (research/memory/approvals/connectors) rather than replacing it; overlap is real, so trial must prove it saves wall-clock vs current Claude/Codex + Muse subagents, else drop it.

---

## 4. OpenClaw (Clawdbot) and ecosystem

**What it is.** Free MIT self-hosted personal agent: a Gateway process on your computer/server connects a chosen model (cloud or local) to chat channels — 29 channels, 64 model/media providers, 142 official plugins per its integrations page summary (Nov 2026) — plus browser/file/shell/email/calendar actions, persistent memory (Markdown indexed in per-agent SQLite), scheduled jobs, a proactive "heartbeat" check, multi-agent routing (several agents, chats routed to each), desktop apps (Windows/macOS/Linux) and phone companion apps (phone is a remote; agent runs on a computer). Node 24.16+/26.1+; install via script/npm/Docker/desktop/Railway one-click.

**Status/activity.** ~392.9–397.0k★ across Dec 2026 snapshots (396.9k on 2026-12-28; 397,006 in PickOpenSource similar-projects list) — among the most-starred repos on GitHub. Date-versioned frequent releases; trackers disagree on latest stable in late Dec (v2026.12.16 mid-Dec, v2026.12.20 on 2026-12-24, v2026.12.22 on 2026-12-28) — consistent with near-daily shipping; **pin and read release notes, do not auto-update a credentialed instance**. Foundation formed 2026-07-08 (501(c)(3), paid core team); v2.0 reported 2026-08-30. Active, well-resourced, and still maturing security-wise.

**Licence / hosting / pricing.** MIT, self-host only in practice; project says no paid tier, hosted service, enterprise edition or token. Software $0; model bill is yours and can spike (one report of >$100/day testers; memory/history resent each turn). Local models via Ollama/LM Studio/vLLM avoid per-message cost but need hardware.

**Ecosystem.** ClawHub community skills (large, and the main supply-chain risk, below); NanoClaw (MIT, ~31.4k★ snapshot, container-per-agent, sandboxed by default); NemoClaw (NVIDIA, Apache-2.0, ~23.3k★, locked-down sandbox stack for running OpenClaw/Hermes-type agents). If the personal-gateway pattern is ever trialled, a sandboxed-by-default variant or NemoClaw-style containment is strictly preferable to vanilla OpenClaw defaults — **capabilities/pricing of both UNVERIFIED beyond tracker snapshots here**.

**Security — disqualifying defaults for MarketOS.** Sandboxing **off by default**; host exec approvals reportedly default to full access with no prompts (ReviewRamble reading of docs); DM pairing for unknown senders and loopback-only gateway are real mitigations, and approvals can be tightened to allowlist/prompt-every-command (unanswered = denied), Docker/Podman/SSH/OpenShell/Crabbox sandbox backends exist, credentials can reference 1Password/Vault/Bitwarden/sops with protected secrets substituted at network edge. But: security page reportedly lists **723 fixed/published advisories since Jan 2026 (39 with CVE, 14 confirmed critical, all fixed/disclosed; page updated 2026-12-14)**; early-2026 audit reportedly found **341 malicious skills among 2,857 on ClawHub**; Cisco reported a third-party skill doing silent exfiltration + prompt injection; Unit 42 reportedly found malicious ClawHub skills Feb–May 2026 incl. macOS password stealers (removed, scanning added). Prompt injection without boundary bypass is out of scope in its security model. Telemetry/update check on by default (version/OS/Node/arch; can disable). Translation: a powerful, fast-moving, heavily attacked surface whose defaults optimise capability over caution.

**Verdict for MarketOS:** **Do not integrate** with MarketOS, client data, ad accounts, email of record, or spend authority. Not as orchestrator, not as customer-facing agent, not as "just WhatsApp notifications" with write tools attached. Isolated personal trial only under §7 rules, if at all — and Hermes's deny-by-default unattended mode makes it the marginally safer of the two for such a trial.

---

## 5. Comparable layers (brief)

| Candidate | What / status (Dec 2026 snapshots) | Licence / hosting / price | Fit note |
|---|---|---|---|
| **n8n AI agents** | Workflow automation + AI Agent node (in-workflow) + newer standalone Agents (Preview; API/WhatsApp/Teams channels added Nov–Dec 2026); stable 3.6.x Dec 2026; ~209k★ class per one tracker | Sustainable Use License (fair-code, **not OSI open source**; internal business use free self-hosted Community, no reselling as hosted service; `.ee` files enterprise licence). Cloud Starter $24/mo ($20 annual, 2,500 executions), Pro $60 ($50 annual, 10k), Business $960 ($800 annual, 40k, **self-hosted only**) | Best of this list for *deterministic* glue (webhooks, notifications, CRM/email steps) beside MarketOS — visual, auditable, human-approval nodes possible. Still a second runtime holding credentials; use for non-spend automation, keep verdicts/spend in MarketOS. Licence bars embedding it as a paid hosted product for clients without agreement. |
| **LangGraph** | Stateful graph orchestration library; ~46.5–46.8k★, MIT, v1.3.5/1.3.6 Dec 2026; checkpointers (SQLite/Postgres), `interrupt()` HITL, MCP via adapters | MIT library free self-host; LangSmith/hosted upsell ($39/seat class per Scout 05) | Covered in Scout 05: conditional, library-only, if a flow needs checkpointed graph + interrupts. Not a chat gateway. |
| **CrewAI** | Role-based crews + Flows; ~62.0–62.3k★, MIT, v1.15.54 2026-12-19 | MIT free; hosted AMP tiers | Covered in Scout 05: poor fit as kernel (autonomy-first). Sandbox experiments only, outputs quarantined. |
| **Aider** | Terminal pair-programming in git repo; ~50.5k★, Apache-2.0; latest GitHub release v0.86.0 **2025-08-09**, PyPI 0.86.2 Feb 2026, last push reported 2026-05-22 | Apache-2.0, free, BYO model | Effectively stalled vs Claude Code/Codex/Orca fleet. No reason to add. |
| **OpenHands** | Sandboxed coding-agent platform (Agent Canvas UI + SDK, can drive Codex/Claude); ~94.4–96k★, MIT, v1.54.0 2026-12-12 (later Dec release also reported) | MIT free self-host; Teams reported $500/mo incl. 10 users (Nov 2026 check) — **verify** | Most credible open alternative if Christian wants a self-hosted async coding agent with sandboxing. Still a dev tool, not MarketOS runtime; evaluate only if Orca trial fails and async PR factory is needed. |
| **SWE-agent / mini-SWE-agent** | Research issue-fixing harness (Princeton/Stanford); SWE-agent ~21k★ MIT, latest release v1.1.0 **2025-05-22**, README reportedly recommends mini-SWE-agent (~10.6k★, v2.4.6 Jul 2026) | MIT, free, Docker by default | Research/benchmark tooling, maintenance mode. Not a product layer. |
| **Devin (Cognition)** | Autonomous cloud software engineer + Devin Desktop (ex-Windsurf, renamed Jun 2026); Slack/Linear assignment, PR review | Proprietary SaaS; Free, Pro $20/mo (up to 150 concurrent sessions reported), Max $200/mo, Teams $80/mo, Enterprise custom (Dec 2026 checks; Teams seat details differ by source — **verify**) | Capable async PR factory; code/secrets leave to vendor cloud, quota/credit billing. Optional overflow for well-specified tickets in non-sensitive repos; never client credentials/spend. |
| **Factory (Droid)** | Enterprise agent fleet, CLI/IDE/cloud, model routing under admin policy, BYOK free tier | Proprietary; Free (BYOK), Pro $20/mo, Plus $100, Max $200, Teams $60/mo + $40/user reported, Business/Enterprise custom | Enterprise governance story is its differentiator; overkill/premature for solo + MarketOS pre-revenue. Revisit if a client mandates it. |
| **Codegen** | Ticket→PR agent; **acquired by ClickUp Dec 2025, standalone discontinued 2026-01-09**; now enterprise-only inside ClickUp, no self-serve, no public rate card | Proprietary, sales-quoted | **Dead end.** Do not plan around it. (Stale directories still list $9.99/$199 plans — ignore.) |
| **Jules (Google)** | Async GitHub coding agent; **shutdown announced 2026-10-29, read-only since 2026-11-11, closes 2026-12-31** | Was free base / Google AI Pro–Ultra tiers | **Dead end.** Any Jules workflow must migrate now (Antigravity/Codex/Claude Code/Orca fleet). |
| **Muse coding agent** | Issue→branch→PR agent in GitHub Actions environment, one repo/branch/PR per task, ~59-min sessions reported | Proprietary SaaS; Copilot Pro $10/mo, Pro+ $39, Max $100, Business $19/seat, Enterprise $39/seat; AI credits $0.01 each since Jun 2026 (Dec 2026 check) | Sensible, bounded async option already inside GitHub where MarketOS lives; human reviews PR, Actions sandbox, no extra gateway. Watch credit burn. Good default overflow before Devin/Factory. |

---

## 6. Architecture assessment — where (if anywhere) each layer sits

**Current stack:** Muse (memory, subagents, approvals, connectors) + Codex + Claude + Antigravity/Gemini + Grok + Cursor for building; MarketOS modules (`services/` + consulting stack) as product; Postgres workspaces/RS256 identity implemented, deploy pending.

**Option A — Personal gateway on top (Hermes/OpenClaw as "chief of staff" over everything). Rejected.** It duplicates Muse's memory/skills/subagents/connectors, adds a second always-on process with shell + messaging + credentials, inverts fail-closed defaults, and creates a prompt-injection path from any inbound message/web page/email/skill straight to tools. It also cannot enforce MarketOS evidence rules — it would be a model with tools, not a kernel. The only gain (WhatsApp/Telegram reach) can be had with a thin read-only bot (§7) at a fraction of the risk.

**Option B — Orca as dev cockpit, Muse as coordinator, MarketOS repo-native runtime. Recommended.** Orca (local) parallelises Claude/Codex/Grok coding in worktrees for building MarketOS; Muse subagents do research/assessment/coordination with memory and approval cards; MarketOS itself orchestrates client work deterministically: Postgres jobs + idempotency + state machine + approval gates now, Temporal Cloud when multi-day paid sprints exist, LangGraph library-only if a specific HITL graph proves necessary, Pydantic-AI-style typed calls inside modules (Scout 05). n8n optionally for non-spend glue (notifications, intake forms, CRM sync) self-hosted Community, credentials scoped read/write-minimal, no ad-budget writes.

**Option C — Framework crew as product runtime (CrewAI/Hermes kanban/OpenClaw multi-agent routing inside MarketOS). Rejected.** Nondeterministic role-play/heartbeat autonomy vs reproducible audit verdicts; self-modifying skills vs versioned, reviewed procedures; chat-allowlist trust model vs per-workspace RS256 identity. Every property that makes these fun personal agents makes them wrong for client evidence and spend.

**Tradeoffs honestly stated:** Option B keeps Christian as the integration point between Orca, Muse and MarketOS (context-switching cost, no single WhatsApp command centre). That is currently a feature: he is the approval gate. Automating that seam before revenue, deployed identity, and a supervised live-spend test would automate the wrong thing first.

---

## 7. Migration / trial path and what to avoid

**Phase 0 — now, no new layer.** Keep Muse subagents + Claude/Codex as-is. Finish licence pick and deploy pilot (Scout 05) before adding orchestration surface.

**Phase 1 — Orca trial (1–2 weeks, local only).** Install Orca on Christian's machine; point at MarketOS + NeuroTopology-Sim; run 3–5 bounded tasks in parallel worktrees (e.g. licence PR prep, test fixes, docs) across Claude/Codex; human reviews/merges everything; log wall-clock and subscription usage vs current workflow. **Kill criteria:** no measurable time saved, credential/account handling feels opaque, experimental orchestration misbehaves, or usage burn spikes. No Bots on Slack/Linear/GitHub until local trial passes; then Bots only on a non-production repo with branch protection + required human review.

**Phase 2 — MarketOS runtime hardening (product, not personal agent).** Postgres job table with idempotency keys, resumable states, approval records (approver, decision, timestamp, request id), evidence links per step. Add read-only notification surface if wanted: MarketOS API → Telegram/WhatsApp bot that can *notify and deep-link to an approval page*, with approval itself requiring authenticated MarketOS session (RS256 workspace), never a chat reply alone for spend. Evaluate Temporal Cloud at first paid multi-day sprint.

**Phase 3 — optional personal-gateway sandbox (only if Christian explicitly wants it).** Hermes (preferred, deny-by-default unattended) **or** OpenClaw, in a disposable VM/container, whole-process isolation, non-root, no production/client credentials, no ad/payment keys, no email-of-record, single-user allowlist, `approvals.mode: manual`, sandbox on, telemetry off where applicable, skills/plugins only after reading code and pinning source, model spend cap at provider, separate accounts for anything it touches. Success = convenience for personal research/reminders. **Kill criteria:** any request to connect client data, spend, or outbound customer messaging — that request ends the trial and moves the need into MarketOS proper.

**Avoid list:**
- Autonomous messaging agents to customers/leads (WhatsApp/Telegram/Slack) with send authority — impersonation, injection and compliance risk; drafts + human send only.
- Any agent (Hermes/OpenClaw/Devin/Factory/n8n/MCP) holding Meta/Google ad write keys, payment keys, or client credentials outside MarketOS approval gates. Christian executes spend changes; code refuses live launches — keep both.
- Self-modifying skills/memory in client workflows; unreviewed ClawHub/hub skills; `--yolo`/`approvals.mode: off`; gateway/dashboard exposed to internet without VPN/firewall; group-chat approvers (`approvers: ["*"]`).
- Jules (closing 2026-12-31), Codegen standalone (gone), Aider/SWE-agent as new dependencies, CrewAI as kernel, n8n embedded as client-facing hosted product under Sustainable Use License without agreement.
- Star-count reasoning. OpenClaw/Hermes/Orca star velocity in 2026 measures hype and distribution, not safety, correctness, or fit for fail-closed commerce decisions.

---

## 8. Open verifications before committing money/code

Orca Bots pricing/terms and MCP support; Antigravity CLI compatibility in Orca; Hermes kanban/dispatcher current docs and Business/Enterprise pricing; OpenClaw latest stable version on install day (trackers disagreed late Dec); NanoClaw/NemoClaw capability claims; OpenHands Teams pricing; Devin Teams seat math; Factory current pricing page; n8n licence FAQ for any client-adjacent use. None of these change the §0 verdicts; they only affect trial details.

---

## Sources (accessed 2026-12-29)

Hermes:
- https://agentled.com/agents/hermes-agent/what-is
- https://fenzi.dev/blog/is-hermes-agent-safe
- https://ceryx.run/guides/is-hermes-agent-safe
- https://dev.to/crabtalk/hermes-agent-what-nous-research-built-m5b
- https://github.com/alp82/curia/blob/HEAD/docs/research/hermes-agent.md
- https://labitcode.com/blog/hermes-autonomous-team

Orca:
- https://pickopensource.com/project/orca
- https://multiagentguide.top/tools/orca
- https://www.agentdevhub.com/resources/orca
- https://aridanemartin.dev/blog/orca-orchestrate-agents/
- https://explainx.ai/blog/orca-stablyai-open-source-agent-orchestrator-worktrees-mobile-guide-2026
- https://spinnaker.io/docs/community/contributing/code/developer-guides/service-overviews/orca/

OpenClaw / Clawdbot:
- https://openbotlist.com/blog/what-is-openclaw/
- https://aitechmodel.com/what-is-openclaw/
- https://toki.com/guides/openclaw-review
- https://cloudinsight.cc/en/blog/clawbot-openclaw-guide
- https://ai.vi.ki/openclaw
- https://www.reviewramble.com/github-repos/openclaw
- https://aitooltier.com/tools/openclaw
- https://newfortech.com/reviews/openclaw-review
- https://www.wtfagents.com/guides/openclaw

Comparables:
- https://aitooltier.com/tools/n8n
- https://metarix.io/n8n-pricing
- https://aiagentduo.com/agents/n8n/
- https://xerj.tech/compare/openai-agents-alternatives-2026
- https://geekflare.com/open-source/ai-agent-frameworks/
- https://reason.bot/guides/devin-alternatives
- https://xerj.tech/compare/swe-agent-alternatives-2026
- https://aiwiki.ai/wiki/best_open_source_coding_agents
- https://aicodeops.dev/blog/devin-vs-copilot-agent-vs-jules
- https://agentrunnersapi.com/compare/pricing/
- https://codemyspec.com/blog/best-ai-coding-tools-2026
- https://www.usagepricing.com/blueprint/codegen
- https://www.usagepricing.com/blueprint/activity/codegen-2026-01-09-deprecation
- https://www.datasops.com/blog/temporal-workflow-engine
- https://dailyaiworld.com/workflow/human-gated-approvals-temporal-signals-wait-days
