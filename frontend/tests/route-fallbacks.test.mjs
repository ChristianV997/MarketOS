import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

import React from "react";
import ReactDOMServer from "react-dom/server";
import { createStaticHandler, createStaticRouter, StaticRouterProvider } from "react-router-dom";

import { importSrc } from "./helpers/load-ts.mjs";

async function render(routes, path) {
  const handler = createStaticHandler(routes);
  const context = await handler.query(new Request(`http://app.test${path}`));
  const router = createStaticRouter(handler.dataRoutes, context);
  return ReactDOMServer.renderToStaticMarkup(React.createElement(StaticRouterProvider, { router, context, hydrate: false }));
}

test("a screen that throws is replaced by a reload message, without the developer's error", async () => {
  const { RouteError } = await importSrc("components/RouteFallbacks.tsx");
  const html = await render(
    [{ path: "/", errorElement: React.createElement(RouteError), loader: () => { throw new Error("chunk-5f3a missing"); }, element: null }],
    "/",
  );
  assert.match(html, /This screen could not be shown/);
  assert.match(html, /<button[^>]*>Reload<\/button>/);
  assert.doesNotMatch(html, /chunk-5f3a/);
});

test("an unknown address offers the way back", async () => {
  const { NotFound } = await importSrc("components/RouteFallbacks.tsx");
  const html = await render([{ path: "*", element: React.createElement(NotFound) }], "/nope");
  assert.match(html, /There is no screen at this address/);
  assert.match(html, /href="\/"/);
});

test("both layouts catch screen errors inside their navigation, and unknown addresses are handled", async () => {
  const main = await readFile(new URL("../src/main.tsx", import.meta.url), "utf8");
  assert.equal(main.match(/errorElement: <RouteError \/>/g)?.length, 2);
  assert.match(main, /path: "\*", element: <NotFound \/>/);
});
