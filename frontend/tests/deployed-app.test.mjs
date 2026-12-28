/**
 * Faults that only show on the deployed app: page addresses on Vercel, and table
 * columns that read a field the API never sends.
 *
 * Rows mirror `GET /snapshot` (backend/runtime/models.py DecisionRecord) and
 * `GET /campaigns` (api/routes/dashboard_panels.py).
 */
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import React from "react";
import ReactDOMServer from "react-dom/server";
import { MemoryRouter } from "react-router-dom";

import { importSrc } from "./helpers/load-ts.mjs";

globalThis.__IMPORT_META__ = { env: {} }; // no analytics key, same-origin API

async function render(modulePath, data) {
  const { default: Page } = await importSrc(modulePath);
  const client = new QueryClient();
  for (const [key, value] of Object.entries(data)) client.setQueryData([key], value);
  const page = React.createElement(MemoryRouter, null, React.createElement(Page));
  return ReactDOMServer.renderToStaticMarkup(React.createElement(QueryClientProvider, { client }, page));
}

test("opening or reloading a page address on Vercel serves the app, an API read does not", async () => {
  const { rewrites } = JSON.parse(await readFile(new URL("../vercel.json", import.meta.url), "utf8"));
  const serves = (path, accept) =>
    rewrites.some(
      (rule) =>
        rule.destination === "/index.html" &&
        new RegExp(`^${rule.source}$`).test(path) &&
        rule.has.every((h) => h.type === "header" && h.key === "accept" && new RegExp(`^${h.value}$`).test(accept)),
    );
  const navigation = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8";
  const main = await readFile(new URL("../src/main.tsx", import.meta.url), "utf8");
  const pages = [...main.matchAll(/path: "(\/[^"]*)"/g)].map((m) => m[1]);
  assert.ok(pages.length > 10, "page routes found in main.tsx");
  for (const path of pages) assert.ok(serves(path, navigation), path);
  // With no API base set, these share the page's origin and must keep failing as missing.
  for (const path of ["/campaigns", "/metrics", "/api/events"]) assert.ok(!serves(path, "*/*"), path);
});

test("the decision log names the product each decision row carries", async () => {
  const html = await render("pages/Dashboard.tsx", {
    snapshot: {
      recent_decisions: [{ product: "solar lantern", roas: 1.3, ctr: 0.02, cvr: 0.1, label: "NEUTRAL", env_regime: "stable" }],
    },
  });
  assert.match(html, /<th[^>]*>Product<\/th><th[^>]*>ROAS<\/th><th[^>]*>CTR<\/th><th[^>]*>CVR/);
  assert.match(html, /<td[^>]*>solar lantern<\/td>/);
});

test("the campaigns table shows the region each campaign row carries", async () => {
  const html = await render("pages/Campaigns.tsx", {
    campaigns: [{ campaign_id: "camp_nz_009", geo: "NZ", roas: 2.1, spend: 10, revenue: 21, ctr: 0.02, status: "hold", sample: true }],
  });
  assert.match(html, /<td[^>]*>NZ<\/td>/);
});
