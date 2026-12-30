# FIRST-WEEK.md — Day-by-day plan, Thu 31 Dec 2026 → Wed 6 Jan 2027

**Calendar correction:** 31 Dec 2026 is a **Thursday**, not Wednesday (verified: Wed 30 Dec 2026, Thu 31 Dec 2026, Fri 1 Jan 2027, America/Mexico_City). This plan keeps the intended start date and corrects the weekday. If Christian would rather start Wed 30 Dec, shift every day one earlier — the sequence matters, not the dates.
**Christian's time:** 2–4 h/day. Thu 31 Dec and Fri 1 Jan are treated as light days (decisions + one watched build), not full workdays.
**Ground rules all week:** local pack only until Christian approves repo changes; no agent merges (Christian merges); author ≠ reviewer; no live spend except the gated §3 test in `RISKS-AND-GATES.md` if every precondition passes; Render merge-batching until the 2027-01-01 reset; every cost flagged before it is incurred. AI subscriptions (~2,000–2,500 MXN/mo) are already paid — sunk cost, not flagged per day unless a cap/upgrade decision appears.

**Roles used below** (detail in `ROLES.md`): Coordinator (Muse + Christian) · Lead engineer (Claude Code) · Implementer/Reviewer (Codex) · Interactive implementer (Cursor/Grok Build) · Research/QA (Antigravity/Gemini) · Trend scout (Grok). One branch + one worktree per agent task; draft PRs early as the collision signal.

---

## Thu 31 Dec 2026 — Decisions day (light, ~2 h Christian)

