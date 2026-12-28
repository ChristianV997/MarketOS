import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";
import { mount, until } from "./helpers/mini-dom.mjs";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import ReactDOMServer from "react-dom/server";
import { importSrc } from "./helpers/load-ts.mjs";

globalThis.__IMPORT_META__ = { env: {} };
globalThis.location = window.location; // posthog-js reads it while loading; analytics stays off without a key
// React reads <select>.options, which the small test DOM leaves out.
Object.defineProperty(Object.getPrototypeOf(document.createElement("select")), "options", {
  get() { return this.childNodes.filter((node) => node.tagName === "OPTION"); },
});
// No garbage-collection timers, so the test process can end.
const newClient = () => new QueryClient({ defaultOptions: { mutations: { gcTime: Infinity, networkMode: "always" } } });

const {
  formatServiceReportMarkdown,
  normalizeServiceResult,
} = await importSrc("features/growth-services-hub/contracts/serviceResults.ts");
const { ServiceResultVisualizer } = await importSrc("features/growth-services-hub/ServiceResultVisualizer.tsx");

const servicesPage = await readFile(new URL("../src/pages/Services.tsx", import.meta.url), "utf8");
const adapterSource = await readFile(
  new URL("../src/features/growth-services-hub/contracts/serviceResults.ts", import.meta.url),
  "utf8",
);

const SERVICE_IDS = [
  "product_audit", "unit_economics", "ecommerce_operator", "creative_growth",
  "customer_intelligence", "digital_product", "sales_automation", "profit_stack_advisor",
];

test("the Services page is the only set of service forms, and every form shows its report", async () => {
  for (const id of SERVICE_IDS) assert.ok(servicesPage.includes(`resultPanels.${id};`), id);
  const { default: Services } = await importSrc("pages/Services.tsx");
  const html = ReactDOMServer.renderToStaticMarkup(
    React.createElement(QueryClientProvider, { client: newClient() }, React.createElement(Services)),
  );
  for (const name of [
    "Product Research", "Unit Economics", "E-commerce Operator", "Creative Growth",
    "Customer Intelligence", "Digital Products", "Sales Automation", "Profit Stack Advisor",
  ]) assert.equal(html.split(`>${name}</p>`).length - 1, 1, name);
  await assert.rejects(readFile(new URL("../src/features/growth-services-hub/GrowthServicesHub.tsx", import.meta.url)));
});

test("Margin Sensitivity offers the backend's values and starts at its default", () => {
  const offered = [...servicesPage.matchAll(/<option value="(\w+)">/g)].map((match) => match[1]);
  assert.deepEqual(offered, ["low_cost_validation", "standard", "premium_brand"]);
  assert.match(servicesPage, /useState\("standard"\)/);
});

