import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { createServer as createHttpServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";

import { proposalRequestRefusal } from "./helpers/proposal-contract.mjs";

const chromeBin = [
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
  "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
  "/usr/bin/chromium-browser",
  process.env.CHROME_BIN,
].filter(Boolean).find((p) => existsSync(p));

class Cdp {
  constructor(ws) {
    this.ws = ws;
    this.id = 0;
    this.pending = new Map();
    ws.addEventListener("message", (ev) => {
      const msg = JSON.parse(String(ev.data));
      if (msg.id && this.pending.has(msg.id)) {
        const { resolve, reject } = this.pending.get(msg.id);
        this.pending.delete(msg.id);
        if (msg.error) reject(new Error(JSON.stringify(msg.error)));
        else resolve(msg.result);
      }
    });
  }
  send(method, params = {}) {
    const id = ++this.id;
    this.ws.send(JSON.stringify({ id, method, params }));
    return new Promise((resolve, reject) => this.pending.set(id, { resolve, reject }));
  }
  async eval(expression) {
    const result = await this.send("Runtime.evaluate", {
      expression,
      returnByValue: true,
      awaitPromise: true,
    });
    if (result.exceptionDetails) {
      throw new Error(`Browser eval error: ${result.exceptionDetails.exception?.description || result.exceptionDetails.text}`);
    }
    return result.result?.value;
  }
}

async function stopChild(child) {
  if (!child?.pid || child.exitCode !== null || child.signalCode !== null) return;
  const exited = new Promise((r) => child.once("exit", r));
  if (process.platform !== "win32") {
    try { process.kill(-child.pid, "SIGKILL"); } catch { child.kill("SIGKILL"); }
  } else {
    const killer = spawn("taskkill", ["/pid", String(child.pid), "/f", "/t"], { stdio: "ignore" });
    const treeKilled = await Promise.race([
      new Promise((resolve) => {
        killer.once("exit", (code) => resolve(code === 0));
        killer.once("error", () => resolve(false));
      }),
      sleep(2500, undefined, { ref: false }).then(() => false),
    ]);
    if (!treeKilled) {
      try { killer.kill(); } catch {}
      try { child.kill(); } catch {}
    }
  }
  await Promise.race([exited, sleep(2500, undefined, { ref: false })]);
}

async function waitFor(fn, label, timeoutMs = 20_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const val = await fn();
    if (val) return val;
    await sleep(100);
  }
  throw new Error(`Timed out waiting for ${label}`);
}

