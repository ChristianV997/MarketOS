import assert from "node:assert/strict";
import { test } from "node:test";

import { importSrc } from "./helpers/load-ts.mjs";

const { riskView } = await importSrc("lib/riskView.ts");

const status = {
  kill_switch_active: false,
  kill_switch_reason: "",
  max_daily_spend: 500,
  today_spend: 120,
  daily_spend_remaining: 380,
  spend_blocked: false,
};

test("an active kill switch shows as blocked with its reason", () => {
  const view = riskView({ ...status, kill_switch_active: true, kill_switch_reason: "manual" }, undefined);
  assert.equal(view.blocked, true);
  assert.equal(view.reason, "manual");
});

test("spend, ceiling and drawdown come from the fields the backend sends", () => {
  const view = riskView(status, { drawdown_pct: 0.3 });
  assert.deepEqual(
    [view.blocked, view.spentToday, view.dailyCeiling, view.drawdownPct],
    [false, 120, 500, 30],
  );
});

test("unknown status is never shown as open or as zero spend", () => {
  const view = riskView(undefined, undefined);
  assert.deepEqual([view.blocked, view.spentToday, view.dailyCeiling], [undefined, undefined, undefined]);
});

test("the engine's own refusal (cap or drawdown) shows as blocked", () => {
  assert.equal(riskView({ ...status, spend_blocked: true }, undefined).blocked, true);
});

test("an undetermined verdict is not shown as open", () => {
  assert.equal(riskView({ ...status, spend_blocked: null }, undefined).blocked, undefined);
});
