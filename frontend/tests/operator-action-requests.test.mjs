// What the dashboard's action hooks actually put on the wire. The server side of the same
// requests is pinned in tests/identity/test_runtime_control_gates.py.
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { afterEach, test } from "node:test";
import ts from "typescript";

import { importSrc } from "./helpers/load-ts.mjs";

const apiRequest = await importSrc("lib/apiRequest.ts");
const source = await readFile(new URL("../src/lib/api.ts", import.meta.url), "utf8");
const realFetch = globalThis.fetch;

afterEach(() => {
  globalThis.fetch = realFetch;
});

// The real hook module, with useMutation reduced to "call mutationFn".
function loadHooks() {
  const modules = {
    "@tanstack/react-query": {
      useQuery: () => assert.fail("no query expected"),
      useQueryClient: () => ({ invalidateQueries: () => {} }),
      useMutation: (options) => ({ mutate: options.mutationFn }),
    },
    "./apiRequest.ts": apiRequest,
  };
  const code = ts.transpileModule(source, {
    compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
  }).outputText;
  const module = { exports: {} };
  new Function("require", "module", "exports", code)(
    (name) => modules[name] ?? assert.fail(`unexpected import ${name}`),
    module,
    module.exports,
  );
  return module.exports;
}

async function sent(hook, ...args) {
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push({ url, method: init.method, body: init.body });
    return new Response("{}", { status: 200 });
  };
  await loadHooks()[hook]().mutate(...args);
  assert.equal(calls.length, 1);
  return calls[0];
}

test("campaign override sends the action in the query string the route reads", async () => {
  assert.deepEqual(await sent("useCampaignOverride", { id: "camp_us_001", action: "kill" }), {
    url: "/campaigns/camp_us_001/override?action=kill",
    method: "POST",
    body: undefined,
  });
});

test("campaign override keeps the id inside its path segment", async () => {
  const request = await sent("useCampaignOverride", { id: "a/b?c", action: "hold" });
  assert.equal(request.url, "/campaigns/a%2Fb%3Fc/override?action=hold");
});

test("TikTok launch sends the chosen product in the query string", async () => {
  assert.deepEqual(await sent("useTikTokLaunch", "desk lamp & stand"), {
    url: "/tiktok/launch?product=desk+lamp+%26+stand",
    method: "POST",
    body: undefined,
  });
});

test("kill switch activation sends the reason as a JSON body", async () => {
  assert.deepEqual(await sent("useActivateKillSwitch", "ops-body"), {
    url: "/risk/killswitch/activate",
    method: "POST",
    body: JSON.stringify({ reason: "ops-body" }),
  });
});

test("the campaigns page launches only a product the operator named and shows a launch that did not run", async () => {
  const page = await readFile(new URL("../src/pages/Campaigns.tsx", import.meta.url), "utf8");
  assert.match(page, /tikTokLaunch\.mutate\(launchProduct\.trim\(\)\)/);
  assert.match(page, /disabled=\{tikTokLaunch\.isPending \|\| !launchProduct\.trim\(\)\}/);
  assert.match(page, /launchResult\.status !== "ok"/);
});