function startFlagshipBackend() {
  let reportMode = "live_blocked_unknown";
  let serverPort = 0;
  let proposalRequests = 0;

  const createServer = (portToBind) => {
    const readJsonBody = (req) => new Promise((resolve) => {
      let raw = "";
      req.on("data", (chunk) => { raw += chunk; });
      req.on("end", () => {
        if (!raw) return resolve(null);
        try { resolve(JSON.parse(raw)); } catch { resolve(undefined); }
      });
    });

    const server = createHttpServer(async (req, res) => {
      const url = new URL(req.url ?? "/", "http://127.0.0.1");
      const json = (status, payload) => {
        res.writeHead(status, { "Content-Type": "application/json", "Cache-Control": "no-store" });
        res.end(JSON.stringify(payload));
      };
      const auth = req.headers.authorization || "";
      const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";

      if (url.pathname === "/snapshot") {
        return json(200, {
          cycle: 9, phase: "RESEARCH", capital: 1000, avg_roas: 1.5, win_rate: 0.5,
          regime: "steady", signal_count: 1, top_signals: [], top_playbooks: [],
          patterns: { top_hooks: [], hook_scores: {} }, recent_decisions: [],
          worker_status: {}, simulation_scores: [],
        });
      }
      if (!token) return json(401, { detail: { code: "invalid_credentials" } });
      const wsId = token === "tok-alpha" ? "ws-alpha-flagship" : token === "tok-beta" ? "ws-beta-flagship" : null;
      if (!wsId) return json(401, { detail: { code: "invalid_credentials" } });

      if (url.pathname === "/api/consulting-research/report" && req.method === "POST") {
        const body = await readJsonBody(req);
        if (!body || body.request_version !== "consulting-live-research-request-v1" || !body.query) {
          return json(422, { detail: "invalid_research_request" });
        }
        if (reportMode === "not_found_stored") {
          return json(404, { detail: "report_unavailable" });
        }
        return json(200, {
          report_version: "market-research-service-v1",
          candidate_id: `cand-${wsId}`,
          candidate_title: `Desk Clamp (${wsId})`,
          offering_kind: "product",
          status: "blocked",
          confidence_grade: "low",
          evidence_class: "manual",
          read_only: true,
          network_calls: false,
          mutated: false,
          external_actions_authorized: false,
          blockers: ["missing_supplier_quote"],
          limitations: ["Undated evidence must not read as fresh."],
          missing_data: ["supplier_unit_cost"],
          evidence_matrix: [
            {
              pillar: "marketplace",
              status: "unknown",
              evidence_mode: "manual",
              observed_at: null,
              notes: ["No timestamp reported"],
            },
            {
              pillar: "supplier",
              status: "supplied",
              evidence_mode: "live_readonly",
              observed_at: "2026-12-01T00:00:00Z",
              notes: ["Read-only supplier quote"],
            },
          ],
          client_safe_projection: { external_actions_authorized: false, live_proof: false },
        });
      }
      if (url.pathname === "/api/consulting-research/opportunity" && req.method === "POST") {
        const body = await readJsonBody(req);
        if (!body || body.request_version !== "stored-opportunity-review-request-v1" || !body.query) {
          return json(422, { detail: "invalid_research_request" });
        }
        return json(200, {
          operator_view: {
            run_id: `run-${wsId}`,
            opportunities: [{ candidate_id: `cand-${wsId}`, readiness: "blocked", recommendation: "hold" }],
          },
          client_view: { status: "requires_review" },
        });
      }
      if (url.pathname === "/api/consulting-research/proposal-draft" && req.method === "POST") {
        proposalRequests += 1;
        const body = await readJsonBody(req);
        const selectedClient = String(req.headers["x-marketos-workspace"] ?? "").trim();
        if (!selectedClient || !/^[A-Za-z0-9._:-]{1,128}$/.test(selectedClient)) {
          return json(400, { detail: { code: "workspace_selection_required" } });
        }
        const refusal = proposalRequestRefusal(body);
        if (refusal) return json(422, { detail: refusal });
        return json(200, {
          draft: {
            status: "blocked",
            workspace_id: selectedClient,
            missing_information: ["research: missing_supplier_quote"],
          },
          research: {
            candidate_id: `cand-${wsId}`,
            readiness: "blocked",
            recommendation: "hold",
            open_items: ["missing_supplier_quote"],
          },
          review: { status: "requires_review", human_approved: false },
        });
      }
      if (url.pathname === "/api/owner-research/portfolio") {
        return json(200, {
          schema_version: "owner-research-portfolio-v1",
          workspace_id: wsId,
          generated_at: null,
          evidence_mode: "manual",
          items: [{ candidate_id: wsId === "ws-alpha-flagship" ? "alpha-item-1" : "beta-item-2", status: "active", title: `Item ${wsId}` }],
          truncated: false,
          read_only: true,
          mutated: false,
          network_calls: false,
        });
      }
      if (url.pathname === "/api/events/readiness") {
        return json(200, { jsonl_path_configured: true, supabase_staging: { configured: false, read_only: true, server_side_only: true }, read_only: true, mutated: false });
      }
      if (url.pathname === "/api/events/timeline") {
        return json(200, { workspace_id: wsId, events: [], event_type_counts: {}, aggregate_type_counts: {}, first_occurred_at: null, last_occurred_at: null, warnings: [] });
      }
      if (url.pathname === "/api/commerce-mvp/public-run" && req.method === "POST") {
        // Deliberately omit `warnings` and `event_count` to match backend _blocked default response.
        return json(200, { status: "blocked", blockers: ["public_runs_disabled"] });
      }
      if (url.pathname === "/api/phase1/readiness") {
        return json(200, {
          overall_status: "fixture_only", overall_score: 30, blocking_gates: ["no_supplier_proof"],
          advisory_warnings: [], next_best_action: "collect_supplier_quotes", next_best_prompt_hint: "Collect quotes",
          supplier_readiness: { status: "fixture_only", observed_field_count: 0, coverage: 0, price_observed: false, inventory_observed: false, shipping_observed: false },
          competition_readiness: { status: "fixture_only", observed_offer_count: 0, pricing_coverage: 0 },
          commerce_run_readiness: { status: "fixture_only", run_quality: "unknown", overall_confidence: 0, evidence_completeness: 0, assumption_percentage: null },
          credential_readiness: { status: "not_configured", provider: "cj", credentials_present: false, live_flag_enabled: false },
          validation_pack_readiness: { status: "unknown", report_present: false, live_probe_status: "not_run" },
          safety_readiness: { status: "ready", read_only: true, no_mutation_authority: true },
          forbidden_next_phases: ["ads_or_spend"], read_only: true, mutated: false, network_calls: false,
        });
      }
      if (url.pathname === "/api/phase1/benchmark-matrix") {
        return json(200, { top_candidate_id: null, next_best_action: "collect_supplier_quotes", evidence_mode: "fixture_only", warnings: [], candidates: [], read_only: true, mutated: false, network_calls: false });
      }
      if (url.pathname === "/api/phase1/public-market-benchmark") {
        return json(200, { evidence_mode: "fixture_only", candidates_tested: 0, competitor_pages_attempted: 0, competitor_offers_observed: 0, pricing_coverage: 0, top_candidate_from_public_market: null, public_evidence_confidence: 0, remaining_supplier_blocker: "no_supplier_proof", next_best_action: "collect_supplier_quotes", warnings: [], read_only: true, mutated: false });
      }
      if (url.pathname === "/api/events/research-portfolio") {
        return json(200, { portfolios: [], read_only: true });
      }
      if (url.pathname === "/api/owner/performance") {
        return json(500, { detail: "synthetic_refresh_error" });
      }
      return json(404, { detail: "not_found" });
    });

    return new Promise((resolve, reject) => {
      server.once("error", reject);
      server.listen(portToBind, "127.0.0.1", () => {
        serverPort = server.address().port;
        resolve(server);
      });
    });
  };

  let activeServer = null;
  return {
    async start() { activeServer = await createServer(serverPort); return serverPort; },
    async restart() {
      if (activeServer) {
        await new Promise((done) => { activeServer.closeAllConnections?.(); activeServer.close(() => done()); });
      }
      activeServer = await createServer(serverPort);
    },
    setReportMode(mode) { reportMode = mode; },
    proposalRequests: () => proposalRequests,
    async close() {
      if (activeServer) {
        await new Promise((done) => { activeServer.closeAllConnections?.(); activeServer.close(() => done()); });
        activeServer = null;
      }
    },
  };
}

