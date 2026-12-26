import assert from "node:assert/strict";
import { readFile, readdir } from "node:fs/promises";
import { afterEach, mock, test } from "node:test";
import ts from "typescript";

import { importSrc } from "./helpers/load-ts.mjs";

const auth = await importSrc("lib/authToken.ts");
const api = await importSrc("lib/apiRequest.ts");
const apiBase = await importSrc("lib/apiBase.ts");

const TOKEN = "test-token.abc";
const realFetch = globalThis.fetch;

afterEach(() => {
  auth.setAuthTokenProvider(null);
  globalThis.fetch = realFetch;
});

function stubFetch(status = 200, body = {}) {
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push({ url, init });
    return new Response(JSON.stringify(body), { status });
  };
  return calls;
}

test("without a login no Authorization header is sent", async () => {
  const calls = stubFetch();
  assert.equal(await auth.readAuthToken(), null);
  await api.apiJson("/snapshot");
  assert.equal(calls[0].url, "/snapshot");
  assert.equal(calls[0].init.headers.has("authorization"), false);
  assert.equal(calls[0].init.redirect, undefined);
});

test("with a token the request carries it, keeps caller headers and refuses redirects", async () => {
  const calls = stubFetch();
  auth.setAuthTokenProvider(async () => TOKEN);
  await api.apiJson("/cycle", { method: "POST", headers: { "Content-Type": "application/json" } });
  assert.equal(calls[0].init.headers.get("authorization"), `Bearer ${TOKEN}`);
  assert.equal(calls[0].init.headers.get("content-type"), "application/json");
  assert.equal(calls[0].init.method, "POST");
  assert.equal(calls[0].init.redirect, "error");
});

test("a path that could leave the API base is refused before any request", async () => {
  const calls = stubFetch();
  auth.setAuthTokenProvider(() => TOKEN);
  for (const path of ["//evil.example/x", "/\\evil.example/x", "https://evil.example/x", "evil"]) {
    await assert.rejects(api.apiFetch(path), /API path/);
  }
  assert.equal(calls.length, 0);
});

test("a failing or unusable provider means signed out, and the value never reaches an error", async () => {
  auth.setAuthTokenProvider(() => { throw new Error("boom"); });
  assert.equal(await auth.readAuthToken(), null);
  for (const bad of ["", "   ", "two words", "line\nbreak", 42]) {
    auth.setAuthTokenProvider(() => bad);
    assert.equal(await auth.readAuthToken(), null, JSON.stringify(bad));
  }
});

test("401/403/503 are reported as an action that did not happen", async () => {
  auth.setAuthTokenProvider(() => TOKEN);
  for (const [status, words] of [[401, /not signed in/i], [403, /not permitted/i], [503, /unavailable/i]]) {
    stubFetch(status);
    const error = await api.apiJson("/risk/killswitch/activate", { method: "POST" }).then(
      () => assert.fail("must reject"),
      (reason) => reason,
    );
    assert.equal(error.status, status);
    assert.equal(api.isAccessRefusal(error), true);
    const message = api.describeActionFailure(error);
    assert.match(message, words);
    assert.match(message, /did not happen/);
    assert.equal(`${message} ${error.message}`.includes(TOKEN), false);
  }
});

test("other failures are reported as not confirmed", () => {
  const server = new api.ApiRequestError(500, "/cycle");
  assert.equal(api.isAccessRefusal(server), false);
  assert.match(api.describeActionFailure(server), /HTTP 500.*not confirmed/i);
  assert.match(api.describeActionFailure(new TypeError("Failed to fetch")), /no response.*not confirmed/i);
});

