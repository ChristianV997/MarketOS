// Clicks the real Risk screen: stopping, turning the switch off, and the screen following the server.
import { mount, until } from "./helpers/mini-dom.mjs";

import assert from "node:assert/strict";
import { after, test } from "node:test";
import { createElement } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { importSrc } from "./helpers/load-ts.mjs";

const { default: Risk } = await importSrc("pages/Risk");

const server = { on: false, refuse: false, posts: [] };
globalThis.fetch = async (url, init = {}) => {
  if (init.method === "POST") {
    server.posts.push([String(url), init.body]);
    if (server.refuse) return new Response("{}", { status: 401 });
    server.on = String(url).endsWith("/activate");
    return Response.json({ kill_switch_active: server.on });
  }
  if (String(url).endsWith("/risk/status")) {
    return Response.json({
      kill_switch_active: server.on,
      kill_switch_reason: server.on ? "stopped from the Risk page" : "",
      spend_blocked: server.on,
      today_spend: 0,
      max_daily_spend: 100,
    });
  }
  return Response.json({ drawdown_pct: 0 });
};

const asked = [];
let answer = false;
window.confirm = (question) => {
  asked.push(question);
  return answer;
};

// No garbage-collection timers, so the test process can end.
const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity }, mutations: { gcTime: Infinity } } });
const screen = await mount(createElement(QueryClientProvider, { client }, createElement(Risk)));
after(() => {
  screen.unmount();
  client.clear();
});

test("one press stops spend and the screen shows the server's new state", async () => {
  await until(() => screen.text().includes("OPEN"), "the open spend gate");
  await screen.click("Stop new spend");
  await until(() => screen.button("Turn kill switch off"), "the screen to follow the server");
  assert.deepEqual(asked, []);
  assert.deepEqual(server.posts, [["/risk/killswitch/activate", '{"reason":"stopped from the Risk page"}']]);
  assert.match(screen.text(), /BLOCKED/);
  assert.match(screen.text(), /Kill switch: stopped from the Risk page/);
});

test("turning it off sends nothing without a yes", async () => {
  server.posts.length = 0;
  answer = false;
  await screen.click("Turn kill switch off");
  await new Promise((resolve) => setTimeout(resolve, 20));
  assert.equal(asked.length, 1);
  assert.deepEqual(server.posts, []);

  answer = true;
  await screen.click("Turn kill switch off");
  await until(() => screen.button("Stop new spend"), "the switch to show as off");
  assert.deepEqual(server.posts, [["/risk/killswitch/deactivate", undefined]]);
  assert.match(screen.text(), /OPEN/);
});

test("a refused press is announced and nothing changes", async () => {
  server.refuse = true;
  await screen.click("Stop new spend");
  await until(() => screen.text().includes("The action did not happen"), "the failure message");
  assert.match(screen.text(), /Not signed in \(HTTP 401\)/);
  assert.ok(screen.button("Stop new spend"));
});
