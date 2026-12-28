// Clicks the real command centre panels, with answers shaped like the API's own routes.
import { mount, until } from "./helpers/mini-dom.mjs";

import assert from "node:assert/strict";
import { afterEach, beforeEach, test } from "node:test";
import { createElement } from "react";
import { MemoryRouter } from "react-router-dom";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";

import { importSrc } from "./helpers/load-ts.mjs";

const deck = await importSrc("components/ConsolidatedOpsDeck");
const { default: Dashboard } = await importSrc("pages/Dashboard");
const { default: Sidebar } = await importSrc("components/layout/Sidebar");
const { useWsStore } = await importSrc("store/ws");

// What charts and <select> ask of the page, which the small test DOM leaves out.
globalThis.ResizeObserver = class { observe() {} unobserve() {} disconnect() {} };
const elementPrototype = Object.getPrototypeOf(document.createElement("div"));
elementPrototype.getBoundingClientRect = () => ({ width: 0, height: 0 });
Object.defineProperty(elementPrototype, "options", { get() { return this.childNodes; } });

let answers;
let posts;
let asked;
let answer;
let screen;
let client;

beforeEach(() => {
  answers = {};
  posts = [];
  asked = [];
  answer = false;
  window.confirm = (question) => {
    asked.push(question);
    return answer;
  };
  globalThis.fetch = async (url, init = {}) => {
    const path = String(url).split("?")[0];
    if (init.method === "POST") posts.push(String(url));
    const body = answers[path];
    if (typeof body === "number") return Response.json({ detail: "refused" }, { status: body });
    if (body === undefined) throw new TypeError("fetch failed");
    return Response.json(body);
  };
});

afterEach(() => {
  screen?.unmount();
  client?.clear();
  useWsStore.getState().reset();
});

async function open(component) {
  client = new QueryClient({
    defaultOptions: { queries: { gcTime: Infinity, retry: false }, mutations: { gcTime: Infinity } },
  });
  screen = await mount(
    createElement(QueryClientProvider, { client }, createElement(MemoryRouter, null, createElement(component))),
  );
  return screen;
}

const shows = (text) =>
  until(() => screen.text().includes(text), `"${text}"`).catch((error) => {
    throw new Error(`${error.message}; the screen says: ${screen.text()}`);
  });
const settle = () => new Promise((resolve) => setTimeout(resolve, 20));

/** The panels label fields with a wrapping <label>, so fields are found by placeholder and forms are submitted directly. */
const nodes = (node = document.body) => [node, ...node.childNodes.flatMap((child) => nodes(child))];
function send(target, type) {
  const event = { type, target, bubbles: true, cancelable: true, timeStamp: Date.now(), preventDefault() {}, stopPropagation() {} };
  for (let node = target; node; node = node.parentNode) {
    for (const entry of node.listeners.get(type) ?? []) if (!entry.capture) entry.listener.call(node, event);
  }
}
async function fillAndSubmit(placeholder, value) {
  const field = await until(() => nodes().find((node) => node.getAttribute?.("placeholder") === placeholder), `the "${placeholder}" field`);
  Object.getOwnPropertyDescriptor(elementPrototype, "value").set.call(field, value);
  send(field, "input");
  let form = field;
  while (form.tagName !== "FORM") form = form.parentNode;
  await settle();
  send(form, "submit");
}

const CAMPAIGN = { campaign_id: "camp_us_001", geo: "US", roas: 2.7, spend: 450, revenue: 1215, status: "scale", sample: true };

test("Stop asks first, sends nothing on no, and sends the kill on yes", async () => {
  answers = { "/campaigns": [CAMPAIGN], "/portfolio": {}, "/capital_allocation": {}, "/campaigns/camp_us_001/override": { status: "kill" } };
  await open(deck.SalesCampaignsPanel);
  await screen.click("Stop");
  await settle();
  assert.deepEqual(asked, ["Kill campaign camp_us_001?"]);
  assert.deepEqual(posts, []);

  answer = true;
  await screen.click("Stop");
  await until(() => posts.length, "the override request");
  assert.deepEqual(posts, ["/campaigns/camp_us_001/override?action=kill"]);
});

test("Hold only slows spend, so it stays one click", async () => {
  answers = { "/campaigns": [CAMPAIGN], "/portfolio": {}, "/capital_allocation": {}, "/campaigns/camp_us_001/override": { status: "hold" } };
  await open(deck.SalesCampaignsPanel);
  await screen.click("Hold");
  await until(() => posts.length, "the override request");
  assert.deepEqual(asked, []);
  assert.deepEqual(posts, ["/campaigns/camp_us_001/override?action=hold"]);
});

