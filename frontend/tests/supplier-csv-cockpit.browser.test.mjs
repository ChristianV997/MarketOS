import { test } from "node:test";
import assert from "node:assert/strict";
import { spawn } from "node:child_process";
import { mkdtemp, readFile, rm, writeFile } from "node:fs/promises";
import { setTimeout as sleep } from "node:timers/promises";
import { join } from "node:path";
import { tmpdir } from "node:os";
import { existsSync } from "node:fs";

const chromePaths = [
  "C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe",
  "C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe",
  process.env.CHROME_BIN,
].filter(Boolean);

let chromeBin = chromePaths.find(p => existsSync(p));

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
    const result = await this.send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise: true });
    return result.result?.value;
  }
}

function observeProcess(child, label) {
  let spawnError;
  let stderrTail = "";
  child.stderr?.on("data", chunk => { stderrTail = (stderrTail + chunk).slice(-2000); });
  const exited = new Promise(resolve => {
    child.once("exit", resolve);
    child.once("error", error => { spawnError = error; resolve(); });
  });
  return {
    stderr: () => stderrTail,
    assertRunning() {
      if (spawnError) throw new Error(`${label} failed to start (${spawnError.code ?? spawnError.name})`);
      if (child.exitCode !== null || child.signalCode !== null) {
        throw new Error(`${label} exited before readiness (code=${child.exitCode}, signal=${child.signalCode})`);
      }
    },
    async stop() {
      const running = child.exitCode === null && child.signalCode === null;
      if (child.pid && process.platform !== "win32") {
        // Chrome's helpers outlive the main process and keep writing to the
        // profile, so kill its whole process group (see detached below).
        try { process.kill(-child.pid, "SIGKILL"); } catch { child.kill("SIGKILL"); }
      } else if (child.pid && running) {
        const killer = spawn("taskkill", ["/pid", String(child.pid), "/f", "/t"], { stdio: "ignore" });
        const killerExited = new Promise((resolve) => {
          killer.once("exit", (code) => resolve(code === 0));
          killer.once("error", () => resolve(false));
        });
        const treeKilled = await Promise.race([
          killerExited,
          sleep(2500, undefined, { ref: false }).then(() => false),
        ]);
        if (!treeKilled) {
          try { killer.kill(); } catch {}
          try { child.kill(); } catch {}
        }
      }
      const stopped = await Promise.race([
        exited.then(() => true),
        sleep(2500, undefined, { ref: false }).then(() => false),
      ]);
      // A helper that left the group must not keep the test process alive.
      child.stderr?.destroy();
      if (!stopped) throw new Error(`${label} did not exit during cleanup`);
    },
  };
}

async function waitForReady(probe, processState, label, timeoutMs = 15_000) {
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline) {
    processState.assertRunning();
    const result = await probe();
    if (result !== undefined) {
      processState.assertRunning();
      return result;
    }
    await sleep(250);
  }
  processState.assertRunning();
  throw new Error("Timeout waiting for " + label);
}

async function waitJson(url, processState) {
  return waitForReady(async () => {
    try {
      const res = await fetch(url, { signal: AbortSignal.timeout(1000) });
      if (res.ok) return await res.json();
    } catch {}
  }, processState, url);
}

async function waitForChromeEndpoint(profile, processState, timeoutMs) {
  return waitForReady(async () => {
    // Chrome writes the actual OS-assigned port and browser endpoint when ready.
    let marker;
    try { marker = await readFile(join(profile, "DevToolsActivePort"), "utf8"); }
    catch (error) { if (error.code !== "ENOENT") throw error; return undefined; }
    const [port, endpoint] = marker.trim().split(/\r?\n/);
    const number = Number(port);
    if (/^\d+$/.test(port) && Number.isInteger(number) && number > 0 && number <= 65535 &&
        endpoint?.startsWith("/devtools/browser/")) {
      return { port: number, endpoint };
    }
  }, processState, "Chrome-assigned DevTools port", timeoutMs);
}

// A cold Chrome on a loaded CI runner can take far longer than usual to start, or
// stall without ever publishing its port. Wait generously (the waiter returns as
// soon as the port appears and fails at once if Chrome exits), then relaunch once
// with a fresh profile.
async function launchChrome({ command, args, scratch, attempts = 2, timeoutMs = 60_000 }) {
  for (let attempt = 1; ; attempt++) {
    const profile = join(scratch, `chrome-profile-${attempt}`);
    const child = spawn(command, [...args, `--user-data-dir=${profile}`, "about:blank"], {
      stdio: ["ignore", "ignore", "pipe"],
      detached: process.platform !== "win32",
    });
    const state = observeProcess(child, "Chrome");
    try {
      return { state, ...(await waitForChromeEndpoint(profile, state, timeoutMs)) };
    } catch (error) {
      await state.stop();
      if (attempt >= attempts) {
        throw new Error(`${error.message} (attempt ${attempt}/${attempts})\n${state.stderr()}`);
      }
    }
  }
}

