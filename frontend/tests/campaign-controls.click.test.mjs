// Clicks the real Campaigns screen: which controls ask first, and what reaches the API.
import { mount, until } from "./helpers/mini-dom.mjs";

import assert from "node:assert/strict";
import { after, test } from "node:test";
import { createElement } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { importSrc } from "./helpers/load-ts.mjs";

const { default: Campaigns } = await importSrc("pages/Campaigns");

const posts = [];
globalThis.fetch = async (url, init = {}) => {
  if (init.method === "POST") {
    posts.push(String(url));
    return Response.json({ status: "ok" });
  }
  return Response.json(String(url).endsWith("/campaigns") ? [{ campaign_id: "camp_1", geo: "US", roas: 2, status: "active" }] : []);
};

const asked = [];
let answer = false;
window.confirm = (question) => {
  asked.push(question);
  return answer;
};

// No garbage-collection timers, so the test process can end.
const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity }, mutations: { gcTime: Infinity } } });
const screen = await mount(createElement(QueryClientProvider, { client }, createElement(Campaigns)));
after(() => {
  screen.unmount();
  client.clear();
});

async function press(name, yes) {
  posts.length = 0;
  asked.length = 0;
  answer = yes;
  await screen.click(name);
}
const settle = () => new Promise((resolve) => setTimeout(resolve, 20));

test("Launch TikTok sends nothing without a yes, then sends the named product", async () => {
  await screen.type("Product to launch", "desk lamp");
  await press("Launch TikTok", false);
  await settle();
  assert.deepEqual(asked, ['Launch a TikTok campaign for "desk lamp"?']);
  assert.deepEqual(posts, []);

  await press("Launch TikTok", true);
  await until(() => posts.length, "the launch request");
  assert.deepEqual(posts, ["/tiktok/launch?product=desk+lamp"]);
});

for (const [control, action] of [["Scale", "scale"], ["Kill", "kill"]]) {
  test(`${control} asks first and names the campaign`, async () => {
    await screen.click("Override");
    await press(control, false);
    await settle();
    assert.match(asked[0], /camp_1/);
    assert.deepEqual(posts, []);

    await screen.click("Override");
    await press(control, true);
    await until(() => posts.length, "the override request");
    assert.deepEqual(posts, [`/campaigns/camp_1/override?action=${action}`]);
  });
}

for (const [control, action] of [["Pause", "pause"], ["Hold", "hold"]]) {
  test(`${control} is one click`, async () => {
    await screen.click("Override");
    await press(control, false);
    await until(() => posts.length, "the override request");
    assert.deepEqual(asked, []);
    assert.deepEqual(posts, [`/campaigns/camp_1/override?action=${action}`]);
  });
}
