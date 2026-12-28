import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

import { QueryClient, QueryObserver } from "@tanstack/react-query";
import React from "react";
import ReactDOMServer from "react-dom/server";

import { importSrc } from "./helpers/load-ts.mjs";

globalThis.__IMPORT_META__ = { env: {} }; // no analytics key, same-origin API

const settle = () => new Promise((resolve) => setTimeout(resolve, 5));

test("a failed read is reported while it keeps failing, and cleared once it loads", async () => {
  const { findLoadFailure } = await importSrc("components/LoadFailureNotice.tsx");
  const client = new QueryClient({ defaultOptions: { queries: { retry: false, gcTime: 0 } } });
  const cache = client.getQueryCache();
  const seen = new WeakMap();
  let answer = () => Promise.reject(new Error("boom"));
  const observer = new QueryObserver(client, { queryKey: ["campaigns"], queryFn: () => answer() });
  const stop = observer.subscribe(() => {});
  await settle();
  assert.equal(findLoadFailure(cache, seen)?.message, "boom");

  // The next poll is in flight: the library has dropped the error, the screen is still empty.
  let finish;
  answer = () => new Promise((resolve) => { finish = resolve; });
  observer.refetch();
  assert.equal(findLoadFailure(cache, seen)?.message, "boom");

  finish([]);
  await settle();
  assert.equal(findLoadFailure(cache, seen), null);
  stop();
  client.clear();
});

test("a failure from a screen that is gone is not reported", async () => {
  const { findLoadFailure } = await importSrc("components/LoadFailureNotice.tsx");
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  await client.prefetchQuery({ queryKey: ["left"], queryFn: () => Promise.reject(new Error("old")) });
  assert.equal(findLoadFailure(client.getQueryCache(), new WeakMap()), null);
  client.clear();
});

test("the notice names a refused or missing route and never shows other error text", async () => {
  const { LoadFailureText } = await importSrc("components/LoadFailureNotice.tsx");
  const { ApiRequestError } = await importSrc("lib/apiRequest.ts");
  const html = (error) => ReactDOMServer.renderToStaticMarkup(React.createElement(LoadFailureText, { error }));
  assert.match(html(new ApiRequestError(404, "/campaigns")), /404: \/campaigns/);
  assert.match(html(new SyntaxError("Unexpected token <")), /did not answer with data/);
  assert.doesNotMatch(html(new SyntaxError("Unexpected token <")), /Unexpected token/);
  assert.equal(html(null), "");
});

test("screen reads have a time limit that keeps the caller's cancel", async () => {
  const { readSignal, READ_TIMEOUT_MS } = await importSrc("lib/apiRequest.ts");
  const realTimeout = AbortSignal.timeout;
  const limit = new AbortController();
  AbortSignal.timeout = (ms) => { assert.equal(ms, READ_TIMEOUT_MS); return limit.signal; };
  try {
    const caller = new AbortController();
    const cancelled = readSignal(caller.signal);
    const waiting = readSignal();
    caller.abort();
    assert.equal(cancelled.aborted, true);
    assert.equal(waiting.aborted, false);
    limit.abort();
    assert.equal(waiting.aborted, true);
  } finally {
    AbortSignal.timeout = realTimeout;
  }
  const api = await readFile(new URL("../src/lib/api.ts", import.meta.url), "utf8");
  assert.match(api, /const get = .*readSignal\(signal\)/);
});
