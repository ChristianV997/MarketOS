import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { importSrc } from "./helpers/load-ts.mjs";

const {
  formatServiceReportMarkdown,
  normalizeServiceResult,
} = await importSrc("features/growth-services-hub/contracts/serviceResults.ts");
const { GROWTH_SERVICE_TABS } = await importSrc("features/growth-services-hub/GrowthServicesHub.tsx");

const hubSource = await readFile(
  new URL("../src/features/growth-services-hub/GrowthServicesHub.tsx", import.meta.url),
  "utf8",
);
const adapterSource = await readFile(
  new URL("../src/features/growth-services-hub/contracts/serviceResults.ts", import.meta.url),
  "utf8",
);

test("growth services hub exposes all five advisory modules", () => {
  assert.deepEqual(
    GROWTH_SERVICE_TABS.map((t) => t.id),
    [
      "digital_product",
      "sales_automation",
      "profit_stack_advisor",
      "customer_intelligence",
      "ecommerce_operator",
    ],
  );
});

test("normalizer extracts server metrics, warnings, verdict, and chart series without mutating values", () => {
  const report = normalizeServiceResult("profit_stack_advisor", {
    status: "ok",
    result: {
      verdict: "assumed_review_required",
      warnings: ["supplier_proof_missing", "supplier_proof_missing"],
      score: 0.72,
      nested: { monthly_cost: 99, label: "starter" },
    },
  });
  assert.equal(report.verdict, "assumed_review_required");
  assert.deepEqual(report.warnings, ["supplier_proof_missing"]);
  assert.ok(report.chartSeries.some((p) => p.name === "score" && p.value === 0.72));
  assert.ok(report.chartSeries.some((p) => p.name === "nested.monthly_cost" && p.value === 99));

  const md = formatServiceReportMarkdown(report);
  assert.match(md, /# MarketOS Service Report — Profit Stack Advisor/);
  assert.match(md, /supplier_proof_missing/);
  assert.match(md, /No live action authority/);
});

test("missing payload normalizes safely to no_data", () => {
  const report = normalizeServiceResult("digital_product", null);
  assert.equal(report.verdict, "no_data");
  assert.equal(report.metrics.length, 0);
});

test("ecommerce operator locks live_action to false and hub computes no economics formulas", () => {
  assert.match(hubSource, /live_action:\s*false/);
  for (const formula of [
    "price - cost",
    "break_even_roas",
    "break_even_cac",
    "contribution_before_cac",
    "contribution_after_cac",
    "refund_lag_exposure",
  ]) {
    assert.equal(hubSource.includes(formula), false, `hub must not compute ${formula}`);
    assert.equal(adapterSource.includes(formula), false, `adapter must not compute ${formula}`);
  }
});
