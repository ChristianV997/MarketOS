// The mounted notice following real polled reads: it appears, stays while asking again, and clears.
import { mount, until } from "./helpers/mini-dom.mjs";

import assert from "node:assert/strict";
import { after, test } from "node:test";
import { createElement } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { importSrc } from "./helpers/load-ts.mjs";

const { useCampaigns } = await importSrc("lib/api");
const { LoadFailureNotice } = await importSrc("components/LoadFailureNotice");

let reply = () => new Response("{}", { status: 500 });
globalThis.fetch = async () => reply();

function CampaignReader() {
  useCampaigns();
  return null;
}

// No garbage-collection timers, so the test process can end.
const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity, retry: false } } });
const app = (reading) =>
  createElement(QueryClientProvider, { client }, createElement(LoadFailureNotice), reading && createElement(CampaignReader));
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
