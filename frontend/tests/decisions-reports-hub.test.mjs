import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import ReactDOMServer from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { mount, until } from "./helpers/mini-dom.mjs";
import { importSrc } from "./helpers/load-ts.mjs";

globalThis.__IMPORT_META__ = { env: {} };

const {
  buildExecutiveReportMarkdown,
  normalizePredictionErrors,
  normalizeReadiness,
  normalizeSimulationScores,
} = await importSrc("features/decisions-reports-hub/contracts/reportsAdapter.ts");

test("readiness normalizer preserves blocked, fixture_only, and unavailable statuses honestly", () => {
  const missing = normalizeReadiness("Phase 1", null);
  assert.equal(missing.status, "unavailable");
  assert.equal(missing.honestBlocked, true);

  const fixture = normalizeReadiness("Phase 1", {
    overall_status: "fixture_only",
    blocking_gates: ["cj_credentials_missing_for_live_supplier_proof"],
    advisory_warnings: ["evaluation_report_not_supplied"],
    next_best_action: "import offline supplier evidence",
  });
  assert.equal(fixture.honestBlocked, true);
  assert.equal(fixture.blockingCount, 1);

  const md = buildExecutiveReportMarkdown({
    generatedAt: "2026-12-28T00:00:00Z",
    phase: "EXPLORE",
    phase1: fixture,
    deployment: missing,
    predictionErrors: [],
    simulationScores: [],
    decisionCount: 2,
    causalEdgeCount: 3,
    banditSummary: "ok",
  });
  assert.match(md, /fixture_only/);
  assert.match(md, /cj_credentials_missing_for_live_supplier_proof/);
  assert.match(md, /preserved verbatim/i);
});

test("prediction error and simulation score normalizers skip non-finite entries", () => {
  const errs = normalizePredictionErrors([{ error: -0.25 }, { error: "bad" }, { abs_error: 0.5 }]);
  assert.equal(errs.length, 2);
  assert.equal(errs[0].absError, 0.25);

  const sims = normalizeSimulationScores([{ product: "Lantern", score: 2.1 }, { product: "Bad", score: NaN }]);
  assert.deepEqual(sims, [{ name: "Lantern", score: 2.1 }]);
});

test("Replay page renders DecisionsReportsHub and ReplayInspector without client-side economics math", async () => {
  const adapterSrc = await readFile(
    new URL("../src/features/decisions-reports-hub/contracts/reportsAdapter.ts", import.meta.url),
    "utf8",
  );
  for (const formula of ["price - cost", "break_even_roas", "break_even_cac"]) {
    assert.equal(adapterSrc.includes(formula), false);
  }
  const { default: Replay } = await importSrc("pages/Replay.tsx");
  const client = new QueryClient();
  const html = ReactDOMServer.renderToStaticMarkup(
    React.createElement(
      QueryClientProvider,
      { client },
      React.createElement(MemoryRouter, null, React.createElement(Replay)),
    ),
  );
  assert.ok(html.includes("Replay Inspector"));
  assert.ok(html.includes("Readiness, Calibration"));
});

// Shapes from evaluation/commerce/readiness.py, backend/deployment/readiness.py and api/routes/*.
const PHASE1 = { overall_status: "ready", blocking_gates: [], advisory_warnings: [], next_best_action: "run_pack" };
const DEPLOYMENT = {
  overall_status: "blocked",
  blocking_gates: ["event_read_path_not_under_artifacts"],
  advisory_warnings: [],
  recommended_next_action: "configure_cj_readonly_secrets_and_run_preflight",
};
const BACKEND = {
  "/phase": { phase: { phase: "EXPLORE", cycles_in_phase: 3 }, allocation: { total: 500 } },
  "/prediction_errors": { errors: [], calibration: {}, total_updates: 0 },
  "/simulation/scores": { scores: [{ product: "Lantern", predicted_roas: 2.1, rank_score: 0.81 }], total: 1 },
  "/causal": [{ from: "ctr", to: "roas", weight: 0.4 }],
  "/bandit": { arms: ["hook-a"], alpha: 1 },
  "/capital_allocation": { total_budget: 1, allocations: [] },
  "/decisions": [{ action: {}, score: 1 }],
  "/api/phase1/readiness": PHASE1,
  "/api/deployment/readiness": DEPLOYMENT,
};

globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
Object.getPrototypeOf(document.createElement("div")).getBoundingClientRect = () => ({ width: 0, height: 0 });

async function openHub(respond) {
  globalThis.fetch = async (url) => respond(new URL(String(url), "http://localhost").pathname);
  const { DecisionsReportsHub } = await importSrc("features/decisions-reports-hub/DecisionsReportsHub.tsx");
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: Infinity } } });
  const screen = await mount(
    React.createElement(QueryClientProvider, { client }, React.createElement(DecisionsReportsHub)),
  );
  await until(() => screen.text().includes("Export JSON"), "the hub");
  const files = {};
  URL.createObjectURL = (blob) => { files.last = blob; return "blob:test"; };
  URL.revokeObjectURL = () => {};
  Object.getPrototypeOf(document.createElement("a")).click = () => {};
  return {
    screen,
    client,
    async exported(kind) {
      await screen.click(`Export ${kind}`);
      return files.last.text();
    },
    close() {
      screen.unmount();
      client.clear();
    },
  };
}

