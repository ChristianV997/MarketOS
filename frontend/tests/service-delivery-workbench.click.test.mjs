// The workbench's demo switch has to work when the server answers 200 with nothing to show.
// Drives the real hook through two buttons; the whole page needs <select>, which mini-dom does not model.
import { mount, until } from "./helpers/mini-dom.mjs";

import assert from "node:assert/strict";
import { after, test } from "node:test";
import { createElement as h } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { importSrc } from "./helpers/load-ts.mjs";

const { useServiceDeliveryWorkbench } = await importSrc(
  "features/service-delivery-workbench/hooks/useServiceDeliveryWorkbench",
);

globalThis.fetch = async () => Response.json({ availability: "unavailable", engagements: [] });

function Probe() {
  const { view, demoMode, loadDemoFixtures, clearDemoFixtures } = useServiceDeliveryWorkbench();
  return h(
    "div",
    null,
    h("p", null, `demo=${demoMode} rows=${view.filtered.length}`),
    h("button", { onClick: loadDemoFixtures }, "load"),
    h("button", { onClick: clearDemoFixtures }, "exit"),
  );
}

const client = new QueryClient({ defaultOptions: { queries: { gcTime: Infinity } } });
const screen = await mount(h(QueryClientProvider, { client }, h(Probe)));
after(() => {
  screen.unmount();
  client.clear();
});

test("demo fixtures load and leave on request after an unavailable answer", async () => {
  await until(() => client.getQueryData(["service-delivery-workbench-projection"]), "the server's answer");
  assert.match(screen.text(), /demo=false rows=0/);
  await screen.click("load");
  await until(() => /demo=true rows=[1-9]/.test(screen.text()), "the demo engagements");
  await screen.click("exit");
  await until(() => screen.text().includes("demo=false rows=0"), "the empty workbench again");
});
