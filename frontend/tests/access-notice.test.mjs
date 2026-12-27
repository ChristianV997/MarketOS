import assert from "node:assert/strict";
import { test } from "node:test";

import React from "react";
import ReactDOMServer from "react-dom/server";

import { importSrc } from "./helpers/load-ts.mjs";

globalThis.__IMPORT_META__ = { env: {} }; // no analytics key, same-origin API

test("refused operator data is announced instead of shown as zeros", async () => {
  const { AccessNotice } = await importSrc("components/AccessNotice.tsx");
  const { ApiRequestError } = await importSrc("lib/apiRequest.ts");
  const html = (error) => ReactDOMServer.renderToStaticMarkup(React.createElement(AccessNotice, { error }));
  assert.match(html(new ApiRequestError(401, "/snapshot")), /Sign in to load operator data/);
  assert.match(html(new ApiRequestError(503, "/snapshot")), /may not be set up/);
  assert.match(html(new ApiRequestError(401, "/snapshot")), /data was not loaded/);
  assert.equal(html(new ApiRequestError(500, "/snapshot")), "");
  assert.equal(html(null), "");
});
