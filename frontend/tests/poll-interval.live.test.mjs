// A mounted screen's polling over time, with the clock under the test's control.
import { mount, until } from "./helpers/mini-dom.mjs";

import assert from "node:assert/strict";
import { after, mock, test } from "node:test";
import { createElement } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { importSrc } from "./helpers/load-ts.mjs";

mock.timers.enable({ apis: ["setInterval"] });
const { useRiskStatus } = await importSrc("lib/api");

let status = 401;
let calls = 0;
globalThis.fetch = async () => {
  calls += 1;
  return new Response("{}", { status });
};

let shown = "";
function RiskReader() {
  const { error, data } = useRiskStatus();
  shown = data ? "data" : error ? String(error.status) : "asking";
  return null;
}

// No garbage-collection timers, so the test process can end.
const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity, retry: false } } });
const app = (open) => createElement(QueryClientProvider, { client }, open && createElement(RiskReader));
const screen = await mount(app(false));
after(() => {
  screen.unmount();
  client.clear();
});

const settle = () => new Promise((resolve) => setTimeout(resolve, 20));
async function reopen() {
  screen.render(app(false));
  await settle();
  shown = "";
  screen.render(app(true));
}
async function pass(ms) {
  mock.timers.tick(ms);
  await settle();
}

test("a refused screen asks once and then waits", async () => {
  screen.render(app(true));
  await until(() => shown === "401", "the refusal");
  await pass(60_000);
  assert.equal(calls, 1);
});

test("opening it again asks once more, and a success restores the pace", async () => {
  status = 200;
  calls = 0;
  await reopen();
  await until(() => shown === "data", "the data");
  await pass(5_000);
  await pass(5_000);
  assert.equal(calls, 3);
});

test("an unavailable server is asked once a minute", async () => {
  status = 503;
  await pass(5_000); // the poll that finds the server unavailable
  calls = 0;
  await pass(5_000);
  assert.equal(calls, 0);
  await pass(60_000);
  assert.equal(calls, 1);
});
