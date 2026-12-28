import assert from "node:assert/strict";
import { test } from "node:test";

import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";

import { importSrc } from "./helpers/load-ts.mjs";

const { KillSwitchControl } = await importSrc("components/KillSwitchControl");
const { resumeSpend } = await importSrc("lib/resumeSpend");
const { riskView } = await importSrc("lib/riskView");

const noop = () => {};
const props = { killed: false, localHalt: false, pending: false, failure: null, onStop: noop, onResume: noop };
const html = (over) => renderToStaticMarkup(createElement(KillSwitchControl, { ...props, ...over }));

/** The <button> elements the hook-free control returns. */
function buttons(node, found = []) {
  if (Array.isArray(node)) node.forEach((child) => buttons(child, found));
  else if (node?.props) {
    if (node.type === "button") found.push(node);
    buttons(node.props.children, found);
  }
  return found;
}

test("stop is offered when the switch is off or unknown, resume only when it is on", () => {
  for (const killed of [false, undefined]) {
    assert.match(html({ killed }), /Stop new spend/);
    assert.doesNotMatch(html({ killed }), /Turn kill switch off/);
  }
  assert.match(html({ killed: true }), /Turn kill switch off/);
  assert.doesNotMatch(html({ killed: true }), /Stop new spend<\/button>/);
});

test("the control says what the switch does not reach", () => {
  const text = html({});
  assert.match(text, /Campaigns already running keep spending/);
  assert.match(text, /separately run orchestrator is not stopped/);
});

test("a local halt offers no resume and says why", () => {
  const text = html({ killed: true, localHalt: true });
  assert.doesNotMatch(text, /<button/);
  assert.match(text, /can.{1,6}t be turned off from here/);
});

test("buttons call their handler, are disabled while pending, and failures are announced", () => {
  const calls = [];
  const press = (over) =>
    buttons(KillSwitchControl({ ...props, onStop: () => calls.push("stop"), onResume: () => calls.push("resume"), ...over }))[0];
  press({}).props.onClick();
  press({ killed: true }).props.onClick();
  assert.deepEqual(calls, ["stop", "resume"]);
  assert.equal(press({ pending: true }).props.disabled, true);
  assert.match(html({ failure: "Not signed in (HTTP 401). The action did not happen." }), /role="alert"[^>]*>Not signed in/);
});

test("turning the switch off needs a yes", () => {
  const ran = [];
  resumeSpend(() => ran.push("no"), () => false);
  let asked = "";
  resumeSpend(() => ran.push("yes"), (message) => { asked = message; return true; });
  assert.match(asked, /another limit/);
  assert.deepEqual(ran, ["yes"]);
});

test("only the server's own halt counts as local", () => {
  const on = (reason) => riskView({ kill_switch_active: true, kill_switch_reason: reason }, undefined);
  assert.equal(on("local halt: kill switch file").localHalt, true);
  assert.equal(on("manual").localHalt, false);
  assert.equal(on("manual").killed, true);
  assert.equal(riskView(undefined, undefined).killed, undefined);
});
