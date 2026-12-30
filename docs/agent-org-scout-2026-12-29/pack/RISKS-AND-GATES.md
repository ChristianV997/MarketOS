# RISKS-AND-GATES.md — Decisions Christian must make, and the protocols that keep them safe

**Status:** local decision brief. Nothing here changes the repo, merges a PR, or spends money. Each section ends in a decision only Christian can make.
**Sources:** `~/workspace/marketos-external-leverage-scout-2026-12-29.md`, sections `00-repo-state.md`, `03-ads-analytics.md`, `05-orchestration-infra-oss.md`, `06a`, `06b` (accessed 2026-12-29). **[UNVERIFIED]** = not confirmed in scout / not tested live. This is engineering research, not legal advice; licence conclusions need a lawyer before client distribution.

**Where things stand (scout 00, main `9f7749b`, inspected 2026-12-29/30):** fail-closed by construction — `live_action_approved()` hard-returns `False`; profit-capped launch policy, kill switch, spend lock, and rehearsal flow merged; **no live account verified anywhere** (Meta: "Nothing was tried against real Meta"); identity RS256 + PostgreSQL workspaces implemented, off until configured, never run against a real issuer; **no LICENSE**; Render deploy unverified with a $0 build-pipeline limit until the 2027-01-01 reset (500 free minutes, extra minutes $5/1,000 — per Christian's brief/memory; exact current balance **[UNVERIFIED]**); Vercel previews pass, frontend only.

---

## 1. Licence decision brief

### 1.1 Current state and why it blocks

No `LICENSE`/`LICENCE` in the repo root (only `THIRD_PARTY_NOTICES.md`, `docs/oss/LICENSE_MANIFEST.yml`) — verified in scout 00, unchanged since November. No licence = default copyright, all rights reserved. That protects Christian by default, but it also means: clients/partners/contractors have no clear right to use any shared code, collaborator rights are ambiguous, any open-source leverage play is blocked, and future open-sourcing becomes a deliberate relicensing act. It does **not** restrict what MarketOS can consume — upstream licences do that.

### 1.2 Options

| Option | What it means | Revenue logic | Main risk |
|---|---|---|---|
| **A. Proprietary everything** (explicit proprietary `LICENSE` / private repo + client contracts) | Maximum control of kernel/evidence logic; sell access and services, not code | Audits 7,500–25,000 MXN, sprints, retainers; SaaS later | No ecosystem/distribution surface; every integration is bespoke |
| **B. Apache-2.0 whole repo** | Anyone may use/modify/sell, including closed derivatives; explicit patent grant; NOTICE/changed-file duties | Hosted service/support/data only — code exclusivity gone | A competitor can legally take the evidence kernel and out-distribute it |
| **C. MIT whole repo** | Same permissiveness as Apache-2.0, shorter, no explicit patent grant | Same as B | Same as B, marginally less protection. MIT vs Apache-2.0 does not change what MarketOS may vendor |
| **D. Hybrid (recommended): proprietary kernel + Apache-2.0 open surfaces** | Kernel/services stay proprietary; deliberately open surfaces (future read-only MarketOS MCP server, client SDK, audit-report schemas, connectors) are Apache-2.0 | Services/SaaS on the kernel; open surfaces as distribution into Claude/ChatGPT/agent ecosystems | Requires clean directory/package boundaries and per-package licence files; boundary discipline forever |

**Recommendation: D (hybrid).** The moat is the fail-closed evidence kernel, profit-capped guardrails, and verdict logic — none of that needs to be open for audits/retainers to sell. The surfaces that benefit from openness (an MCP server other agents call, report schemas clients' tools consume) are exactly the ones that distribute MarketOS without giving away the engine. Apache-2.0 over MIT for the open parts: patent grant + enterprise familiarity, at no practical cost.

### 1.3 Exact files to add (when Christian approves — one PR, nothing before)

1. `LICENSE` (root) — proprietary notice for the repo as a whole, stating that subdirectories with their own `LICENSE` are governed by that file instead. Draft wording needs lawyer review **[not legal advice]**.
2. `LICENSES/Apache-2.0.txt` — full Apache-2.0 text, referenced by open-surface packages.
3. Per-open-package `LICENSE` (Apache-2.0) + `NOTICE` in each deliberately open directory — only when such a package actually exists (e.g. `packages/marketos-mcp/`, `packages/report-schemas/`). Do not pre-license empty directories.
4. `THIRD_PARTY_NOTICES.md` (exists — update) + `docs/oss/LICENSE_MANIFEST.yml` (exists — update): every dependency's licence, generated inventory (`pip-licenses` / SBOM) in the same PR.
5. `CONTRIBUTING.md` with DCO sign-off (or CLA) — only if/when external contributions are accepted; decide before the first external PR, not after.
6. Licence headers on open-surface source files (Apache-2.0 short header); no headers implying openness on kernel files.
7. README licence section stating the hybrid split in one paragraph a client can understand.

Until that PR lands: **do not share code with clients/partners, do not accept external contributions, do not let any agent add a LICENSE on its own** (pack `AGENTS.md` §2.8).

### 1.4 Vendoring rules — never AGPL / SSPL / ELv2

| Upstream licence | Rule for MarketOS |
|---|---|
| MIT / BSD-3 / Apache-2.0 (Pydantic AI, LangGraph library, Temporal, Saleor, Medusa core, Google Ads/GA MCPs, Coolify, Supabase) | Safe to depend on / vendor in proprietary or Apache-2.0 MarketOS. Keep copyright/licence notices; Apache: keep `NOTICE`, mark changed files |
| **AGPL-3.0** (Metabase core, Twenty, GitStore) | **Never vendor into MarketOS.** Network use of modified AGPL code triggers source-sharing — incompatible with a closed kernel/SaaS. Only safe patterns: unmodified separate service at arm's length (still get advice), commercial licence, or don't use. Metabase: internal unmodified use / exports only |
| **SSPL** (Inngest server) | **Never vendor the server; never offer it as a service.** SDKs are Apache-2.0 and fine; the server is the trap |
| **Elastic License 2.0** (Arize Phoenix, `langgraph-api` server) | Not OSI open source; bars offering as hosted service. Internal self-hosted use usually fine; **never embed/redistribute** in a MarketOS product. LangGraph *library* is MIT — the *server* is ELv2; do not confuse them |
| GPLv3 (Vendure core) | Distribution triggers source obligations — anything shipped to clients (images, installs, frontend bundles) counts. Commercial licence or avoid; do not merge |
| `ee/` / enterprise folders (Mastra, Langfuse, Medusa RBAC/SSO, PostHog `ee/`) | **Never copy.** Core licences do not cover them |
| No licence upstream (some AI-dropshipping repos) | All rights reserved however public it looks. Do not copy code/prompts verbatim |

**Decision needed from Christian:** A / B / C / D above. Everything else in this pack works under any of them; client code-sharing and the open MCP surface wait for D (or B/C).

---

## 2. #624 operator-grant decision brief

### 2.1 What #624 is

Open, draft, explicitly "on hold for owner confirmation" (scout 00). It proposes `/etc/marketos/live_grant.json` — a file the app must not be able to write — that would approve Meta/TikTok writes within platform + daily-budget limits for ≤24h; deleting the file revokes. Stated limits (PR body): time window, not single-use; not workspace-bound; per-write cap (cross-launch only where `check_spend` is called); weak writability check on Windows outside a container.

Today, without it: live spend is impossible by construction, the supervised test is rehearsable in dry-run (#593), and every integration claim remains **[UNVERIFIED]**. #624 is therefore the single decision that unlocks live testing — and the single decision that creates spend risk. Both halves are the point.

### 2.2 Options

| Option | Description | Consequence |
|---|---|---|
| **1. Keep on hold (status quo)** | `live_action_approved()` stays hard-`False`; agents propose, Christian executes manually in Ads Manager if/when he chooses | Zero code-path spend risk. Live transport proof still possible manually (Christian clicks), but MarketOS itself never proves its own launch path. Audits sell as readiness/economics, not proven operation |
| **2. Merge #624 as-is** | Grant file ≤24h, platform + daily-budget limits, delete-to-revoke | Fastest to a live test. Accepts known weaknesses: not single-use, not workspace-bound, per-write cap gaps where `check_spend` isn't called, Windows writability check weak |
| **3. Merge #624 with safeguards (recommended if/when live testing starts)** | Grant mechanism + the hardening in §2.3, scoped to Christian's own account and the §3 protocol | Slightly slower; the grant becomes evidence-grade: bounded, attributable, revocable, auditable. Still Christian's explicit per-window act — no standing permission |
| **4. Reject grant-file approach; human-click only, permanently** | MarketOS never actuates spend; operator role is propose-and-verify, Christian/client always executes | Simplest trust story for clients ("the software cannot spend your money"). Caps the product at decision support; supervised sprints carry Christian's manual ops time forever |

**Recommendation: Option 1 now, Option 3 when the §3 live test is scheduled, Option 4 as the client-facing default regardless.** Rationale: there is no client and no live account proof yet, so merging a spend path today buys risk without revenue. When the own-account test runs, the grant is what lets MarketOS prove its *own* plumbing (paused creation → approval → capped launch → kill switch) instead of Christian proving Meta's UI. For client money, human-execute stays the rule until Advanced Access, contracts, and at least one proven own-account cycle exist. Note the pack `AGENTS.md` §2.2/§2.7 is deliberately stricter (no grant files/env flips without Christian's explicit named decision; no spend tokens in agent configs) — Option 3 is that named decision, made once, in writing, not an agent improvisation.

### 2.3 Safeguards required before any grant is issued (Option 3 checklist)

- [ ] **Single-purpose window:** grant names platform, ad account ID, campaign/proposal ID, max daily budget, and expiry ≤24h (shorter for first test: the test window only). Not a general "spend allowed" flag.
- [ ] **Workspace-bound:** grant carries workspace ID; code refuses mismatched workspace (closes the stated #624 gap).
- [ ] **Cumulative cap, not just per-write:** grant tracks total authorised spend; `check_spend` coverage audited so every write path passes the cap (closes the stated per-write gap). Profit cap `max($10, 15% realised profit)` and one-trial-at-a-time still apply on top.
- [ ] **App cannot write the grant:** file owned by Christian/root outside app-writable paths; writability check verified in the actual deployment (container), not assumed; Windows path explicitly out of scope for live grants.
- [ ] **Revocation = delete + kill switch:** deleting the grant and pressing kill switch (#609/#592) both stop new spend; already-running campaigns pause via kill switch; test both before first launch.
- [ ] **Audit log:** every grant issuance, write under grant, cap check, and revocation logged with timestamp, actor, amounts — exportable as test evidence.
- [ ] **Dry-run separation:** grant never flips `META_DRY_RUN`/`SUPPLIERS_DRY_RUN` globally; live path is explicit per proposal. A flag combination must never re-send a real supplier order (prior defect class; #622 mitigates on paper, **[UNVERIFIED]** live).
- [ ] **No agent issuance:** agents may *draft* a grant request; only Christian creates the file. No MCP/agent config holds a token that bypasses the grant (see `MCP-SETUP.md` §5, Red tier).
- [ ] **Expiry is fail-closed:** expired/malformed/missing grant = `live_action_approved()` false. No grace period, no cached approval across restart (#616/#631 behaviour preserved).

**Decision needed from Christian:** 1 / 2 / 3 / 4, and if 3, approve the safeguard list as merge criteria for #624 (agents then implement to it; Christian merges).

---

## 3. Live-test protocol — own Meta account, 100–200 MXN/day

### 3.1 What this test is and is not

**It proves plumbing, not ROAS.** At 100–200 MXN/day the test cannot exit Meta learning (~50 optimisation events / 7 days / ad set; implied budget ≈ break-even CPA × 50 / 7 per day), cannot satisfy TikTok Smart+ floors (>US$50/day, 10× CPA/day) or PMax guidance (≥6 weeks), and therefore **cannot produce a kill/scale verdict**. Any verdict issued from it would violate MarketOS's own evidence gate (#578). What it *can* prove, and what no amount of dry-run can: account access, pixel+CAPI deduplication, paused creation through MarketOS's own path, approval gate blocks spend until Christian acts, reporting pulls correct spend/conversions, kill switch pauses within minutes, grant expiry/revocation works. That proof is what makes the first audit/sprint sellable as operation rather than theory.

**Honest smallest verdict-grade test (later, client-funded):** one consolidated Advantage+ sales campaign, budget = break-even CPA × 50 / 7 per day for ≥7 days, ≥6–10 creatives, no mid-flight edits, pre-registered kill/scale thresholds from unit economics, human approves launch and every budget change (≤~20–30% steps). If a client won't fund that, sell readiness + plumbing + economics, explicitly not a performance verdict (scout 03 §9).

### 3.2 Preconditions (all must hold before Day 0)

- [ ] #624 decision made (Option 3 safeguards merged) **or** explicit human-click variant chosen (Option 1/4: Christian executes in Ads Manager, MarketOS proposes/verifies).
- [ ] Own Meta ad account + Business Portfolio, system-user token with `ads_read` first; `ads_management` only for the test window. No client account.
- [ ] Storefront/checkout exists to receive traffic (own Shopify Basic test store or existing property — cost flagged in `FIRST-WEEK.md`); pixel + Conversions API via Shopify native channel at Maximum data sharing (free), deduplication via shared `event_id`, Event Match Quality checked in Events Manager with test events. **No Advantage+ verdict is credible without pixel+CAPI deduped — and no plumbing proof either.**
- [ ] GA4 property receiving purchase events; UTM convention fixed.
- [ ] One product/offer with completed unit economics: landed cost (live CJ quote incl. freight+fees, timestamped), break-even CPA/ROAS computed, creative set claim-checked (#601 — no invented sales/review/discount claims).
- [ ] Account spend cap set in Meta where available; daily spend alert to Christian's phone; named human owner of the unpause click: Christian.
- [ ] Evidence folder prepared (see §3.4) before any spend, not reconstructed after.

### 3.3 Run protocol

1. **Dry-run rehearsal first (#593 flow):** proposal staged, approval step exercised, paused campaign created via MarketOS path (or Meta MCP Amber gate), verified PAUSED in Ads Manager. Screenshot + IDs captured. If paused creation fails, stop — that *is* the finding.
2. **Gate check:** attempt launch *without* grant/approval and confirm refusal. A gate never seen refusing is not proven.
3. **Grant issuance (if Option 3):** Christian creates grant: own account, this campaign, ≤200 MXN/day, expiry = test window (≤24h, re-issue daily if test runs longer — deliberate friction).
4. **Launch:** Christian unpauses (or approves the grant-gated launch). Budget 100–200 MXN/day, one consolidated Advantage+ sales campaign, minimal ad sets, cost-cap/min-ROAS from unit economics only if it won't starve delivery entirely — at this budget, expect learning-limited delivery and say so.
5. **No mid-flight edits** except kill criteria (§3.5). Edits reset learning and destroy what little signal exists; log any forced edit as a protocol deviation.
6. **Daily capture (15 min):** spend, impressions, clicks, CPC, landing views, add-to-carts, purchases (platform), GA4 sessions/conversions, store orders/revenue. Triangulate; platform self-report is not ground truth.
7. **Kill-switch drill mid-test:** pause via MarketOS kill switch, confirm in Ads Manager within minutes, resume only by Christian's explicit action. Prove the brake before needing it.
8. **Close-out:** pause (not delete — preserve evidence), revoke/delete grant, export reporting, write the plumbing verdict: each §3.1 claim marked proven / failed / untested with evidence links. No ROAS verdict. Cost total stated in MXN.

Suggested duration: 3–5 days at 100–200 MXN/day = **300–1,000 MXN total test spend** — Christian's money, own account, explicitly a proof expense, not an investment expected to return.

### 3.4 Evidence capture (per test, one folder)

- Proposal + unit-economics sheet (inputs cited, simulated inputs labelled — none should remain for the test product).
- Paused-creation proof: campaign/ad set/ad IDs, screenshots, timestamps (CST).
- Gate-refusal log; grant file contents (redact nothing — it holds limits, not secrets; still keep out of public repo) + issuance/revocation timestamps.
- Tracking proof: Events Manager test events, EMQ, dedup check, GA4 DebugView purchase.
- Daily metrics table (platform + GA4 + store), spend receipts/invoices from Meta.
- Kill-switch drill timestamps; any protocol deviations.
- Close-out verdict (§3.3 step 8) signed by Christian. This folder becomes the first proof asset for audit sales — labelled honestly as plumbing proof.

### 3.5 Kill criteria (pre-registered, any one stops the test)

- Spend exceeds daily cap or grant limit, or spend occurs outside the grant window → kill switch + revoke + investigate before any resume.
- Tracking broken (no purchase event, dedup failing, EMQ collapsing) → pause; spending without measurement proves nothing.
- Ad disapproved / account warning / policy strike risk → pause; do not appeal-and-continue same day.
- Landing page/checkout broken, price/shipping mismatch vs ad claim → pause.
- CPC/CTR so far outside economics that even plumbing data is meaningless (pre-register the number from break-even CPA before launch) → pause and record as finding, not failure.
- Christian unavailable to monitor on a test day → campaign stays paused that day. Unmonitored live spend is out of protocol at any budget.

---

## 4. Render $0 merge-batching plan until 2027-01-01 reset

**Situation:** Render build-pipeline minutes exhausted past the $0 limit (500 free minutes/month; additional minutes $5/1,000 if a custom limit isn't set — per brief/memory; current balance and whether a $0 cap is actually set are **[UNVERIFIED]** — first action below). Repeated build failures through 2026-12-27 with no underlying error line in notices; no Render success evidence in repo; Vercel previews pass (frontend only); compose stack boots in CI. Reset: **2027-01-01** (Friday). From 2026-12-29 that is ~3 days — the plan is mostly "don't burn what you don't have, batch what you merge."

### 4.1 Immediate (before next merge)

1. **Verify the $0 limit is actually set** in Render workspace settings (build pipeline minutes cap = $0 / no overage). If it isn't, set it — an unset limit auto-charges $5/1,000 minutes. This is a settings check by Christian; agents don't hold Render credentials.
2. **Freeze non-essential merges to `main`** until reset, *if* merges trigger Render builds. Confirm what triggers a build (auto-deploy on push to main? PR previews?) **[UNVERIFIED]** — the batching rules below assume main-push builds; adjust if previews also burn minutes.
3. **Disable/pause Render auto-deploy** if available, so merges and deploys decouple: merge on GitHub/CI evidence, deploy once, deliberately.

### 4.2 Batching rules until reset

- **One integration branch per batch**, not a merge train: agents work on `agent/<tool>/<module>/<slug>` branches + draft PRs (CI on GitHub proves code; hosted checks are the record). Draft PRs don't merge, so they shouldn't burn Render minutes — verify PR-preview behaviour first.
- **Batch window:** collect approved PRs, merge them in one sitting (Christian merges), one Render build for the batch instead of one per PR. At the recent pace (46 merges in ~18h, scout 00) per-PR builds are exactly how 500 minutes die.
- **Priority order inside the batch:** spend-safety/evidence fixes first, then #624 safeguards (if Option 3 chosen), then licence PR (if decided), then everything else. Cosmetic/UI PRs wait for January.
- **Local/CI proof substitutes for deploy proof until reset:** compose stack-boot in CI + Vercel preview (frontend) + local run. Label every "it works" claim with which of those proved it; none of them proves Render.
- **If a build must run before reset:** one build, from the batch branch, with the failure log captured in full (the missing error line is itself a finding). No retry loop — a second failed build without a changed hypothesis is just minutes burned.

### 4.3 After reset (2027-01-01)

- First build = the accumulated batch, watched, log captured. Success/failure either way is evidence; record it.
- Set a **monthly build-minutes budget + alert** (e.g. alert at 70% — the warning threshold Render already used) and keep the $0 overage cap until revenue justifies paid minutes. Paid Render shape if staying: ~$7 web + $7 worker + $6 Postgres ≈ $20/mo class (scout 05).
- Decide deploy home deliberately, not by inertia: scout 05 recommends **Railway (FastAPI+worker+Postgres, Hobby $5 usage-based) + Vercel frontend** over fighting Render friction; Fly.io second; Coolify not now (Christian becomes sysadmin). Vercel Hobby is non-commercial — client-facing production needs Pro $20/mo. Railway spend-limit controls **[UNVERIFIED]** — check before committing.
- Identity deployment rides on this decision: RS256 verifier is Clerk-shaped; plug Clerk (fastest React orgs) or WorkOS AuthKit (free to 1M MAU, enterprise SSO later) as issuer into the existing verifier. Do not build auth. Clerk Billing reportedly unavailable in Mexico — billing stays Stripe MX direct.

**Decision needed from Christian:** confirm $0 cap set + auto-deploy state; approve merge freeze/batching until 2027-01-01; pick deploy home (stay Render / Railway) for January.

---

## 5. Consolidated decision list for Christian

1. **Licence:** hybrid proprietary kernel + Apache-2.0 surfaces (recommended) / proprietary / Apache-2.0 / MIT. (§1)
2. **#624:** on hold now → safeguarded grant for own-account test (recommended) / merge as-is / human-click permanently. (§2)
3. **Live test:** approve 300–1,000 MXN own-account plumbing test + preconditions, or defer until first client. (§3)
4. **Render:** $0 cap verified, merge-batching until 2027-01-01, deploy-home pick. (§4)
5. **Paid research stack:** DataForSEO $50 top-up now (recommended, one-time); WinningHunter $79/mo only against a signed audit. (`MCP-SETUP.md` §7)

Nothing in this pack executes any of these. Agents prepare; Christian decides; then agents implement to the decision.