test("unit economics shows every value inside the API's result wrapper, uncut", async () => {
  const longNote = "Margin holds only while the supplier keeps the quoted landed cost for the full test period in every region we ship to.";
  answers = {
    "/risk/status": { kill_switch_active: false }, "/alerts": { alerts: [] },
    "/api/services/unit-economics": {
      result: {
        product_name: "Tray", base_margin: { net_margin_pct: 41.25, landed_cost: 19 }, geo_margin: null,
        scenarios: [{ name: "base", cac: 12.5 }, { name: "worst", cac: 20 }], verdict: longNote, dry_run: true,
      },
      experiment_id: "exp_1",
    },
  };
  await open(deck.InventoryEconomicsPanel);
  await fillAndSubmit("e.g. Ergonomic desk cable tray", "Tray");
  await shows("exp_1");
  const text = screen.text();
  for (const row of ["product_nameTray", "base_margin.net_margin_pct41.25", "scenarios.2.cac20", "dry_runtrue", longNote]) {
    assert.ok(text.includes(row), `missing ${row} in ${text}`);
  }
  assert.doesNotMatch(text, /[{}]/);
});

test("ranked opportunities show the fields the API sends and invent no status", async () => {
  const row = { rank: 1, rank_score: 0.8123, predicted_roas: 2.4, corrected_roas: 1.9, confidence: 0.62, evidence_count: 7 };
  answers = {
    "/macro": { fed_funds_rate: 5.25 },
    "/opportunities": { count: 2, opportunities: [
      { ...row, product: "Solar lantern", calibrated: true, calibration_records: 9 },
      { ...row, product: "Desk tray", calibrated: false, calibration_records: 2 },
    ] },
  };
  await open(deck.IntelRankingsPanel);
  await shows("Solar lantern");
  const text = screen.text();
  assert.match(text, /Solar lantern1\.90×0\.8162%Calibrated · 9 records/);
  assert.match(text, /Desk tray1\.90×0\.8162%Not calibrated · 2 records/);
  assert.doesNotMatch(text, /assumed/i);
  // /macro returns built-in constants without a FRED key and doesn't say so.
  assert.doesNotMatch(text, /5\.25|fed_funds|Macro/i);
});

for (const status of [401, 403, 503]) {
  test(`after ${status} the panels say the read failed, never that nothing is wrong`, async () => {
    for (const path of ["/risk/status", "/alerts", "/agents", "/runtime/tasks", "/campaigns", "/portfolio", "/capital_allocation", "/opportunities"]) {
      answers[path] = status;
    }
    for (const [panel, label, healthy] of [
      ["InventoryEconomicsPanel", "Alerts", /No active alerts|No risk status/],
      ["AgentsApprovalsPanel", "Runtime tasks", /No runtime tasks|No agent telemetry|Tasks \(0\)/],
      ["SalesCampaignsPanel", "Campaigns", /No campaign rows|No portfolio payload|No allocation payload/],
      ["IntelRankingsPanel", "Opportunities", /No ranked opportunities/],
    ]) {
      await open(deck[panel]);
      await shows(`${label}: `);
      await shows(`(${status}, `);
      assert.doesNotMatch(screen.text(), healthy);
      screen.unmount();
      client.clear();
    }
    screen = null;
  });
}

test("with no backend the alerts panel says so, and a loaded empty list still says none", async () => {
  await open(deck.InventoryEconomicsPanel);
  await shows("Alerts: No response from the backend");
  assert.doesNotMatch(screen.text(), /No active alerts/);
  screen.unmount();
  client.clear();

  answers = { "/risk/status": { kill_switch_active: false }, "/alerts": { count: 0, alerts: [] } };
  await open(deck.InventoryEconomicsPanel);
  await shows("No active alerts.");
});

test("a failure stays on screen while the next poll is still waiting", async () => {
  await open(deck.InventoryEconomicsPanel);
  await shows("Alerts: No response from the backend");
  globalThis.fetch = () => new Promise(() => {});
  void client.refetchQueries();
  await settle();
  assert.match(screen.text(), /Alerts: No response from the backend/);
});

test("a 200 answer that carries an error is shown as an error", async () => {
  answers = { "/agents": { agents: [], risk_status: {} }, "/runtime/tasks": { error: "internal_error" } };
  await open(deck.AgentsApprovalsPanel);
  await shows("internal_error");
  assert.doesNotMatch(screen.text(), /No runtime tasks/);
});

test("runtime tasks show the status field the API sends", async () => {
  answers = { "/agents": { agents: [], risk_status: {} }, "/runtime/tasks": { tasks: [{ name: "background_runner", last_status: "paused", active: false }] } };
  await open(deck.AgentsApprovalsPanel);
  await shows("background_runnerpaused");
});

