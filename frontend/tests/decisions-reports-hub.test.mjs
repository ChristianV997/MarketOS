import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import ReactDOMServer from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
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