test("Browser startup waits for a complete DevTools port marker and rejects an exited process", async (t) => {
  const profile = await mkdtemp(join(tmpdir(), "marketos-devtools-marker-"));
  t.after(() => rm(profile, { recursive: true, force: true }));
  const marker = join(profile, "DevToolsActivePort");
  let probes = 0;
  const running = {
    assertRunning() { probes++; },
  };
  await writeFile(marker, "not-ready");
  // Simulate Chrome's asynchronously completed marker, using the real waiter.
  const publishMarker = sleep(50).then(() => writeFile(marker, "39877\n/devtools/browser/test-id"));
  assert.deepEqual(await waitForChromeEndpoint(profile, running), { port: 39877, endpoint: "/devtools/browser/test-id" });
  await publishMarker;
  assert.ok(probes >= 2);

  const exited = observeProcess(spawn(process.execPath, ["-e", "process.exit(7)"], { stdio: "ignore" }), "Chrome");
  t.after(() => exited.stop());
  const absentProfile = join(profile, "absent");
  await assert.rejects(waitForChromeEndpoint(absentProfile, exited), /Chrome exited before readiness \(code=7,/);
});

test("A browser that never publishes its port is relaunched once with a fresh profile", async (t) => {
  const dir = await mkdtemp(join(tmpdir(), "marketos-devtools-relaunch-"));
  t.after(() => rm(dir, { recursive: true, force: true, maxRetries: 3, retryDelay: 100 }));
  const fake = join(dir, "fake-chrome.mjs");
  await writeFile(fake, `
    import { mkdirSync, writeFileSync } from "node:fs";
    const profile = process.argv.find((a) => a.startsWith("--user-data-dir=")).split("=")[1];
    mkdirSync(profile, { recursive: true });
    if (profile.endsWith("-2")) writeFileSync(profile + "/DevToolsActivePort", "39877\\n/devtools/browser/second");
    else process.stderr.write("first launch stalls\\n");
    setInterval(() => {}, 1000);
  `);
  const launch = (options) => launchChrome({ command: process.execPath, args: [fake], scratch: dir, timeoutMs: 3000, ...options });

  const launched = await launch();
  t.after(() => launched.state.stop());
  assert.equal(launched.port, 39877);
  assert.equal(launched.endpoint, "/devtools/browser/second");

  await assert.rejects(launch({ attempts: 1 }), /Chrome-assigned DevTools port \(attempt 1\/1\)[\s\S]*first launch stalls/);
});

test("Supplier CSV Preview - Browser Interaction", { skip: !chromeBin }, async (t) => {
  const scratch = await mkdtemp(join(tmpdir(), "marketos-supplier-csv-"));
  const CSV_PATH = join(scratch, "test-catalog.csv");
  const BAD_CSV_PATH = join(scratch, "bad-catalog.csv");
  let viteServer, chromeState, ws;
  t.after(async () => {
    try {
      ws?.close();
    } finally {
      try {
        await chromeState?.stop();
      } finally {
        try {
          await viteServer?.close();
        } finally {
          try {
            await rm(scratch, { recursive: true, force: true, maxRetries: 15, retryDelay: 200 });
          } catch (err) {
            if (!(process.platform === "win32" && err?.code === "EBUSY")) {
              throw err;
            }
          }
        }
      }
    }
  });

  // Write test CSVs
  await writeFile(CSV_PATH, "candidate_id,supplier_title,supplier,unit_cost,shipping_cost,currency\nc-123,Test Widget,manual,12.50,5.00,USD\n");
  await writeFile(BAD_CSV_PATH, "candidate_id,supplier_title,unit_cost\nc-999,InvalidRow,invalidcost\nc-999,DuplicateRow,1.00"); // Missing shipping, invalid cost, duplicate ID

  const frontendDir = existsSync(join(process.cwd(), "frontend", "package.json"))
    ? join(process.cwd(), "frontend")
    : process.cwd();
  // Use the installed Vite server API with an OS-assigned loopback port as well.
  const { createServer } = await import("vite");
  viteServer = await createServer({
    root: frontendDir,
    server: { host: "127.0.0.1", port: 0, strictPort: true, open: false },
  });
  await viteServer.listen(0);
  const address = viteServer.httpServer?.address();
  assert.ok(address && typeof address === "object" && address.port > 0, "Vite assigned a live port");
  const VITE_PORT = address.port;

  // Start Chrome without the first-run and background network work that can delay it.
  const chrome = await launchChrome({
    command: chromeBin,
    scratch,
    args: [
      "--headless=new",
      "--disable-gpu",
      "--disable-dev-shm-usage",
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-extensions",
      "--disable-background-networking",
      "--disable-component-update",
      "--disable-default-apps",
      "--disable-sync",
      "--password-store=basic",
      "--use-mock-keychain",
      "--remote-debugging-address=127.0.0.1",
      "--remote-debugging-port=0",
    ],
  });
  chromeState = chrome.state;
  const { port: CDP_PORT, endpoint } = chrome;
  const version = await waitJson(`http://127.0.0.1:${CDP_PORT}/json/version`, chromeState);
  const browserSocket = new URL(version.webSocketDebuggerUrl);
  assert.equal(browserSocket.origin, `ws://127.0.0.1:${CDP_PORT}`);
  assert.equal(browserSocket.pathname, endpoint, "CDP belongs to the launched Chrome profile");
  const pages = await waitJson(`http://127.0.0.1:${CDP_PORT}/json/list`, chromeState);
  const page = pages.find(p => p.type === "page") || pages[0];

  const pageSocket = new URL(page.webSocketDebuggerUrl);
  assert.equal(pageSocket.origin, browserSocket.origin, "Page belongs to the launched Chrome instance");
  ws = new WebSocket(pageSocket);

  await new Promise((res, rej) => {
    ws.addEventListener("open", res);
    ws.addEventListener("error", rej);
  });

  const cdp = new Cdp(ws);
  await cdp.send("Page.enable");
  await cdp.send("Runtime.enable");
  await cdp.send("DOM.enable");
  await cdp.send("Network.enable");

  const networkRequests = [];
  ws.addEventListener("message", (ev) => {
    const msg = JSON.parse(ev.data);
    if (msg.method === "Network.requestWillBeSent") {
      networkRequests.push({ url: msg.params.request.url, method: msg.params.request.method });
    }
  });

  await t.test("Load cockpit, select file, verify parse output and selection constraints", async () => {
    await cdp.send("Page.navigate", { url: `http://127.0.0.1:${VITE_PORT}/operator/first-phase` });

    // Wait for page hydration
    await sleep(1000);

    // Wait for React to render the file input
    for (let i = 0; i < 40; i++) {
      const hasInput = await cdp.eval(`!!document.querySelector('input[type="file"]')`);
      if (hasInput) break;
      await sleep(200);
    }

    const preUploadRequestCount = networkRequests.length;

    // Set file input
    let doc = await cdp.send("DOM.getDocument", { depth: -1 });
    let fileInputNode = await cdp.send("DOM.querySelector", { nodeId: doc.root.nodeId, selector: 'input[type="file"]' });

    for (let i = 0; i < 20; i++) {
      if (fileInputNode.nodeId) break;
      await sleep(200);
      doc = await cdp.send("DOM.getDocument", { depth: -1 });
      fileInputNode = await cdp.send("DOM.querySelector", { nodeId: doc.root.nodeId, selector: 'input[type="file"]' });
    }

    assert.ok(fileInputNode.nodeId, "File input found");

    await cdp.send("DOM.setFileInputFiles", {
      files: [CSV_PATH],
      nodeId: fileInputNode.nodeId
    });

    // Wait for CSV preview to render
    for (let i = 0; i < 20; i++) {
      const hasTable = await cdp.eval(`!!document.querySelector('table[aria-label="Supplier Catalog CSV Preview"]')`);
      if (hasTable) break;
      await sleep(200);
    }

    const postUploadRequests = networkRequests.slice(preUploadRequestCount);
    const apiRequests = postUploadRequests.filter(req =>
      req.method !== "GET" || req.url.includes("/upload")
    );
    assert.strictEqual(apiRequests.length, 0, "Preview must remain local/draft-only, no upload requests allowed");

    // Verify row rendered correctly
    const rowContent = await cdp.eval(`document.querySelector('tbody tr td:nth-child(3)')?.textContent || ""`);
    assert.match(rowContent, /c-123/, "Candidate ID should be rendered");

    // Click the row
    await cdp.eval(`document.querySelector('tbody tr')?.click()`);
    await sleep(200);

    // Verify selection (should be selected because it's valid)
    const isSelected = await cdp.eval(`document.querySelector('tbody tr')?.classList.contains('bg-indigo-950/50')`);
    assert.ok(isSelected, "Valid row should be selectable");
  });

  await t.test("Invalid rows cannot be selected", async () => {
    // Clear preview
    await cdp.eval(`document.querySelector('button[aria-label="Clear CSV preview"]')?.click()`);
    await sleep(200);

    // Upload bad CSV
    let doc = await cdp.send("DOM.getDocument", { depth: -1 });
    let fileInputNode = await cdp.send("DOM.querySelector", { nodeId: doc.root.nodeId, selector: 'input[type="file"]' });

    for (let i = 0; i < 20; i++) {
      if (fileInputNode.nodeId) break;
      await sleep(200);
      doc = await cdp.send("DOM.getDocument", { depth: -1 });
      fileInputNode = await cdp.send("DOM.querySelector", { nodeId: doc.root.nodeId, selector: 'input[type="file"]' });
    }

    await cdp.send("DOM.setFileInputFiles", { files: [BAD_CSV_PATH], nodeId: fileInputNode.nodeId });

    for (let i = 0; i < 20; i++) {
      const hasIssues = await cdp.eval(`document.querySelector('tbody tr td:last-child')?.textContent || ""`);
      if (hasIssues.includes("malformed_unit_cost")) break;
      await sleep(200);
    }

    // Check validation errors are rendered
    const hasIssues = await cdp.eval(`document.querySelector('tbody tr td:last-child')?.textContent || ""`);
    assert.match(hasIssues, /malformed_unit_cost/, "Should show validation issues");

    // Verify invalid row is not interactive (no role="button", no tabindex="0")
    const invalidRole = await cdp.eval(`document.querySelector('tbody tr')?.getAttribute('role')`);
    const invalidTabIndex = await cdp.eval(`document.querySelector('tbody tr')?.getAttribute('tabindex')`);
    assert.strictEqual(invalidRole, null, "Invalid row must not have role='button'");
    assert.strictEqual(invalidTabIndex, null, "Invalid row must not have tabIndex");

    // Try clicking invalid row
    await cdp.eval(`document.querySelector('tbody tr')?.click()`);
    await sleep(200);

    // Verify it is NOT selected
    const isSelected = await cdp.eval(`document.querySelector('tbody tr')?.classList.contains('bg-indigo-950/50')`);
    assert.strictEqual(isSelected, false, "Invalid row must NOT become selected");

    // Try keyboard Enter on invalid row
    await cdp.eval(`
      const tr = document.querySelector('tbody tr');
      tr?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    `);
    await sleep(200);
    const isSelectedKey = await cdp.eval(`document.querySelector('tbody tr')?.classList.contains('bg-indigo-950/50')`);
    assert.strictEqual(isSelectedKey, false, "Invalid row must NOT become selected via keyboard");
  });

  await t.test("Valid rows support keyboard navigation with Enter key selection", async () => {
    // Clear preview
    await cdp.eval(`document.querySelector('button[aria-label="Clear CSV preview"]')?.click()`);
    await sleep(200);

    // Re-upload valid CSV
    let doc = await cdp.send("DOM.getDocument", { depth: -1 });
    let fileInputNode = await cdp.send("DOM.querySelector", { nodeId: doc.root.nodeId, selector: 'input[type="file"]' });
    await cdp.send("DOM.setFileInputFiles", { files: [CSV_PATH], nodeId: fileInputNode.nodeId });

    for (let i = 0; i < 20; i++) {
      const hasTable = await cdp.eval(`!!document.querySelector('table[aria-label="Supplier Catalog CSV Preview"]')`);
      if (hasTable) break;
      await sleep(200);
    }

    // Verify valid row has role="button" and tabindex="0"
    const validRole = await cdp.eval(`document.querySelector('tbody tr')?.getAttribute('role')`);
    const validTabIndex = await cdp.eval(`document.querySelector('tbody tr')?.getAttribute('tabindex')`);
    assert.strictEqual(validRole, "button", "Valid row must have role='button'");
    assert.strictEqual(validTabIndex, "0", "Valid row must have tabindex='0'");

    // Focus valid row and press Enter
    await cdp.eval(`
      const tr = document.querySelector('tbody tr');
      tr?.focus();
      tr?.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter', bubbles: true }));
    `);
    await sleep(200);

    // Verify row was selected
    const isSelected = await cdp.eval(`document.querySelector('tbody tr')?.classList.contains('bg-indigo-950/50')`);
    assert.ok(isSelected, "Valid row should be selected via Enter key");
  });
});