test("Flagship operator journeys in Headless Chrome (consulting research, opportunity, proposal draft, portfolio auto-load, CSV/sessionStorage wipe, blocked commerce-mvp, reload & backend restart)", { skip: !chromeBin }, async (t) => {
  const scratch = await mkdtemp(join(tmpdir(), "marketos-flagship-v3-"));
  const profile = join(scratch, "chrome-profile");
  const csvPath = join(scratch, "supplier.csv");
  await writeFile(csvPath, "candidate_id,supplier_title,supplier,unit_cost,shipping_cost,currency\ncand-1,Desk Clamp,manual,8.50,2.00,USD\n", "utf8");

  const cleanups = [];
  t.after(async () => {
    let firstError = null;
    for (const fn of cleanups.reverse()) {
      try {
        await fn();
      } catch (err) {
        if (!firstError) firstError = err;
      }
    }
    if (firstError) throw firstError;
  });

  const prevTarget = process.env.VITE_DEV_BACKEND_TARGET;
  cleanups.push(async () => {
    if (prevTarget === undefined) delete process.env.VITE_DEV_BACKEND_TARGET;
    else process.env.VITE_DEV_BACKEND_TARGET = prevTarget;
    try {
      await rm(scratch, { recursive: true, force: true, maxRetries: 10, retryDelay: 150 });
    } catch (err) {
      if (!(process.platform === "win32" && err?.code === "EBUSY")) throw err;
    }
  });
  const backend = startFlagshipBackend();
  const port = await backend.start();
  cleanups.push(() => backend.close());
  const backendOrigin = `http://127.0.0.1:${port}`;
  process.env.VITE_DEV_BACKEND_TARGET = backendOrigin;

  const frontendDir = existsSync(join(process.cwd(), "frontend", "package.json")) ? join(process.cwd(), "frontend") : process.cwd();
  const { createServer } = await import("vite");
  const viteServer = await createServer({
    root: frontendDir,
    server: {
      host: "127.0.0.1",
      port: 0,
      strictPort: true,
      open: false,
      proxy: {
        "/api": { target: backendOrigin, changeOrigin: true },
        "/snapshot": { target: backendOrigin, changeOrigin: true },
      },
    },
  });
  await viteServer.listen(0);
  cleanups.push(() => viteServer.close());
  const appUrl = `http://127.0.0.1:${viteServer.httpServer.address().port}`;

  const chromeChild = spawn(
    chromeBin,
    [
      "--headless=new", "--disable-gpu", "--disable-dev-shm-usage", "--no-first-run",
      "--no-default-browser-check", "--disable-extensions", "--disable-background-networking",
      "--password-store=basic", "--use-mock-keychain", "--remote-debugging-address=127.0.0.1",
      "--remote-debugging-port=0", `--user-data-dir=${profile}`, "about:blank",
    ],
    { stdio: ["ignore", "ignore", "pipe"], detached: process.platform !== "win32" },
  );
  chromeChild.stderr?.resume();
  cleanups.push(() => stopChild(chromeChild));

  let ws;
  cleanups.push(() => { try { ws?.close(); } catch {} });

  const cdpPort = await waitFor(async () => {
    try {
      const txt = await readFile(join(profile, "DevToolsActivePort"), "utf8");
      const [p, ep] = txt.trim().split(/\r?\n/);
      if (/^\d+$/.test(p) && ep?.startsWith("/devtools/browser/")) return Number(p);
    } catch {}
    return 0;
  }, "DevToolsActivePort");

  const pages = await (await fetch(`http://127.0.0.1:${cdpPort}/json/list`)).json();
  ws = new WebSocket((pages.find((p) => p.type === "page") || pages[0]).webSocketDebuggerUrl);
  await new Promise((res, rej) => { ws.addEventListener("open", res, { once: true }); ws.addEventListener("error", rej, { once: true }); });
  const cdp = new Cdp(ws);
  await cdp.send("Page.enable");
  await cdp.send("Runtime.enable");
  await cdp.send("DOM.enable");
  await cdp.send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });

  const errors = [];
  ws.addEventListener("message", (ev) => {
    const msg = JSON.parse(String(ev.data));
    if (msg.method === "Runtime.exceptionThrown") errors.push(msg.params?.exceptionDetails?.text || "exception");
  });

  async function signIn(tok) {
    await cdp.eval(`[...document.querySelectorAll("button")].find(b => /Sign in \\(token\\)|Switch session/.test(b.textContent || "")).click()`);
    await waitFor(() => cdp.eval(`!!document.querySelector('input[type="password"]')`), "token input");
    await cdp.eval(`(() => {
      const input = document.querySelector('input[type="password"]');
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(input, ${JSON.stringify(tok)});
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.form.requestSubmit();
    })()`);
    await waitFor(() => cdp.eval(`!document.querySelector('input[type="password"]')`), "token input closed");
  }

  // 1. Consulting Research flagship journey: sign-in -> report (#610 blocked + #615 unknown) -> opportunity -> proposal draft -> 404 stored-missing
  await cdp.send("Page.navigate", { url: `${appUrl}/operator/consulting-research` });
  await waitFor(() => cdp.eval(`(document.body?.innerText || "").includes("Live research (authenticated)")`), "consulting page");
  await signIn("tok-alpha");
  await waitFor(() => cdp.eval(`(document.body?.innerText || "").includes("Live research idle")`), "initial idle state when signed in");
  await cdp.eval(`(() => {
    const q = document.querySelector('input[required]');
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(q, "desk clamp lamp");
    q.dispatchEvent(new Event("input", { bubbles: true }));
    [...document.querySelectorAll("button")].find(b => (b.textContent || "").includes("Request live report")).click();
  })()`);
  await waitFor(() => cdp.eval(`(() => {
    const rows = [...document.querySelectorAll("#research-surface-table tbody tr")];
    const market = rows.find((r) => (r.textContent || "").includes("competitor"));
    const supplier = rows.find((r) => (r.textContent || "").includes("supplier"));
    return (document.body?.innerText || "").includes("report_status: blocked")
      && (document.body?.innerText || "").includes("Freshness unknown")
      && !!market && (market.textContent || "").includes("undated") && !(market.textContent || "").includes("stale")
      && (market.children[3]?.textContent || "").trim() === "none"
      && !!supplier && (supplier.textContent || "").includes("observed");
  })()`), "blocked report with undated unknown manual row (not conflict/stale) and observed live_readonly supplier row");
  await cdp.eval(`[...document.querySelectorAll("button")].find(b => (b.textContent || "").includes("Review stored opportunity")).click()`);
  await waitFor(() => cdp.eval(`(document.body?.innerText || "").includes("requires_review")`), "opportunity review response");
  // The browser holds back a proposal form with required fields still empty.
  const fillProposal = (fields) => cdp.eval(`(() => {
    const form = document.querySelector('form[aria-labelledby="proposal-draft-heading"]');
    for (const [label, value] of Object.entries(${JSON.stringify(fields)})) {
      const input = [...form.querySelectorAll("label")].find((l) => l.textContent.trim() === label).querySelector("input");
      Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(input, value);
      input.dispatchEvent(new Event("input", { bubbles: true }));
    }
  })()`);
  const generateProposal = () => cdp.eval(`[...document.querySelectorAll("button")].find(b => (b.textContent || "").includes("Generate proposal draft")).click()`);
  await fillProposal({ "Client objective": "Validate Desk Clamp" });
  await generateProposal();
  await sleep(150);
  assert.equal(backend.proposalRequests(), 0, "an incomplete proposal form sends nothing");
  // With every field the backend needs, it answers with { draft, research, review }.
  await fillProposal({
    "Client workspace (X-MarketOS-Workspace)": "ws_client",
    "Client id": "client-alpha",
    "Client geography": "Mexico",
    "Proposal language": "es-MX",
    Scope: "Product research and evidence-gap review.",
  });
  await cdp.eval(`[...document.querySelectorAll("label")].find((l) => l.textContent.trim() === "Diagnostic Audit").querySelector("input").click()`);
  await generateProposal();
  await waitFor(() => cdp.eval(`(document.body?.innerText || "").includes("missing_supplier_quote") && (document.body?.innerText || "").includes("\\"human_approved\\": false")`), "proposal draft response");
  backend.setReportMode("not_found_stored");
  await cdp.eval(`[...document.querySelectorAll("button")].find(b => (b.textContent || "").includes("Request live report")).click()`);
  await waitFor(() => cdp.eval(`(document.body?.innerText || "").includes("no stored market evidence exists")`), "404 report_unavailable copy");
  backend.setReportMode("live_blocked_unknown");

  // 2. Owner Research Portfolio auto-loads via bearer token without ?workspace_id= and wipes on workspace switch
  await cdp.eval(`document.querySelector('[data-testid="operator-journey-bar"] a[href="/operator/research"]').click()`);
  await waitFor(() => cdp.eval(`(document.body?.innerText || "").includes("alpha-item-1")`), "alpha portfolio auto-loaded");
  await signIn("tok-beta");
  await waitFor(() => cdp.eval(`(document.body?.innerText || "").includes("beta-item-2") && !(document.body?.innerText || "").includes("alpha-item-1")`), "beta portfolio replaced alpha");

  // 3. Owner Performance: open labelled demo, then trigger GET /api/owner/performance (mocked 500) and verify demo clears cleanly
  await cdp.eval(`document.querySelector('[data-testid="operator-journey-bar"] a[href="/operator/performance"]').click()`);
  await waitFor(() => cdp.eval(`[...document.querySelectorAll("button")].some(b => (b.textContent || "").includes("Show labelled demo"))`), "demo toggle button");
  await cdp.eval(`[...document.querySelectorAll("button")].find(b => (b.textContent || "").includes("Show labelled demo")).click()`);
  await waitFor(() => cdp.eval(`(document.body?.innerText || "").includes("Demo fixture")`), "demo fixture visible");
  await cdp.eval(`[...document.querySelectorAll("button")].find(b => (b.textContent || "").includes("Check server report")).click()`);
  await waitFor(() => cdp.eval(`(() => {
    const txt = document.body?.innerText || "";
    return !txt.includes("Demo fixture") && (txt.includes("500") || /could not be loaded|request failed|server error|error:/i.test(txt));
  })()`), "performance 500 honest error clears sticky demo fixture");

  // 4. First-Phase Cockpit CSV preview + sessionStorage + ?q= wiped on workspace switch
  await cdp.eval(`window.history.replaceState(null, "", "/operator/first-phase?q=secret-query"); window.dispatchEvent(new PopStateEvent("popstate"));`);
  await cdp.eval(`document.querySelector('[data-testid="operator-journey-bar"] a[href="/operator/first-phase"]').click()`);
  await waitFor(() => cdp.eval(`!!document.querySelector('[data-testid="supplier-csv-preview"] input[type="file"]')`), "csv file input");
  await cdp.eval(`window.history.replaceState(null, "", "/operator/first-phase?q=secret-query")`);
  const doc = await cdp.send("DOM.getDocument");
  const node = await cdp.send("DOM.querySelector", { nodeId: doc.root.nodeId, selector: '[data-testid="supplier-csv-preview"] input[type="file"]' });
  await cdp.send("DOM.setFileInputFiles", { nodeId: node.nodeId, files: [csvPath] });
  await waitFor(() => cdp.eval(`(document.body?.innerText || "").includes("Desk Clamp")`), "CSV row rendered");
  await cdp.eval(`sessionStorage.setItem("marketos.first-phase-cockpit.filters", JSON.stringify({ query: "secret-query", risk: "all", decision: "all", topOnly: false, topN: false }))`);
  await signIn("tok-alpha");
  await waitFor(() => cdp.eval(`!(document.body?.innerText || "").includes("Desk Clamp") && location.search === "" && sessionStorage.getItem("marketos.first-phase-cockpit.filters")?.includes("secret-query") !== true`), "CSV + ?q= + sessionStorage cleared on workspace switch");

  // 5. Operator Event Dashboard default blocked commerce-mvp (no warnings/event_count) does NOT crash
  await cdp.eval(`document.querySelector('[data-testid="operator-journey-bar"] a[href="/operator/events"]').click()`);
  await waitFor(() => cdp.eval(`!!document.querySelector('input[placeholder="portable espresso maker"]')`), "events dashboard public run input");
  await cdp.eval(`(() => {
    const q = document.querySelector('input[placeholder="portable espresso maker"]');
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(q, "lamp");
    q.dispatchEvent(new Event("input", { bubbles: true }));
    const ack = [...document.querySelectorAll('label')].find(l => (l.textContent || "").includes("Google News RSS GET only"))?.querySelector('input[type="checkbox"]');
    ack.click();
    [...document.querySelectorAll("button")].find(b => (b.textContent || "").includes("Run public test")).click();
  })()`);
  await waitFor(() => cdp.eval(`(document.body?.innerText || "").includes("public_runs_disabled")`), "blocked commerce-mvp rendered cleanly");

  // 6. Deep-link reload drops in-memory token cleanly & backend restart recovers with real readiness data
  await cdp.send("Page.reload", { ignoreCache: true });
  await waitFor(() => cdp.eval(`(document.body?.innerText || "").includes("401, not signed in")`), "reload returns cleanly to signed-out 401");
  await backend.restart();
  await signIn("tok-alpha");
  await waitFor(() => cdp.eval(`(document.body?.innerText || "").includes("collect supplier quotes") && !(document.body?.innerText || "").includes("401, not signed in")`), "recovered after backend restart with readiness payload");

  // 6. Mobile viewport check (375x812) landmark hygiene
  await cdp.send("Emulation.setDeviceMetricsOverride", { width: 375, height: 812, deviceScaleFactor: 2, mobile: true });
  await sleep(150);
  assert.equal(await cdp.eval(`document.querySelectorAll("main").length`), 1, "single main landmark on mobile");
  assert.equal(errors.length, 0, `unexpected runtime exceptions: ${errors.join("; ")}`);
});
