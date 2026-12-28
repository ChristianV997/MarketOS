import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { existsSync } from "node:fs";
import { mkdtemp, readFile, rm } from "node:fs/promises";
import { createServer as createHttpServer } from "node:http";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { test } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";

const chromePaths = [
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
  "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
  "/usr/bin/google-chrome",
  "/usr/bin/chromium",
  "/usr/bin/chromium-browser",
  process.env.CHROME_BIN,
].filter(Boolean);

const chromeBin = chromePaths.find((p) => existsSync(p));

class Cdp {
  constructor(ws) {
    this.ws = ws;
    this.id = 0;
    this.pending = new Map();
    ws.addEventListener("message", (ev) => {
      const msg = JSON.parse(ev.data);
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
      throw new Error(`Browser eval error: ${JSON.stringify(result.exceptionDetails)}`);
    }
    return result.result?.value;
  }
}

async function waitFor(fn, label, timeoutMs = 20_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    const val = await fn();
    if (val) return val;
    await sleep(150);
  }
  throw new Error(`Timed out waiting for ${label}`);
}

function startSyntheticOperatorBackend() {
  let creativesFail500 = false;
  let workbenchFail503 = false;
  const json = (res, status, payload) => {
    res.writeHead(status, { "Content-Type": "application/json", "Cache-Control": "no-store" });
    res.end(JSON.stringify(payload));
  };

  const server = createHttpServer((req, res) => {
    const url = new URL(req.url ?? "/", "http://127.0.0.1");
    if (url.pathname === "/snapshot") {
      return json(res, 200, {
        ts: 1,
        type: "snapshot",
        cycle: 42,
        phase: "RESEARCH",
        capital: 1000,
        avg_roas: 1.5,
        win_rate: 0.6,
        regime: "steady",
        signal_count: 3,
        top_signals: [],
        top_playbooks: [],
        patterns: { top_hooks: [], hook_scores: {} },
        recent_decisions: [],
        worker_status: {},
        simulation_scores: [],
      });
    }

    const auth = req.headers.authorization || "";
    const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
    if (!token || token === "tok-expired-999") {
      return json(res, 401, { detail: { code: "invalid_credentials" } });
    }
    if (token === "tok-ws-viewer-denied") {
      return json(res, 403, { detail: { code: "role_not_authorized" } });
    }
    const workspaceId =
      token === "tok-ws-alpha-operator"
        ? "ws-alpha-internal"
        : token === "tok-ws-beta-operator"
          ? "ws-beta-internal"
          : null;
    if (!workspaceId) {
      return json(res, 401, { detail: { code: "invalid_credentials" } });
    }

    if (url.pathname === "/api/events/readiness") {
      return json(res, 200, {
        jsonl_path_configured: true,
        supabase_staging: { configured: false, read_only: true, server_side_only: true },
        read_only: true,
        mutated: false,
      });
    }
    if (url.pathname === "/api/events/timeline") {
      const runId = workspaceId === "ws-alpha-internal" ? "run-alpha-01" : "run-beta-99";
      return json(res, 200, {
        workspace_id: workspaceId,
        events: [
          {
            event_id: `ev-${runId}`,
            workspace_id: workspaceId,
            event_type: "opportunity_scoring_completed",
            aggregate_type: "commerce_run",
            aggregate_id: runId,
            occurred_at: 1_760_000_100,
            source: "fixture_harness",
            correlation_id: null,
            causation_id: null,
            replay_hash: "a".repeat(64),
            payload_summary: {},
            metadata_summary: {},
            dry_run: true,
            advisory: true,
            read_only: true,
            pii_redacted: true,
            authority_flags: [],
          },
        ],
        event_type_counts: { opportunity_scoring_completed: 1 },
        aggregate_type_counts: { commerce_run: 1 },
        first_occurred_at: 1_760_000_100,
        last_occurred_at: 1_760_000_100,
        warnings: [],
      });
    }
    if (url.pathname === "/api/events/research-portfolio") {
      return json(res, 200, { portfolios: [], read_only: true });
    }
    if (url.pathname === "/api/phase1/readiness") {
      return json(res, 200, {
        overall_status: "fixture_only",
        overall_score: 38.6,
        blocking_gates: ["authenticated_supplier_evidence_not_live_observed"],
        advisory_warnings: [],
        next_best_action: "run_offline_public_market_benchmark",
        next_best_prompt_hint: "Run offline benchmark",
        supplier_readiness: { status: "fixture_only", observed_field_count: 0, coverage: 0, price_observed: false, inventory_observed: false, shipping_observed: false },
        competition_readiness: { status: "fixture_only", observed_offer_count: 0, pricing_coverage: 0 },
        commerce_run_readiness: { status: "fixture_only", run_quality: "unknown", overall_confidence: 0, evidence_completeness: 0, assumption_percentage: null },
        credential_readiness: { status: "not_configured", provider: "cj", credentials_present: false, live_flag_enabled: false },
        validation_pack_readiness: { status: "unknown", report_present: false, live_probe_status: "not_run" },
        safety_readiness: { status: "ready", read_only: true, no_mutation_authority: true },
        forbidden_next_phases: ["ads_or_spend"],
        read_only: true,
        mutated: false,
        network_calls: false,
      });
    }
    if (url.pathname === "/api/phase1/benchmark-matrix") {
      return json(res, 200, {
        top_candidate_id: null,
        next_best_action: "collect_supplier_quotes",
        evidence_mode: "fixture_only",
        warnings: [],
        candidates: [],
        read_only: true,
        mutated: false,
        network_calls: false,
      });
    }
    if (url.pathname === "/api/phase1/public-market-benchmark") {
      return json(res, 200, {
        evidence_mode: "fixture_only",
        candidates_tested: 0,
        competitor_pages_attempted: 0,
        competitor_offers_observed: 0,
        pricing_coverage: 0,
        top_candidate_from_public_market: null,
        public_evidence_confidence: 0,
        remaining_supplier_blocker: "authenticated_supplier_evidence_not_live_observed",
        next_best_action: "collect_supplier_quotes",
        warnings: [],
        read_only: true,
        mutated: false,
      });
    }
    if (url.pathname === "/api/service-delivery/workbench") {
      if (workbenchFail503) {
        return json(res, 503, { detail: { code: "service_unavailable" } });
      }
      return json(res, 200, {
        schema_version: "service-engagement-projection-v1",
        availability: "unavailable",
        engagements: [],
        diagnostics: ["service_delivery_projection_not_configured"],
        read_only: true,
        network_calls: false,
        mutated: false,
      });
    }
    if (url.pathname === "/creatives") {
      if (creativesFail500) {
        return json(res, 500, { detail: "synthetic_backend_restart" });
      }
      return json(res, 200, {
        variant_leaderboard: [
          { variant: "hook-desk-lamp-v1", avg_roas: 2.35, count: 14 },
        ],
      });
    }
    if (url.pathname === "/api/services/unit-economics" && req.method === "POST") {
      return json(res, 200, {
        status: "ok",
        dry_run: true,
        workspace_id: workspaceId,
        result: { product: url.searchParams.get("product") || "Widget", marker: `ue-${workspaceId}` },
      });
    }
    return json(res, 404, { detail: "not_mounted" });
  });

  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const address = server.address();
      resolve({
        port: typeof address === "object" && address ? address.port : 0,
        setCreativesFail500: (value) => { creativesFail500 = value; },
        setWorkbenchFail503: (value) => { workbenchFail503 = value; },
        close: () => new Promise((done) => {
          server.closeAllConnections?.();
          server.close(() => done());
        }),
      });
    });
  });
}

