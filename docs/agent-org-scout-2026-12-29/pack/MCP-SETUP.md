# MCP-SETUP.md — Shared MCP config plan for the MarketOS agent org

**Status:** local plan only. Nothing here has been installed, connected, or tested against a live account. Do not copy any of this into the MarketOS repo until Christian approves it (see `RISKS-AND-GATES.md` for the licence and #624 gates that come first).
**Sources:** `~/workspace/marketos-external-leverage-scout-2026-12-29.md` and scout sections `00-repo-state.md`, `03-ads-analytics.md`, `05-orchestration-infra-oss.md`, `06a-codex-cursor.md`, `06b-claude-antigravity-grok.md` (all accessed 2026-12-29). Anything the scout did not confirm is marked **[UNVERIFIED]**.
**FX used for MXN estimates:** ~19.90 MXN/USD (2026-12-29 reference rate in scout). Estimates only, before tax/fees.

## 0. The one rule everything else hangs on

MarketOS is fail-closed: `live_action_approved()` in `backend/risk/gate.py` hard-returns `False`, so live spend is impossible by construction today, and the only proposed change (#624 operator grant) is draft/on hold. **MCP must not become a side door around that.** An MCP server with a write token is spend authority, no matter how sandboxed the agent holding it is. Therefore:

1. **Read-only by default.** Every server starts read-only, in a research profile, with the narrowest token that works.
2. **Write servers are never in any agent profile.** Pack `AGENTS.md` §2.7 governs: no ad-account, supplier-order, or payment MCP tokens in any agent config, ever. The `operator-gated` profile in §2 is therefore **not an agent profile** — it is Christian's own manual session, and connecting a write-capable server even there requires his explicit decision amending that rule for a named task (see `RISKS-AND-GATES.md` §2). Until then: Meta MCP read-only or unconnected, Christian executes in Ads Manager.
3. **No agent executes a spend change.** Agents propose (paused draft, exact budget, evidence); Christian unpauses / raises / orders. This matches the org design and Meta MCP's paused-by-default creation.
4. **MCP is an assistant tool protocol, not MarketOS's backend.** MarketOS product code keeps using its own adapters (`meta_ads_client.py`, `shopify_client.py`, `suppliers.py`); MCP feeds agent-run audits and evidence gathering. Do not architect client-facing runtime on MCP (scout 05 §3).
5. **Prompt-injection surface is real.** Mixing servers (web content + write tools) is explicitly warned about by vendors (scout 05 §3); Antigravity has an unresolved indirect-prompt-injection report **[UNVERIFIED]** (scout 06b §2). Keep credentials out of browser-agent workspaces entirely.

## 1. Server roster

| # | Server | Class | What it is for in the org | Cost (scout, Dec 2026) | Evidence / caveat |
|---|---|---|---|---|---|
| 1 | **GitHub** | Read (write = PR/branch only, gated) | Repo state, PR review, issue/PR evidence for coordinator + reviewer roles | Included with GitHub account; official MCP server existence/endpoint **[UNVERIFIED in scout]** — verify current official server + OAuth flow before configuring | Christian already merges via Claude+Codex; GitHub connector in Muse is separate from agent MCP. Prefer fine-grained, repo-scoped, read-only token for research agents |
| 2 | **Google Ads MCP** (official, open source) | Read + guarded asset/label writes; **cannot** create/pause campaigns or change budgets/bids by design | Audit evidence: GAQL reporting on accounts Christian can access | Free; self-hosted (`googleads/google-ads-mcp`, Apache-2.0 per scout 05; scout 03 says check licence file before vendoring — run as-is, don't copy code). Needs Google Cloud project with Ads API access (Explorer→Basic, automated) | Safest ads server in the roster precisely because it cannot spend. Developer tokens sunset 2026-09-09 (scout 03) |
| 3 | **Google Analytics (GA4) MCP** (official) | Read-only by default; opt-in writes stay **off** | Independent evidence witness for every audit (sessions, conversions) | Free; GA4 standard free; Apache-2.0 (scout 05) | Label GA4 as one witness, not truth (consent modelling, thresholding) |
| 4 | **Meta Ads MCP** (official, hosted `mcp.facebook.com/ads`) | **Write-capable — gated** (campaigns, budgets, catalog, insights; new entities paused by default) | Read/diagnose for audits; paused-draft creation only under §5 gates | Free in open beta (reported, scout 03). Own-account via Business OAuth; managing other businesses needs App Review / Advanced Access on `ads_mcp_management` (reported) | Highest value, highest danger. Never connect a client ad account to a general assistant with write scope. Write-rule enforcement details **[UNVERIFIED]** (scout 05 §13) |
| 5 | **WinningHunter** (MCP + API in-plan) | Read (discovery only) | Ad/store discovery: find candidate products/angles for `product_research` | Basic $49/mo (~975 MXN), **Standard $79/mo (~1,572 MXN; ~$48/mo yearly after promo)** — ads DB reportedly unlocks at Standard; Enterprise $249. MCP/API capped per month (100/mo on Basic per one read) | Only ad-spy found selling agent MCP/API access. Vendor pages disagree on price/trial — **verify at checkout**. Spy sales figures are discovery hypotheses, **never audit evidence**. MCP caps + AI-use/export terms **[UNVERIFIED]** — trial-verify before any audit depends on it |
| 6 | **DataForSEO** (REST + open-source MCP) | Read (pay-per-task) | Trend/SERP/keyword evidence with citable query+timestamp | Pay-as-you-go, **$50 minimum top-up (~995 MXN one-time balance)**, no subscription; Trends ~$0.0027/task standard, ~$0.011 live; audit usage ~$10–50/mo at volume | Cheapest citable evidence in the stack; cents per audit. Non-SERP prices reportedly rose 20% on 2026-07-01 — re-check rates at top-up |
| 7 | **Shopify** | Fragmented — see caveat | Own-store Q&A (products/orders/inventory) for operator role; **not** the integration bus | Store plan is the cost: Basic $29/mo yearly / $39 monthly (~577–776 MXN), Grow $79 (~1,572 MXN). Claude connector/plugin: no extra fee (scout 05). Dev MCP = docs/schemas, no store data | Storefront MCP tools were removed, replaced by UCP endpoint; guides conflating surfaces are stale. MarketOS code uses GraphQL Admin API + webhooks directly. Verify which surface any claim refers to before configuring |
| 8 | **CJ Dropshipping** | **No official MCP verified** — REST API 2.0 | Live supplier quote (product + freight + fees, timestamped) for `unit_economics` | **Core free ($0/mo)**, pay product+shipping per order; optional memberships $15.99/$19.99/$59.99 — do not buy | API key → access token (180-day life per current docs), `CJ-Access-Token` header, **1 QPS** (cache/queue; fine for audits). If agents need it, wrap the *quote* endpoints in a local read-only MCP shim later; order creation is Red-tier (§5) and stays behind the spend gate with idempotency keys. Do not invent a CJ MCP endpoint |

**Budget reality check.** The full audit-ready research stack (WinningHunter Standard + DataForSEO usage + CJ $0 + Shopify) is ~US$120–210/mo ≈ **2,400–4,200 MXN/mo** — i.e. it would roughly double Christian's current ~2,000–2,500 MXN/mo AI-subscription spend, before a single audit is sold. One audit at 7,500–25,000 MXN covers it, but only after it sells. **Do not subscribe to the paid rows on spec.** Rollout order in §6 sequences free → one-time top-up → subscription only against a signed audit.

## 2. Profiles (who gets what)

Enable servers per role, not globally: every connected server costs context in every session and, for Codex, shared ChatGPT/Codex allowance (scout 06a §1.3). Three profiles:

| Profile | Servers enabled | Who / when |
|---|---|---|
| **`research-readonly`** (default) | GitHub (read), Google Ads, GA4, DataForSEO, WinningHunter (when subscribed), CJ quote shim (when built) | Research, economics, QA/evidence, coordinator agents. No write tool exists in the session, so no approval prompt can be fat-fingered into a spend |
| **`dev`** | GitHub (branch/PR write), Shopify Dev MCP (docs/schemas) | Claude Code / Codex / Grok Build coding sessions. PR-only merges; Christian merges; auto-approve (e.g. Cursor PR Routing) stays **off** |
| **`operator-gated`** (not an agent profile; off until Christian decides) | Meta Ads MCP (write), Shopify store connector (write) | Christian's own manual session only, named task, one account, session-scoped, added by hand and removed after — and only after his explicit decision under `AGENTS.md` §2.7 / `RISKS-AND-GATES.md` §2. No client account, ever, until Advanced Access + client contract exist. Default state: **not connected** |

## 3. Per-tool config locations and formats

One documented server list (this file) is the source of truth; each tool's config is generated/mirrored from it. When a server, token scope, or allowed-tool list changes, change it here first, then mirror.

| Tool | Config location | Format | Notes from scout |
|---|---|---|---|
| **Claude Code** | Project `.mcp.json` (repo root); user/local `~/.claude.json` | JSON, `mcpServers` map | Local CLI/Desktop/IDE share settings, `CLAUDE.md`, `.mcp.json`. Tool names load at start, schemas on demand. Put `research-readonly` servers in project `.mcp.json` **only if** the file contains no secrets (env-var references only, §4); operator-gated servers go in user scope, never committed |
| **Grok Build CLI** (`grok`) | Loads `.mcp.json`, `.cursor/mcp.json`, and `~/.claude.json` | JSON (Claude-compatible) | Reads Claude Code config with little migration — the shared `.mcp.json` covers Claude + Grok CLI. Hooks fail open unless `failClosed` is set — set it (see §5). Desktop vs CLI loaders diverge; verify with `grok inspect` what actually loaded |
| **Cursor / Grok Build desktop** | `.cursor/mcp.json` (project; schema for cloud agents **[UNVERIFIED]**) + dashboard/integrations for cloud | JSON, `mcpServers` map | Connecting a server grants **every** tool it exposes (official warning) — so per-server tool restriction matters most here. **Fail-open trap:** if MCP auth fails in an automation, the run continues *without* those tools — evidence agents must check tool presence at start and refuse to verdict if a required server is missing |
| **Codex** (CLI / IDE / desktop) | `~/.codex/config.toml` (personal) or `.codex/config.toml` (repo) | **TOML**, `[mcp_servers.<name>]` tables | STDIO + Streamable HTTP with OAuth. `codex mcp add`, `/mcp`, `/mcp login <name>`. Repo `.codex/config.toml` must contain no secrets; prefer personal config for anything account-bound. Sandbox ≠ spend control: a sandboxed agent with a Meta token can still spend |
| **Google Antigravity** (`agy` / App / IDE) | `mcp_config.json` (exact per-surface path **[UNVERIFIED]** — confirm in Antigravity settings before writing files) | JSON; local stdio + remote Streamable HTTP, OAuth, access policies | Mirror of the same server list; customization loads from `.agents/` and `~/.gemini/`. Do **not** build on Gemini CLI with the AI Pro plan (consumer access ended 2026-06-18); Antigravity is the surface. Keep credentials out of Antigravity/browser-agent workspaces (injection report **[UNVERIFIED]**) |

## 4. Credential handling

- **Env vars only, never committed.** Config files reference variable *names*; values live in the OS environment / secret store on Christian's machine, and later in the hosting provider's secret manager for deployed services. A committed `.env.example` may list names with empty values — nothing else.
- **Variable names (proposed, align with existing MarketOS adapter env names before adopting — [UNVERIFIED] against repo):**
  `GITHUB_MCP_TOKEN` (fine-grained, repo-scoped, read-only for research profile) · `GOOGLE_ADS_*` / `GA4_*` (OAuth client + refresh token from the Cloud project; exact names per the official servers' docs at install time) · `META_ADS_MCP_*` (Business OAuth; no long-lived system-user token in agent config) · `WINNINGHUNTER_API_KEY` · `DATAFORSEO_LOGIN` / `DATAFORSEO_PASSWORD` · `SHOPIFY_STORE_DOMAIN` / `SHOPIFY_ADMIN_TOKEN` (custom-app token, own store only) · `CJ_API_KEY` (exchanged for access token by MarketOS backend, never handed to an agent directly).
- **Per-client isolation, when clients exist:** one token/portfolio per client, stored per client, revocable, never shared across clients, never in the repo. TikTok-style non-expiring tokens (if ever used) are a security liability — same rule.
- **Rotation:** rotate anything an agent session may have read; rotate on role/profile change; revoke operator-gated access at session end, not "later".
- **Fail-closed checks in config, not just prompts:** Claude Code hooks + Grok Build hooks (`failClosed: true`) blocking `.env`/secret-file edits and spend-shaped commands; `.cursorignore` / sandbox read-only for research agents. Instructions alone don't enforce (scout 06a).

## 5. Approval gates for write-capable servers

| Tier | Actions | Gate |
|---|---|---|
| **Green — read** | Reporting, insights, quotes, discovery search, GAQL, GA4 reads | No per-call approval. Output must carry source + timestamp; simulated/spy data labelled, never verdict-grade |
| **Amber — draft** | **Paused** Meta campaign/ad set/ad proposal, Shopify draft product/listing proposal, GitHub branch/PR (agent-executable), Google Ads asset/label proposals | Agent prepares the exact object, budget, and evidence; creation in Meta/Shopify is executed by Christian (or, post-decision, in his operator-gated session with per-call approval — tool-approval prompt stays on, never auto-approve MCP writes). Paused is the resting state; an Amber action that can spend by itself is misclassified — treat as Red |
| **Red — spend / publish / order / delete** | Unpause or enable anything, raise/lower a live budget, place a CJ/supplier order, publish a listing, delete campaigns/products, send customer messages | **Agents do not execute. Ever.** Agent prepares the exact change + evidence + kill criteria; Christian executes it himself in Ads Manager / Shopify / supplier UI (or, post-#624, through MarketOS's grant-gated path — see `RISKS-AND-GATES.md`). No Red token exists in any agent profile |

Additional hard rules: account-level spend caps where the platform offers them; daily spend alert to Christian's phone during any live test; rollback = pause (not delete) to preserve evidence; every Amber/Red proposal records model + tool + prompt-file version for provenance (turn on Grok Router model-visibility if available on his plan — individual-plan availability **[UNVERIFIED]**).

## 6. Example configs (placeholders only — no real secrets, endpoints marked where unverified)

Shared `.mcp.json` (Claude Code + Grok Build CLI read this; Cursor desktop mirrors to `.cursor/mcp.json`). Research profile only — note the *absence* of Meta/Shopify write servers; that absence is the control.

```json
{
  "mcpServers": {
    "github-readonly": {
      "command": "<VERIFY: official GitHub MCP server command/URL at install time>",
      "args": ["--read-only"],
      "env": { "GITHUB_MCP_TOKEN": "${GITHUB_MCP_TOKEN}" }
    },
    "google-ads": {
      "command": "uvx",
      "args": ["google-ads-mcp"],
      "env": {
        "GOOGLE_ADS_CREDENTIALS": "${GOOGLE_ADS_CREDENTIALS_PATH}",
        "GOOGLE_ADS_DEVELOPER_TOKEN": "<VERIFY: may be obsolete post-2026-09-09 token sunset>"
      }
    },
    "google-analytics": {
      "command": "<VERIFY: official GA4 MCP server command at install time>",
      "env": { "GA4_CREDENTIALS": "${GA4_CREDENTIALS_PATH}" },
      "_note": "read-only tools only; opt-in write tools stay disabled"
    },
    "dataforseo": {
      "command": "<VERIFY: DataForSEO open-source MCP command at install time>",
      "env": {
        "DATAFORSEO_LOGIN": "${DATAFORSEO_LOGIN}",
        "DATAFORSEO_PASSWORD": "${DATAFORSEO_PASSWORD}"
      }
    },
    "winninghunter": {
      "url": "<VERIFY: WinningHunter MCP endpoint + auth scheme during trial>",
      "headers": { "Authorization": "Bearer ${WINNINGHUNTER_API_KEY}" },
      "_note": "discovery only; outputs are hypotheses, never audit evidence"
    }
  }
}
```

Operator-gated Meta server — shown for completeness, **not to be connected** until Christian makes the §2 decision in `RISKS-AND-GATES.md`. If he does: user scope only (`~/.claude.json` / personal config), his manual session, added per session by Christian, never in a committed file, never in an agent profile:

```json
{
  "mcpServers": {
    "meta-ads-operator": {
      "url": "https://mcp.facebook.com/ads",
      "_note": "write-capable; Business OAuth at connect time; new entities paused by default; Amber/Red gates in MCP-SETUP.md §5 apply to every call"
    }
  }
}
```

Codex mirror (`~/.codex/config.toml`, personal — not the repo copy):

```toml
# Research profile only. No write-capable ads/store servers in Codex config.
[mcp_servers.google_ads]
command = "uvx"
args = ["google-ads-mcp"]
# env values come from the shell environment; never paste secrets here

[mcp_servers.dataforseo]
command = "<VERIFY at install time>"
```

Antigravity mirror: same server list transcribed into `mcp_config.json` (stdio + Streamable HTTP, OAuth) once the exact config path for Christian's surface is confirmed **[UNVERIFIED]**. Antigravity gets the research profile only; no operator-gated server, no credentials in browser-agent workspaces.

CJ and Shopify deliberately have **no entry** above: CJ has no verified MCP (quote via MarketOS backend / future local read-only shim), and Shopify store writes are Red-tier human actions while Shopify reads for audits come through the Admin API/webhook evidence path MarketOS already has (live-untested — see `RISKS-AND-GATES.md`).

## 7. Rollout order (cheapest proof first)

1. **GitHub read-only + Google Ads MCP + GA4 MCP** — free, cannot spend, immediately useful for audit evidence on accounts Christian controls. Verify each official server's current install/auth docs at setup; record versions.
2. **DataForSEO $50 top-up** (~995 MXN, one-time balance) — first paid step; proves citable trend/SERP evidence at cents per audit. Set a per-audit task budget so a runaway agent can't drain the balance.
3. **Meta Ads MCP, read/diagnose first** on Christian's own account; paused-draft creation only after the §5 gates are rehearsed and the live-test protocol in `RISKS-AND-GATES.md` is approved. Client accounts wait for Advanced Access + contract.
4. **CJ quote path** via MarketOS backend (free core): live product+freight quote with timestamp, cached at 1 QPS. No order placement from agents.
5. **WinningHunter Standard ($79/mo)** — only against a signed audit/sprint that needs ad-spy discovery, after a trial verifies MCP caps, AI-use/export terms, and the Standard-vs-Basic ads gate. Cancel between engagements if unused; ~1,572 MXN/mo is ~60–75% of the current AI-subscription budget.
6. **Shopify** — own test store on Basic only when the supervised live test needs a real storefront/checkout (client stores are client-paid). Grow ($79) only if Flow must call MarketOS over HTTP.
7. **Later, if distribution matters:** expose a read-only *MarketOS* MCP server (audit status, evidence, verdicts) into Claude/ChatGPT — Apache-2.0 surface under the hybrid licence (`RISKS-AND-GATES.md` §1). Not before a paid audit exists.

## 8. Open verifications before connecting anything

- [ ] Official GitHub MCP server: current endpoint/command, OAuth vs PAT, read-only scoping.
- [ ] Google Ads/GA4 MCP: exact install commands, credential env names, licence files (before any vendoring).
- [ ] Meta Ads MCP: write-rule enforcement, Advanced Access requirements for client accounts, beta pricing end.
- [ ] WinningHunter: MCP caps per plan, AI-use/export terms, Standard ads-DB gate, checkout price.
- [ ] DataForSEO: current per-task rates at top-up; MCP server maintenance status.
- [ ] Shopify: which MCP surface (Dev / connector / UCP) matches each intended use; token scopes for own store.
- [ ] Antigravity `mcp_config.json` path per surface; hook-event parity; prompt-injection report status.
- [ ] Cursor `.cursor/mcp.json` schema for cloud agents; approval defaults in Christian's install; Router model-visibility on his plan.
- [ ] Christian's actual plan tiers (ChatGPT Plus? legacy Cursor Pro vs X Premium? Grok legacy?) — inference in scout, **[UNVERIFIED]** against his accounts. Do not switch off a legacy Cursor Pro casually: switching is permanent and drops included third-party model pool.