test("only an explicit ready status with a reported, empty list of gates reads as ready", () => {
  const notReady = (payload) => normalizeReadiness("Gate", payload).honestBlocked;
  assert.equal(notReady(PHASE1), false);
  for (const status of ["partially_ready", "ready_to_run_manually", "not_ready", "rate_limited", "brand_new_status", "", {}, undefined]) {
    assert.equal(notReady({ overall_status: status, blocking_gates: [] }), true, String(status));
  }
  assert.equal(notReady({ overall_status: "ready", blocking_gates: ["x"] }), true);
  assert.equal(notReady({ overall_status: "ready" }), true, "no list of gates is not an empty list");
  assert.equal(normalizeReadiness("Gate", { overall_status: {} }).status, "unknown");
  assert.equal(normalizeReadiness("Gate", null).blockingCount, null, "a gate that was not read has no count");
});

test("the server's recommended next action is shown, and none is made up", () => {
  assert.equal(normalizeReadiness("Deployment", DEPLOYMENT).nextAction, "configure_cj_readonly_secrets_and_run_preflight");
  assert.equal(normalizeReadiness("Phase 1", PHASE1).nextAction, "run_pack");
  assert.equal(normalizeReadiness("Gate", { overall_status: "blocked" }).nextAction, "none given by the server");
});

test("simulation scores read the rank_score the API sends", () => {
  assert.deepEqual(normalizeSimulationScores(BACKEND["/simulation/scores"]), [{ name: "Lantern", score: 0.81 }]);
});

test("the hub shows what the API sent, and an empty answer still reads as empty", async () => {
  const hub = await openHub((path) => Response.json(BACKEND[path]));
  await until(() => hub.screen.text().includes("Phase: EXPLORE"), "the phase");
  await until(() => hub.screen.text().includes("No prediction error data yet."), "the empty chart");
  await until(() => hub.screen.text().includes("Next: configure_cj_readonly_secrets_and_run_preflight"), "the advice");
  const text = hub.screen.text();
  assert.ok(!text.includes("[object Object]"));
  assert.ok(!text.includes("not loaded"));
  const markdown = await hub.exported("Markdown");
  assert.match(markdown, /\*\*Phase:\*\* `EXPLORE`/);
  assert.match(markdown, /\*\*Decisions Loaded:\*\* 1/);
  assert.doesNotMatch(markdown, /Not Loaded|\[object Object\]/);
  hub.close();
});

for (const [name, respond, reason] of [
  ["401", () => new Response("{}", { status: 401 }), /401, not signed in/],
  ["403", () => new Response("{}", { status: 403 }), /403, not permitted/],
  ["503", () => new Response("{}", { status: 503 }), /503, service unavailable/],
  ["no backend", () => { throw new TypeError("Failed to fetch"); }, /No response from the backend/],
  ["an error body with HTTP 200", () => Response.json({ error: "internal_error", scores: [] }), /HTTP 200/],
]) {
  test(`a failed read (${name}) is never drawn or exported as zero or empty`, async () => {
    const hub = await openHub(respond);
    await until(() => !hub.screen.text().includes("loading"), "every read to settle");
    const text = hub.screen.text();
    assert.match(text, reason);
    assert.doesNotMatch(text, /data yet|Blocking gates: 0|Causal Graph0|Phase: unknown/);
    const markdown = await hub.exported("Markdown");
    assert.match(markdown, /\*\*Decisions Loaded:\*\* not loaded/);
    assert.match(markdown, /\*\*Causal Edges:\*\* not loaded/);
    assert.match(markdown, /Blocking Gates \(not loaded\)/);
    assert.match(markdown, /## Not Loaded/);
    assert.match(markdown, reason);
    assert.doesNotMatch(markdown, /none$/m);
    const { snapshot, decisions, allocation } = JSON.parse(await hub.exported("JSON"));
    assert.equal(decisions, null);
    assert.equal(allocation, null);
    for (const key of ["phase", "decisionCount", "causalEdgeCount", "predictionErrors", "simulationScores", "banditSummary"]) {
      assert.equal(snapshot[key], null, key);
    }
    assert.equal(snapshot.notLoaded.length, 9);
    hub.close();
  });
}

test("a read that fails after it once worked is not shown as current", async () => {
  let up = true;
  const hub = await openHub((path) => (up ? Response.json(BACKEND[path]) : new Response("{}", { status: 403 })));
  await until(() => hub.screen.text().includes("Phase: EXPLORE"), "the phase");
  up = false;
  await hub.client.refetchQueries();
  await until(() => hub.screen.text().includes("403, not permitted"), "the refusal");
  assert.ok(!hub.screen.text().includes("Phase: EXPLORE"));
  hub.close();
});

test("a failed read stays failed while the page asks again", async () => {
  let hang = false;
  const hub = await openHub(() => (hang ? new Promise(() => {}) : new Response("{}", { status: 401 })));
  await until(() => hub.screen.text().includes("401, not signed in"), "the refusal");
  await until(() => !hub.screen.text().includes("loading"), "every read to settle");
  hang = true;
  void hub.client.refetchQueries();
  await until(() => hub.client.isFetching() > 0, "a new attempt");
  await new Promise((resolve) => setTimeout(resolve, 20));
  assert.ok(hub.screen.text().includes("401, not signed in"));
  assert.ok(!hub.screen.text().includes("loading"));
  hub.close();
});