test("clicking a Services form shows the server's verdict, its warnings and the raw response", async () => {
  const payload = {
    readiness: { ready: false, blocked_reasons: ["no kill criteria exists"], status: "ready_for_client_service" },
    decision: { decision: "blocked", roas: null, status: "needs_live_data" },
    warnings: ["roas was ignored"],
    experiment_id: "exp-1",
  };
  const sent = [];
  globalThis.fetch = async (url) => {
    sent.push(String(url));
    return new Response(JSON.stringify(payload), { status: 200 });
  };
  const { default: Services } = await importSrc("pages/Services.tsx");
  const screen = await mount(
    React.createElement(QueryClientProvider, { client: newClient() }, React.createElement(Services)),
  );
  await screen.click("Evaluate readiness + decision");
  await until(() => screen.text().includes("E-commerce Operator Report"), "the report");
  const text = screen.text();
  assert.ok(!text.includes("[object Object]"));
  assert.ok(text.includes("verdict: blocked"));
  assert.ok(text.includes("roas was ignored"));
  assert.ok(text.includes("no kill criteria exists"));
  assert.ok(text.includes('"experiment_id": "exp-1"'), "the raw response stays on the page");
  assert.doesNotMatch(sent[0], /live_action/);

  globalThis.fetch = async () => new Response("{}", { status: 403 });
  await screen.click("Evaluate readiness + decision");
  await until(() => /403/.test(screen.text()) && /not permitted/i.test(screen.text()), "the refusal");
  assert.ok(!screen.text().includes("E-commerce Operator Report"), "a refusal shows no report");
  screen.unmount();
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

test("a backslash in server text cannot split an exported table row", () => {
  const report = normalizeServiceResult("profit_stack_advisor", { result: { note: String.raw`a\|b` } });
  assert.ok(formatServiceReportMarkdown(report).includes(String.raw`| a\\\|b |`));
});

test("missing payload normalizes safely to no_data", () => {
  const report = normalizeServiceResult("digital_product", null);
  assert.equal(report.verdict, "no_data");
  assert.equal(report.metrics.length, 0);
});

test("a verdict is only ever one the server gave", () => {
  const verdict = (id, payload) => normalizeServiceResult(id, payload).verdict;
  // Shapes from services/*/schemas.py. `status` says how far the module is built, not how the run went.
  assert.equal(verdict("ecommerce_operator", { readiness: { ready: false }, decision: { decision: "blocked" } }), "blocked");
  assert.equal(verdict("digital_product", { result: { validation: { verdict: "unsafe" }, status: "ready_for_client_service" } }), "unsafe");
  assert.equal(verdict("product_audit", { result: { recommendation: "no_live_data" } }), "no_live_data");
  assert.equal(verdict("profit_stack_advisor", { result: { recommendation: { status: "not_yet_supported" } } }), "not_yet_supported");
  for (const payload of [
    { result: { hooks: ["a"], status: "ready_for_client_service" } },
    { status: "ok", result: {} },
    { decision: {} },
    {},
  ]) {
    const report = normalizeServiceResult("creative_growth", payload);
    assert.equal(report.verdict, "no_verdict");
    assert.match(formatServiceReportMarkdown(report), /\*\*Verdict:\*\* none given by the server/);
  }
});

test("no field is dropped: nulls, lists, nested values and warnings all reach the report and export", () => {
  const many = Object.fromEntries(Array.from({ length: 30 }, (_, i) => [`field_${i}`, i]));
  const report = normalizeServiceResult("profit_stack_advisor", {
    result: {
      ...many,
      geo_margin: null,
      target_customer: "",
      recommendation: { warnings: ["Postiz requires legal approval"], a: { b: { c: { d: "deep" } } } },
      steps: ["one", "two | three"],
      scenarios: [{ name: "base" }, { name: "high" }],
      long: "x".repeat(300),
    },
    experiment_id: "exp-9",
  });
  const value = (label) => report.metrics.find((metric) => metric.label === label)?.value;
  assert.equal(value("field_29"), "29");
  assert.equal(value("geo_margin"), "null");
  assert.equal(value("target_customer"), "(empty)");
  assert.equal(value("recommendation.a.b.c.d"), "deep");
  assert.equal(value("steps"), "one; two | three");
  assert.equal(value("scenarios"), "2 items, listed in the raw response");
  assert.equal(value("long").length, 300);
  assert.equal(value("experiment_id"), "exp-9");
  assert.deepEqual(report.warnings, ["Postiz requires legal approval"]);
  const md = formatServiceReportMarkdown(report);
  for (const metric of report.metrics) assert.ok(md.includes(`| \`${metric.label}\` |`), metric.label);
  assert.ok(md.includes("two \\| three"), "a pipe in a value must not split the table row");

  const html = ReactDOMServer.renderToStaticMarkup(
    React.createElement(ServiceResultVisualizer, { serviceId: "profit_stack_advisor", data: { result: many } }),
  );
  assert.match(html, /Show the other 14 fields/);
  assert.match(html, /field_29/);
});

test("money and percentages never share a chart axis, and timestamps are not charted", () => {
  const { chartSeries } = normalizeServiceResult("unit_economics", {
    result: { gross_margin: 30, gross_margin_pct: 75, required_roas: 1.6, contribution_margin: 0.58, payment_fee_pct: 0.0349, generated_at: 1798439753.2 },
  });
  const unit = Object.fromEntries(chartSeries.map((point) => [point.name, point.unit]));
  assert.deepEqual(unit, { gross_margin: "money", gross_margin_pct: "percent", required_roas: "other", contribution_margin: "other", payment_fee_pct: "other" });
});

test("the services page computes no economics formulas", () => {
  for (const formula of [
    "price - cost",
    "break_even_roas",
    "break_even_cac",
    "contribution_before_cac",
    "contribution_after_cac",
    "refund_lag_exposure",
  ]) {
    assert.equal(servicesPage.includes(formula), false, `page must not compute ${formula}`);
    assert.equal(adapterSource.includes(formula), false, `adapter must not compute ${formula}`);
  }
});
