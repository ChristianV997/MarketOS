/**
 * The dashboard reads the field names the backend actually sends.
 *
 * Payloads below mirror `GET /snapshot` (backend/runtime/state.py RuntimeSnapshot), `GET /creatives`
 * and the flat envelopes `/ws` sends (backend/pubsub/broker.py envelope_dict).
 */
import assert from "node:assert/strict";
import { test } from "node:test";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import ReactDOMServer from "react-dom/server";
import { MemoryRouter } from "react-router-dom";
import { loadConfigFromFile } from "vite";

import { importSrc } from "./helpers/load-ts.mjs";

globalThis.__IMPORT_META__ = { env: {} }; // no analytics key, same-origin API

const SNAPSHOT = {
  ts: 1, type: "snapshot", cycle: 4321, phase: "EXPLORE", capital: 900, avg_roas: 1.4, win_rate: 0.625,
  regime: "volatile_regime", signal_count: 77,
  top_signals: [{ product: "solar lantern", score: 0.8, source: "reddit", velocity: 0.4, platform: "", ts: 1 }],
  top_playbooks: [], patterns: { top_hooks: [], hook_scores: {} }, recent_decisions: [],
  worker_status: {}, simulation_scores: [],
};

async function render(modulePath, data) {
  const { default: Page } = await importSrc(modulePath);
  const client = new QueryClient();
  for (const [key, value] of Object.entries(data)) client.setQueryData([key], value);
  const page = React.createElement(MemoryRouter, null, React.createElement(Page));
  return ReactDOMServer.renderToStaticMarkup(React.createElement(QueryClientProvider, { client }, page));
}

test("the dashboard shows the REST snapshot when the live feed sends none", async () => {
  const html = await render("pages/Dashboard.tsx", { snapshot: SNAPSHOT });
  for (const shown of ["volatile_regime", "4,321 cycles", "62.5%", ">77<", "solar lantern"]) {
    assert.ok(html.includes(shown), shown);
  }
});

test("the header shows the snapshot's cycle", async () => {
  const html = await render("components/layout/Shell.tsx", { snapshot: SNAPSHOT });
  assert.match(html, /cycle <span[^>]*>4,321</);
});

test("the Signals page lists the snapshot's signals", async () => {
  const html = await render("pages/Signals.tsx", { snapshot: SNAPSHOT });
  assert.ok(html.includes("solar lantern"));
});

test("the Creatives page lists the live variant leaderboard, never the static sample hooks", async () => {
  const html = await render("pages/Creatives.tsx", {
    creatives: {
      hooks_ranking: [{ hook: "sample hook", roas: 3.2, ctr: 0.04, views: 48200 }],
      clip_performance: [], sequence_performance: [],
      variant_leaderboard: [{ variant: "variant-17", avg_roas: 2.25, count: 9 }],
    },
  });
  assert.ok(html.includes("variant-17"));
  assert.ok(html.includes("2.25"));
  assert.ok(!html.includes("sample hook"));
});

test("live envelopes are flat, so the store reads them without a data wrapper", async () => {
  const { useWsStore } = await importSrc("store/ws.ts");
  const send = (message) => useWsStore.getState().handleMessage(message);

  send({ ...SNAPSHOT, type: "snapshot" });
  send({ type: "tick", capital: 912, avg_roas: 1.7 });
  send({ type: "worker", worker: "_run_feedback_collection", status: "ok" });
  send({ type: "task_inventory", summary: { total: 1 }, tasks: [] });

  const state = useWsStore.getState();
  assert.equal(state.snapshot.cycle, 4321);
  assert.equal(state.capitalHistory.at(-1)[1], 912);
  assert.equal(state.roasHistory.at(-1)[1], 1.7);
  assert.equal(state.lastWorker, "_run_feedback_collection");
  assert.equal(state.taskInventory.summary.total, 1);
});

test("an unavailable workbench answer is not presented as an empty fixture", async () => {
  const { adaptServiceProjection } = await importSrc("features/service-delivery-workbench/lib/adaptServiceProjection.ts");
  const adapted = adaptServiceProjection({
    schema_version: "service-engagement-projection-v1", availability: "unavailable", engagements: [],
    diagnostics: ["service_delivery_workspace_identity_unavailable"],
  }, "live-get");
  assert.equal(adapted.projection.availability, "unavailable");
});

test("reloading a dashboard page in dev serves the app, while API calls still reach the backend", async () => {
  const { config } = await loadConfigFromFile({ command: "serve", mode: "development" }, "vite.config.ts");
  const proxied = Object.entries(config.server.proxy);
  const bypass = (url, accept) => {
    const [, options] = proxied.find(([context]) => new RegExp(context).test(url)) ?? [];
    return options?.bypass?.({ url, headers: { accept } });
  };
  for (const page of ["/campaigns", "/creatives", "/risk", "/runtime"]) {
    assert.equal(bypass(page, "text/html,application/xhtml+xml"), "/index.html", page);
    assert.equal(bypass(page, "*/*"), undefined, page);
  }
});

test("sample campaign rows are labelled as samples, never as tracked campaigns", async () => {
  const row = { campaign_id: "camp_us_001", roas: 2.7, spend: 450, revenue: 1215, ctr: 0.023, status: "scale" };
  const sample = await render("pages/Campaigns.tsx", { campaigns: [{ ...row, sample: true }], geo: [], accounts: [] });
  assert.ok(sample.includes("Sample data"));
  assert.ok(sample.includes("Sample campaigns"));
  assert.ok(!sample.includes("Active Campaigns"));
  assert.ok(!sample.includes("tracked"));

  const real = await render("pages/Campaigns.tsx", { campaigns: [row], geo: [], accounts: [] });
  assert.ok(!real.includes("Sample"));
  assert.ok(real.includes("Active Campaigns"));
});

test("the product audit form says when an audit gave no verdict", async () => {
  const { AuditWarnings } = await importSrc("pages/Services.tsx");
  const html = (response) => ReactDOMServer.renderToStaticMarkup(React.createElement(AuditWarnings, { response }));
  const shown = html({ result: { recommendation: "no_live_data", warnings: ["The product was not evaluated."] } });
  assert.match(shown, /No verdict: live data is missing/);
  assert.match(shown, /The product was not evaluated\./);
  assert.equal(html({ result: { recommendation: "green", warnings: [] } }), "");
  assert.equal(html(undefined), "");
});