test("Full-stack Operator Journeys in Headless Chrome (auth, 7 stages, workspace switch, 403/401, mobile a11y)", { skip: !chromeBin }, async (t) => {
  const scratch = await mkdtemp(join(tmpdir(), "marketos-operator-journeys-"));
  const profile = join(scratch, "chrome-profile");
  const backend = await startSyntheticOperatorBackend();

  const frontendDir = existsSync(join(process.cwd(), "frontend", "package.json"))
    ? join(process.cwd(), "frontend")
    : process.cwd();
  const { createServer } = await import("vite");
  const backendOrigin = `http://127.0.0.1:${backend.port}`;
  const prevTarget = process.env.VITE_DEV_BACKEND_TARGET;
  process.env.VITE_DEV_BACKEND_TARGET = backendOrigin;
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
        "/creatives": { target: backendOrigin, changeOrigin: true },
      },
    },
  });
  await viteServer.listen(0);
  const viteAddr = viteServer.httpServer?.address();
  assert.ok(viteAddr && typeof viteAddr === "object" && viteAddr.port > 0);
  const appUrl = `http://127.0.0.1:${viteAddr.port}`;

  const chromeChild = spawn(
    chromeBin,
    [
      "--headless=new",
      "--disable-gpu",
      "--disable-dev-shm-usage",
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-extensions",
      "--disable-background-networking",
      "--password-store=basic",
      "--use-mock-keychain",
      "--remote-debugging-address=127.0.0.1",
      "--remote-debugging-port=0",
      `--user-data-dir=${profile}`,
      "about:blank",
    ],
    { stdio: ["ignore", "ignore", "pipe"], detached: process.platform !== "win32" },
  );

  let ws;
  t.after(async () => {
    try { ws?.close(); } catch {}
    if (chromeChild.pid) {
      if (process.platform === "win32") {
        spawn("taskkill", ["/pid", String(chromeChild.pid), "/f", "/t"], { stdio: "ignore" });
      } else {
        try { process.kill(-chromeChild.pid, "SIGKILL"); } catch { chromeChild.kill("SIGKILL"); }
      }
    }
    await sleep(300);
    await viteServer.close();
    await backend.close();
    if (prevTarget === undefined) delete process.env.VITE_DEV_BACKEND_TARGET;
    else process.env.VITE_DEV_BACKEND_TARGET = prevTarget;
    try {
      await rm(scratch, { recursive: true, force: true, maxRetries: 15, retryDelay: 200 });
    } catch (err) {
      if (!(process.platform === "win32" && err?.code === "EBUSY")) throw err;
    }
  });

  const { port: cdpPort } = await waitFor(async () => {
    try {
      const txt = await readFile(join(profile, "DevToolsActivePort"), "utf8");
      const [p, ep] = txt.trim().split(/\r?\n/);
      if (/^\d+$/.test(p) && ep?.startsWith("/devtools/browser/")) return { port: Number(p) };
    } catch {}
    return null;
  }, "Chrome DevToolsActivePort");

  const pages = await waitFor(async () => {
    try {
      const r = await fetch(`http://127.0.0.1:${cdpPort}/json/list`);
      if (r.ok) return await r.json();
    } catch {}
    return null;
  }, "CDP /json/list");

  const page = pages.find((p) => p.type === "page") || pages[0];
  ws = new WebSocket(page.webSocketDebuggerUrl);
  await new Promise((res, rej) => {
    ws.addEventListener("open", res);
    ws.addEventListener("error", rej);
  });

  const cdp = new Cdp(ws);
  await cdp.send("Page.enable");
  await cdp.send("Runtime.enable");
  await cdp.send("Emulation.setDeviceMetricsOverride", { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false });

  async function setSessionToken(tokenValue) {
    await cdp.eval(`(() => {
      const btn = [...document.querySelectorAll("button")].find(b => /Sign in \\(token\\)|Switch session/.test(b.textContent || ""));
      btn.click();
    })()`);
    await waitFor(() => cdp.eval(`!!document.querySelector('input[type="password"]')`), "password input");
    await cdp.eval(`(() => {
      const input = document.querySelector('input[type="password"]');
      const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
      setter.call(input, ${JSON.stringify(tokenValue)});
      input.dispatchEvent(new Event("input", { bubbles: true }));
      input.form.requestSubmit();
    })()`);
    await waitFor(() => cdp.eval(`!document.querySelector('input[type="password"]')`), "password input closed");
  }

  // 1. Anonymous 401 + 7-stage journey bar + supervised label
  await cdp.send("Page.navigate", { url: `${appUrl}/operator/events` });
  await waitFor(() => cdp.eval(`(document.body?.innerText ?? "").includes("401, not signed in")`), "401 refusal");
  assert.equal(await cdp.eval(`document.querySelectorAll('[data-testid="operator-journey-bar"] a').length`), 7);
  assert.equal(await cdp.eval(`(document.querySelector("#operator-sidebar")?.textContent || "").includes("supervised")`), true);

  // 2. Sign in as Workspace Alpha + 7-stage navigation + zero token storage
  await setSessionToken("tok-ws-alpha-operator");
  await waitFor(() => cdp.eval(`(document.body?.innerText ?? "").includes("run-alpha-01")`), "Alpha event");
  assert.equal(await cdp.eval(`Object.keys(localStorage).some(k => /token|auth|bearer/i.test(k))`), false);
  assert.equal(await cdp.eval(`Object.keys(sessionStorage).some(k => /token|auth|bearer/i.test(k))`), false);

  for (const [route, marker] of [
    ["/operator/consulting-research", "Consulting"],
    ["/operator/first-phase", "First-phase evidence cockpit"],
    ["/operator/research", "Portfolio"],
    ["/operator/performance", "Owner performance"],
    ["/operator/approval-ledger", "built-in demo fixture"],
    ["/operator/services", "Service delivery workbench"],
  ]) {
    await cdp.eval(`document.querySelector('[data-testid="operator-journey-bar"] a[href="${route}"]').click()`);
    await waitFor(
      () =>
        cdp.eval(
          `window.location.pathname === ${JSON.stringify(route)} && document.querySelector('[data-testid="operator-journey-bar"] a[aria-current="page"]')?.getAttribute("href") === ${JSON.stringify(route)} && (document.querySelector("#operator-main")?.innerText || "").includes(${JSON.stringify(marker)})`,
        ),
      route,
    );
  }

  // 3. Switch to Workspace Beta -> Alpha data cleared immediately
  await cdp.eval(`document.querySelector('[data-testid="operator-journey-bar"] a[href="/operator/events"]').click()`);
  await waitFor(() => cdp.eval(`(document.body?.innerText ?? "").includes("run-alpha-01")`), "Alpha event return");
  await setSessionToken("tok-ws-beta-operator");
  await waitFor(() => cdp.eval(`(document.body?.innerText ?? "").includes("run-beta-99")`), "Beta event");
  assert.equal(await cdp.eval(`(document.body?.innerText ?? "").includes("run-alpha-01")`), false);

  // 4. Service Delivery Workbench: 503 never silently substitutes demo rows; explicit opt-in works and clears on switch
  backend.setWorkbenchFail503(true);
  await cdp.eval(`document.querySelector('[data-testid="operator-journey-bar"] a[href="/operator/services"]').click()`);
  await waitFor(
    () => cdp.eval(`(document.body?.innerText ?? "").includes("No demo data was substituted")`),
    "workbench 503 honest failure",
  );
  await cdp.eval(`[...document.querySelectorAll("button")].find(b => (b.textContent || "").includes("Load demo fixtures")).click()`);
  await waitFor(
    () => cdp.eval(`[...document.querySelectorAll("button")].some(b => (b.textContent || "").includes("Exit demo fixtures"))`),
    "workbench explicit demo opt-in",
  );
  backend.setWorkbenchFail503(false);

  // 5. Services mutation output clears on workspace switch (Outlet key={sessionEpoch})
  await cdp.eval(`document.querySelector('#operator-sidebar a[href="/services"]').click()`);
  await waitFor(
    () => cdp.eval(`window.location.pathname === "/services" && (document.body?.innerText ?? "").includes("Run diagnostic")`),
    "Services page",
  );
  await cdp.eval(`[...document.querySelectorAll("button")].find(b => (b.textContent || "").includes("Run diagnostic")).click()`);
  await waitFor(() => cdp.eval(`(document.body?.innerText ?? "").includes("ue-ws-beta-internal")`), "Beta service result");
  await setSessionToken("tok-ws-alpha-operator");
  await waitFor(() => cdp.eval(`!(document.body?.innerText ?? "").includes("ue-ws-beta-internal")`), "Services wiped on workspace switch");

  // 6. Creatives 500 error shows QueryErrorNotice + Retry recovers once backend is back
  backend.setCreativesFail500(true);
  await cdp.eval(`document.querySelector('#operator-sidebar a[href="/creatives"]').click()`);
  await waitFor(
    () => cdp.eval(`(document.body?.innerText ?? "").includes("Showing no fabricated fallback data")`),
    "creatives 500 alert",
  );
  backend.setCreativesFail500(false);
  await cdp.eval(`[...document.querySelectorAll('[role="alert"] button')].find(b => (b.textContent || "").includes("Retry")).click()`);
  await waitFor(() => cdp.eval(`(document.body?.innerText ?? "").includes("hook-desk-lamp-v1")`), "creatives retry recovery");

  // 7. Viewer 403 -> Expired 401 -> Sign out
  await cdp.eval(`document.querySelector('#operator-sidebar a[href="/operator/events"]').click()`);
  await waitFor(() => cdp.eval(`(document.body?.innerText ?? "").includes("run-alpha-01")`), "Alpha events");
  await setSessionToken("tok-ws-viewer-denied");
  await waitFor(() => cdp.eval(`(document.body?.innerText ?? "").includes("403, not permitted")`), "403 refusal");
  assert.equal(await cdp.eval(`(document.body?.innerText ?? "").includes("run-alpha-01")`), false);

  await setSessionToken("tok-expired-999");
  await waitFor(() => cdp.eval(`(document.body?.innerText ?? "").includes("401, not signed in")`), "401 expired");

  await cdp.eval(`[...document.querySelectorAll("button")].find(b => (b.getAttribute("aria-label") || "").includes("Sign out")).click()`);
  await waitFor(() => cdp.eval(`[...document.querySelectorAll("button")].some(b => (b.textContent || "").includes("Sign in (token)"))`), "signed out");

  // 8. Mobile 375x812 drawer inert/Escape + isolated Client Workspace
  await cdp.send("Emulation.setDeviceMetricsOverride", { width: 375, height: 812, deviceScaleFactor: 2, mobile: true });
  await sleep(200);
  await cdp.eval(`document.querySelector("#operator-nav-toggle").click()`);
  await waitFor(() => cdp.eval(`document.querySelector("#operator-main")?.hasAttribute("inert") === true`), "drawer inert");
  await cdp.send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await cdp.send("Input.dispatchKeyEvent", { type: "keyUp", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 });
  await waitFor(() => cdp.eval(`document.querySelector("#operator-main")?.hasAttribute("inert") === false`), "Escape closes drawer");

  await cdp.send("Page.navigate", { url: `${appUrl}/client/profile` });
  await waitFor(() => cdp.eval(`(document.body?.innerText ?? "").includes("Client Workspace")`), "Client Workspace");
  assert.equal(await cdp.eval(`!document.querySelector("#operator-sidebar") && !document.querySelector('[data-testid="operator-journey-bar"]')`), true);
});