| Who | Task | Output |
|---|---|---|
| Coordinator | Present the 5 decisions in `RISKS-AND-GATES.md` §5 with costs; record Christian's picks verbatim | Decision log (licence, #624, live test, Render, DataForSEO) |
| Christian | **Approve/reject:** licence option (hybrid recommended); #624 path (on-hold → safeguarded grant recommended); Render $0 cap + auto-deploy check in Render settings (agents hold no Render credentials); merge freeze until reset | 4 decisions made or explicitly deferred with a date |
| Lead engineer (Claude Code) | Read-only: verify pack `AGENTS.md` claims against repo (test/lint commands, #624/#632–#635 state, dry-run flag names) — no edits | Verification notes; every `[UNVERIFIED]` either confirmed or carried forward |
| Research (Antigravity) | Verify free MCP installs on paper: official GitHub/Google Ads/GA4 MCP current docs, auth, env names (`MCP-SETUP.md` §8 checklist) | Install checklist with exact commands, ready for Sat |
| Codex | Review Claude's verification notes (author ≠ reviewer); flag contradictions with scout 00 | Review comments |

**Approvals:** the 4 decisions above. **Cost flagged:** $0 today. DataForSEO $50 (~995 MXN) top-up only if Christian approves it here; otherwise deferred.
**End-of-day gate:** if licence + #624 are both deferred, the week still works — it just becomes read-only/MCP/evidence work, and Sat–Tue repo PRs stay as local drafts.

## Fri 1 Jan 2027 — Render reset + one watched build (light, ~2 h)

| Who | Task | Output |
|---|---|---|
| Christian | Confirm build-pipeline minutes reset; confirm $0 overage cap + 70% alert set | Render state confirmed in writing |
| Lead engineer | Prepare the accumulated batch: list approved PRs in priority order (spend-safety → #624 safeguards if chosen → licence if chosen → rest), one integration branch | Batch manifest: PRs, order, expected build |
| Codex + Grok Build | Cross-review batch PRs (neither reviews its own); CI hosted checks green or failures named | Review evidence per PR |
| Christian | Merge the batch in one sitting; **one** watched Render build; full log captured either way | Build verdict: success, or failure with the actual error line (the missing evidence until now) |
| Coordinator | Record deploy state honestly: Render proven / still unverified; Vercel = frontend only | Updated state note; Railway-vs-Render decision scheduled Mon |

**Approvals:** Christian merges; Christian triggers/approves the single build. **Cost flagged:** $0 if $0 cap holds; paid minutes ($5/1,000) only if Christian explicitly lifts the cap — default is no.
**If the build fails:** no retry loop. Capture log, hypothesis first, fix as its own PR, rebuild once. A second blind retry is minutes burned.

## Sat 2 Jan 2027 — Free MCP servers + evidence plumbing (~3 h)

| Who | Task | Output |
|---|---|---|
| Lead engineer | Install research-profile MCP: GitHub read-only, Google Ads MCP, GA4 MCP (`MCP-SETUP.md` §7 step 1), env-var credentials only, configs mirrored per tool (`.mcp.json` / `.codex/config.toml` / `.cursor/mcp.json` / Antigravity `mcp_config.json`) | Working read-only servers; config diff for Christian to approve before anything is committed |
| Research (Antigravity) | First evidence pull: GA4 + Google Ads reporting on an account Christian controls; cite source+timestamp per claim | Sample evidence file in pack citation format |
| Codex | Audit the configs: no secrets committed, no write servers in default profile, hooks `failClosed` where applicable | Config audit note; findings fixed before use |
| Christian | Approve config locations/scopes; provide OAuth consent where required (his accounts, his click) | Approved research profile |

**Approvals:** token scopes, config commit (if any). **Cost flagged:** $0 (all three servers free). DataForSEO top-up today if approved Thu and not yet done: **$50 one-time (~995 MXN)**.
**Fail-closed check:** kill one MCP server's auth and confirm evidence agents refuse to verdict without it (Cursor automations fail open — design must catch it).

## Sun 3 Jan 2027 — Licence PR + #624 safeguards, as drafts (~3 h)

*Only the branches Christian chose on Thu. If he deferred, today becomes audit-offer preparation instead — no agent decides licence or grant policy.*

| Who | Task | Output |
|---|---|---|
| Lead engineer | Draft licence PR per `RISKS-AND-GATES.md` §1.3: root `LICENSE` (hybrid), `LICENSES/Apache-2.0.txt`, updated `THIRD_PARTY_NOTICES.md` + licence manifest, README licence section. No open-package licences until an open package exists | Draft PR, labelled needs-lawyer-review |
| Codex | Draft #624 safeguard implementation to §2.3 checklist (workspace-bound, cumulative cap, audit log, fail-closed expiry) on its own branch; tests for refusal paths | Draft PR + refusal-test evidence |
| Grok Build / Antigravity | Cross-review both drafts (author ≠ reviewer); Antigravity browser-QA any UI touched | Review comments; QA artifacts |
| Coordinator | CJ quote path check: live product+freight quote via MarketOS backend on one candidate product, timestamped, cached (1 QPS) | First live supplier quote in evidence format — or the exact blocker |
| Christian | Review drafts; merge nothing today unless satisfied; confirm lawyer-review need for licence wording | Merge / revise / park decision per PR |

**Approvals:** Christian merges only. **Cost flagged:** $0. CJ core is free; **no order placed** — quote only.
**Note:** merging the licence PR does not open the kernel; merging #624 safeguards does not issue a grant. Both are preconditions, not actions.

## Mon 4 Jan 2027 — Deploy + identity decision, audit offer sharpening (~3–4 h)

| Who | Task | Output |
|---|---|---|
| Coordinator + Research | Deploy-home comparison with Fri's build evidence: stay Render (~$20/mo class paid shape) vs Railway Hobby $5 usage-based + Vercel Pro $20 when commercial; identity issuer Clerk vs WorkOS into existing RS256 verifier | One-page recommendation with monthly MXN costs |
| Christian | **Decide:** deploy home; identity issuer; whether identity goes live this month or waits for first client | Decisions recorded |
| Lead engineer | If decided: wire issuer in a branch (verifier already Clerk-shaped), protected routes still 503 until configured; no home-grown auth | Draft PR; never run against real issuer = still labelled unverified until it is |
| Research + Trend scout (Grok) | Pilot audit target list: businesses running ads (local service, clinic, gym, restaurant, B2B, ecommerce) reachable by Christian; Grok X-signal as hypotheses only, corroborated before any claim | Ranked pilot list with evidence per name; no outreach sent |
| Codex | Sharpen audit offer sheet: 7,500–25,000 MXN scope, what evidence it includes, what it explicitly does not promise (no ROAS verdict without verdict-grade budget) | Offer draft for Christian's price approval |

**Approvals:** deploy/identity picks; audit price/scope. **Cost flagged:** Railway $5/mo (~100 MXN) and/or Vercel Pro $20/mo (~398 MXN) **only if Christian chooses them today** — default is decide now, pay when a client/workspace needs it. Clerk/WorkOS free tiers $0.
**Outreach rule:** list today, send nothing until licence + offer approved. No cold-outreach volume that risks deliverability.

## Tue 5 Jan 2027 — Live-test rehearsal (dry-run) + tracking proof (~3–4 h)

*Runs only if Thu approved the live test. Otherwise: first pilot-audit dry run on a volunteer/public-data business, verdict refused where evidence is simulated — proving the gate is also a deliverable.*

| Who | Task | Output |
|---|---|---|
| Lead engineer + Codex | Dry-run rehearsal (#593 flow): proposal staged, approval step, paused campaign created via MarketOS path, verified PAUSED in Ads Manager; gate-refusal attempt without grant/approval | Paused-creation proof + refusal log (IDs, screenshots, CST timestamps) |
| Research (Antigravity) | Tracking proof: pixel + CAPI (Shopify native, Maximum), dedup via `event_id`, EMQ in Events Manager, GA4 purchase in DebugView | Tracking evidence file; blockers named if any |
| Coordinator | Unit economics for test product: live CJ landed cost, break-even CPA/ROAS, pre-registered kill criteria numbers (`RISKS-AND-GATES.md` §3.5) | Signed-off test sheet |
| Christian | Approve test sheet + kill criteria; set Meta account spend cap + daily alert; confirm he is the unpause owner and available Wed–Fri to monitor | Go / no-go for Wed launch |

**Approvals:** test sheet, spend cap, go/no-go. **Cost flagged:** Shopify Basic $29/mo yearly (~577 MXN/mo) **only if** a test store must be created and doesn't exist; client stores are client-paid. No ad spend today — paused means paused.
**No-go is a valid output.** If tracking or paused creation fails, Wed becomes fix-the-plumbing, and that finding is recorded as the week's evidence.

## Wed 6 Jan 2027 — Gated launch or close-out (~2–4 h + monitoring)

**Branch A — every precondition passed (licence not required for own-account test; #624 safeguards or human-click path chosen; tracking proven; kill criteria registered):**

| Who | Task | Output |
|---|---|---|
| Christian | Issue grant (≤200 MXN/day, own account, this campaign, ≤24h) or execute manually in Ads Manager; unpause | Live campaign at 100–200 MXN/day |
| Coordinator + Research | Daily capture started: platform + GA4 + store, triangulated; kill-switch drill scheduled mid-test | Day-1 evidence row |
| All agents | No mid-flight edits except kill criteria; deviations logged | Protocol intact |

**Cost flagged:** **100–200 MXN/day ad spend, 300–1,000 MXN total** over 3–5 days — Christian's money, proof expense, plumbing not ROAS. Test continues past this week under daily grant re-issue + monitoring; unmonitored day = paused day.

**Branch B — any precondition failed or test deferred:**

| Who | Task | Output |
|---|---|---|
| Coordinator | Week close-out: decisions made, evidence proven, blockers with owners, costs incurred vs flagged | Close-out note |
| Lead engineer + Codex | Merge-ready queue for next batch (Christian merges); Render minutes used vs budget | Batch manifest v2 |
| Research | Pilot audit #1 evidence pack (live data only; simulated inputs labelled, verdict refused if unsupported) | Audit-ready pack or honest no-verdict |
| Christian | Pick next week's single priority: first pilot outreach, live test, or deploy/identity completion | One priority, not five |

**Approvals:** launch (Branch A) or next priority (Branch B). **Cost flagged:** Branch A as above; Branch B $0 new.

---

## Week cost summary (flagged, not hidden)

| Item | When | Cost | Default |
|---|---|---|---|
| AI subscriptions | already paid | ~2,000–2,500 MXN/mo | Sunk; no upgrade without measured cap-hits |
| DataForSEO top-up | Thu/Sat if approved | $50 one-time (~995 MXN) | Recommended; balance lasts many audits |
| Render paid minutes | Fri build | $5/1,000 min | **$0 cap stays** unless Christian lifts it |
| Railway / Vercel Pro | Mon if chosen | $5 / $20 per mo (~100 / ~398 MXN) | Decide Mon, pay when needed |
| Shopify Basic test store | Tue if needed | $29/mo yearly (~577 MXN/mo) | Only if no storefront exists |
| WinningHunter Standard | not this week | $79/mo (~1,572 MXN) | Only against a signed audit |
| Live-test ad spend | Wed Branch A | 100–200 MXN/day; 300–1,000 total | Only if every gate passes |

**Highest-leverage outcome of the week:** not code — proof. One watched Render build with a real log, one live CJ quote, tracking proven, and (Branch A) a capped own-account campaign running under MarketOS's own gate. That converts the audit offer from "logic is real" to "plumbing is proven," which is what 7,500–25,000 MXN buys.
