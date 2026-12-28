// The mounted notice following real polled reads: it appears, stays while asking again, and clears.
import { mount, until } from "./helpers/mini-dom.mjs";

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { after, test } from "node:test";
import { createElement } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { importSrc } from "./helpers/load-ts.mjs";

const { useCampaigns, useSnapshot } = await importSrc("lib/api");
const { isReadTimeout } = await importSrc("lib/apiRequest");
const { LoadFailureNotice } = await importSrc("components/LoadFailureNotice");

let reply = () => new Response("{}", { status: 500 });
globalThis.fetch = async () => reply();

function CampaignReader() {
  useCampaigns();
  return null;
}
function SnapshotReader({ enabled }) {
  useSnapshot({ enabled });
  return null;
}

// No garbage-collection timers, so the test process can end.
const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity, retry: false } } });
const app = (reading, extra) =>
  createElement(
    QueryClientProvider,
    { client },
    createElement(LoadFailureNotice),
    reading && createElement(CampaignReader),
    extra,
  );
const screen = await mount(app(true));
after(() => {
  screen.unmount();
  client.clear();
});

const failed = () => screen.text().includes("Some data did not load");
const nextPoll = () => client.refetchQueries();

test("a failed load appears without anything being pressed", async () => {
  await until(failed, "the notice");
  assert.match(screen.text(), /500: \/campaigns/);
});

test("it stays while the next request is still unanswered", async () => {
  let answer;
  reply = () => new Promise((resolve) => (answer = resolve));
  const poll = nextPoll();
  await until(() => answer, "the next request");
  await new Promise((resolve) => setTimeout(resolve, 20));
  assert.ok(failed());
  answer(Response.json([]));
  await poll;
});

test("it clears when the data arrives", async () => {
  await until(() => !failed(), "the notice to clear");
});

test("it comes back on a later failure and goes with the screen that asked", async () => {
  reply = () => new Response("{}", { status: 500 });
  await nextPoll();
  await until(failed, "the notice again");
  screen.render(app(false));
  client.invalidateQueries({ refetchType: "none" });
  await until(() => !failed(), "the notice to leave with its screen");
});

test("it goes when the live feed takes over and the screen stops asking", async () => {
  reply = () => new Response("{}", { status: 500 });
  const reader = (enabled) => createElement(SnapshotReader, { enabled });
  screen.render(app(false, reader(true)));
  await until(failed, "the notice for the snapshot");
  screen.render(app(false, reader(false)));
  await until(() => !failed(), "the notice to clear once the query is switched off");
  screen.render(app(false));
});

test("a read that ran out of time warns at once instead of being tried again", async () => {
  let calls = 0;
  reply = () => {
    calls += 1;
    return Promise.reject(new DOMException("signal timed out", "TimeoutError"));
  };
  screen.render(app(false));
  client.clear();
  client.setDefaultOptions({ queries: { gcTime: Infinity, retry: (failures, error) => !isReadTimeout(error) && failures < 3 } });
  screen.render(app(true));
  await until(failed, "the notice after one attempt");
  assert.equal(calls, 1);
});

test("the app does not try a timed-out read again", () => {
  assert.equal(isReadTimeout(new Error("500")), false);
  const main = readFileSync(new URL("../src/main.tsx", import.meta.url), "utf8");
  assert.match(main, /retry: \(failures, error\) => [^\n]*!isReadTimeout\(error\) && failures < 3/);
});