test("one request helper: no other module builds its own fetch for the operator API", async () => {
  for (const path of ["lib/api.ts", "lib/canonicalEventsApi.ts", "components/CommandCenter.tsx", "components/MobileCommandCenter.tsx"]) {
    const source = await readFile(new URL(`../src/${path}`, import.meta.url), "utf8");
    assert.doesNotMatch(source, /\bfetch\(/, path);
    assert.match(source, /apiRequest/, path);
  }
});

test("the token is never persisted or logged", async () => {
  for (const path of ["lib/authToken.ts", "lib/apiRequest.ts", "hooks/useWebSocket.ts"]) {
    const source = await readFile(new URL(`../src/${path}`, import.meta.url), "utf8");
    assert.doesNotMatch(source, /localStorage|sessionStorage|indexedDB|document\.cookie|console\./, path);
  }
});

// ── /ws ──────────────────────────────────────────────────────────────────
// Runs the real hook source against a minimal stand-in for the four React
// hooks it uses (one "mount", then unmount).
const wsSource = await readFile(new URL("../src/hooks/useWebSocket.ts", import.meta.url), "utf8");

function mountHook() {
  const sockets = [];
  class FakeWebSocket {
    static OPEN = 1;
    constructor(url, protocols) {
      this.url = url;
      this.protocols = protocols;
      this.closed = false;
      sockets.push(this);
    }
    close() { this.closed = true; }
  }
  const cells = [];
  const effects = [];
  const react = {
    useState: (initial) => {
      const cell = { value: initial };
      cells.push(cell);
      return [cell.value, (next) => { cell.value = next; }];
    },
    useRef: (initial) => ({ current: initial }),
    useCallback: (fn) => fn,
    useEffect: (fn) => { effects.push(fn); },
  };
  const modules = { react, "../lib/authToken.ts": auth, "../lib/apiBase.ts": apiBase };
  const code = ts.transpileModule(wsSource, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  const module = { exports: {} };
  new Function("require", "module", "exports", "WebSocket", "window", "location", code)(
    (name) => modules[name] ?? assert.fail(`unexpected import ${name}`),
    module,
    module.exports,
    FakeWebSocket,
    globalThis,
    { href: "https://app.example/risk" },
  );
  module.exports.useWebSocket(() => {});
  const cleanups = effects.map((effect) => effect());
  return {
    sockets,
    status: () => cells[0].value,
    unmount: () => cleanups.forEach((cleanup) => cleanup?.()),
  };
}

const settle = () => new Promise((resolve) => setImmediate(resolve));

test("/ws: with no token no socket is opened and the state is signed_out", async () => {
  const hook = mountHook();
  await settle();
  assert.equal(hook.sockets.length, 0);
  assert.equal(hook.status(), "signed_out");
  hook.unmount();
});

test("/ws: a token is offered as the two subprotocols, never in the URL", async () => {
  auth.setAuthTokenProvider(() => TOKEN);
  const hook = mountHook();
  await settle();
  assert.equal(hook.sockets.length, 1);
  assert.equal(hook.sockets[0].url, "wss://app.example/ws");
  assert.deepEqual(hook.sockets[0].protocols, ["marketos.events.v1", `bearer.${TOKEN}`]);
  hook.sockets[0].onopen();
  assert.equal(hook.status(), "live");
  hook.unmount();
  assert.equal(hook.sockets[0].closed, true);
});

test("/ws: a policy refusal is final", async () => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval"] });
  try {
    auth.setAuthTokenProvider(() => TOKEN);
    const hook = mountHook();
    await settle();
    hook.sockets[0].onclose({ code: 1008 });
    mock.timers.tick(60_000);
    await settle();
    assert.equal(hook.sockets.length, 1);
    assert.equal(hook.status(), "unavailable");
    hook.unmount();
  } finally {
    mock.timers.reset();
  }
});

test("/ws: a refused handshake is retried a bounded number of times, then unavailable", async () => {
  mock.timers.enable({ apis: ["setTimeout", "setInterval"] });
  try {
    auth.setAuthTokenProvider(() => TOKEN);
    const hook = mountHook();
    await settle();
    for (let i = 0; i < 10; i += 1) {
      hook.sockets.at(-1).onclose({ code: 1006 });
      mock.timers.tick(20_000);
      await settle();
    }
    assert.equal(hook.sockets.length, 6);
    assert.equal(hook.status(), "unavailable");
    hook.unmount();
  } finally {
    mock.timers.reset();
  }
});

test("/ws: signing in later connects, signing out closes", async () => {
  const hook = mountHook();
  await settle();
  auth.setAuthTokenProvider(() => TOKEN);
  await settle();
  assert.equal(hook.sockets.length, 1);
  auth.setAuthTokenProvider(null);
  await settle();
  assert.equal(hook.sockets[0].closed, true);
  assert.equal(hook.status(), "signed_out");
  hook.unmount();
});

test("/ws follows the configured API base so the token goes nowhere else", () => {
  assert.equal(apiBase.resolveSocketUrl("/ws", "http://localhost:5173/x", ""), "ws://localhost:5173/ws");
  assert.equal(apiBase.resolveSocketUrl("/ws", "https://app.example/x", "https://api.example"), "wss://api.example/ws");
  assert.equal(apiBase.resolveSocketUrl("/ws", "https://app.example/x", "/backend"), "wss://app.example/backend/ws");
});

test("the operator header reports the real socket state", async () => {
  const shell = await readFile(new URL("../src/components/layout/Shell.tsx", import.meta.url), "utf8");
  assert.match(shell, /= useWebSocket\(onMessage\)/);
  assert.match(shell, /LIVE_STATUS_LABEL\[/);
});

test("operator controls show the failure to the operator", async () => {
  for (const path of ["pages/Dashboard.tsx", "pages/Campaigns.tsx", "components/CommandCenter.tsx", "components/MobileCommandCenter.tsx"]) {
    const source = await readFile(new URL(`../src/${path}`, import.meta.url), "utf8");
    assert.match(source, /describeActionFailure/, path);
    assert.match(source, /role="alert"/, path);
  }
  const main = await readFile(new URL("../src/main.tsx", import.meta.url), "utf8");
  assert.match(main, /isAccessRefusal/);
  assert.match(main, /networkMode: "always"/);
});

test("the ecommerce operator form neither asks for nor sends a ROAS the backend ignores", async () => {
  const page = await readFile(new URL("../src/pages/Services.tsx", import.meta.url), "utf8");
  const form = page.slice(page.indexOf("function EcommerceOperatorForm"), page.indexOf("function ProductAuditForm"));
  assert.match(form, /mutation\.mutate\(\{ product \}\)/);
  assert.doesNotMatch(form, /roas/i);
  const client = await readFile(new URL("../src/lib/api.ts", import.meta.url), "utf8");
  const input = client.slice(client.indexOf("interface EcommerceOperatorInput"), client.indexOf("function useEcommerceOperator"));
  assert.doesNotMatch(input, /roas/i);
});