test("Copy JSON says Copied only when the clipboard took it", async () => {
  answers = { "/agents": { agents: [] }, "/runtime/tasks": { tasks: [] } };
  await open(deck.AgentsApprovalsPanel);
  await fillAndSubmit("e.g. Solar Camping Lantern Pro — US test", "Lantern");
  const clipboard = Object.getOwnPropertyDescriptor(globalThis.navigator, "clipboard");
  const setClipboard = (writeText) => Object.defineProperty(globalThis.navigator, "clipboard", { configurable: true, value: { writeText } });
  try {
    setClipboard(async () => { throw new Error("denied"); });
    await screen.click("Copy JSON");
    await shows("Copy failed");
    assert.doesNotMatch(screen.text(), /Copied/);

    setClipboard(async () => {});
    await screen.click("Copy failed");
    await shows("Copied");
  } finally {
    if (clipboard) Object.defineProperty(globalThis.navigator, "clipboard", clipboard);
    else delete globalThis.navigator.clipboard;
  }
});

test("no Pomelli page is filled in for the operator", async () => {
  await open(deck.BrandPomelliPanel);
  await shows("Pomelli Source URL");
  const values = nodes().map((node) => (node.tagName === "INPUT" ? node.value || node.getAttribute("value") : "")).join("\n");
  assert.doesNotMatch(values, /pomelli\/website/);
});

const SNAPSHOT = { cycle: 4321, phase: "EXPLORE", capital: 912, avg_roas: 1.7, win_rate: 0.5, regime: "stable", signal_count: 3, recent_decisions: [], top_signals: [], patterns: {} };

test("a failed snapshot is not SYNCED, and shows no zeros or empty lists as if they were read", async () => {
  answers = { "/snapshot": { error: "internal_error" }, "/metrics": 503, "/playbook": { error: "internal_error" } };
  await open(Dashboard);
  await shows("SERVER ERROR");
  await shows("Playbooks");
  const text = screen.text();
  assert.doesNotMatch(text, /SYNCED|DRY-RUN|\$0|0\.00×|0\.0%|0 cycles/);
  assert.doesNotMatch(text, /Awaiting decisions|No signals yet|No playbooks yet|No pattern data yet/);
});

test("a refused snapshot reads as a failed read, a good one as SYNCED", async () => {
  answers = { "/snapshot": 403, "/metrics": 403, "/playbook": 403 };
  await open(Dashboard);
  await shows("READ FAILED");
  assert.doesNotMatch(screen.text(), /SYNCED/);
  screen.unmount();
  client.clear();

  answers = { "/snapshot": SNAPSHOT, "/metrics": {}, "/playbook": { playbooks: [], patterns: {} } };
  await open(Dashboard);
  await shows("SYNCED");
  await shows("4,321 cycles");
  await shows("Awaiting decisions…");
});

test("the last worker badge shows the status that came with the worker event", async () => {
  answers = { "/snapshot": SNAPSHOT, "/metrics": {}, "/playbook": {} };
  await open(Dashboard);
  await shows("NOT REPORTED");
  useWsStore.getState().handleMessage({ type: "worker", worker: "w-1", status: "paused" });
  await shows("w-1paused");
});

test("24H, 7D and 30D pick samples by their time, not by how many there are", async () => {
  answers = { "/snapshot": SNAPSHOT, "/metrics": {}, "/playbook": {} };
  const hour = 3_600_000;
  const at = (hoursAgo, value) => [Date.now() - hoursAgo * hour, value];
  useWsStore.setState({
    capitalHistory: [at(24 * 40, 1), at(24 * 20, 2), at(24 * 3, 3), at(2, 4), at(1, 5)],
    roasHistory: [at(24 * 40, 9), at(24 * 20, 8), at(24 * 3, 7), at(2, 1.5), at(1, 1.4)],
  });
  await open(Dashboard);
  await shows("2 samples");
  await shows("PEAK 1.50×");
  await screen.click("7D");
  await shows("3 samples");
  await shows("PEAK 7.00×");
  await screen.click("30D");
  await shows("4 samples");
});

for (const [name, status, expected] of [
  ["open", { kill_switch_active: false, spend_blocked: false }, "Spending allowed by the risk engine"],
  ["halted", { kill_switch_active: true, spend_blocked: true }, "Spending blocked by the risk engine"],
  ["unknown", { kill_switch_active: false, spend_blocked: null }, "Risk status unavailable"],
  ["refused", 403, "Risk status unavailable"],
]) {
  test(`the sidebar footer reports the risk engine: ${name}`, async () => {
    answers = { "/risk/status": status };
    await open(Sidebar);
    await shows(expected);
    assert.doesNotMatch(screen.text(), /Guardrails active/);
  });
}
