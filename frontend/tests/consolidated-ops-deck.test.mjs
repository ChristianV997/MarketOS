import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

import { importSrc } from "./helpers/load-ts.mjs";

const {
  OPS_DECK_TABS,
  buildPermissionRequestDraft,
  buildPomelliBrandPackDraft,
} = await importSrc("components/ConsolidatedOpsDeck.tsx");

const deckSource = await readFile(
  new URL("../src/components/ConsolidatedOpsDeck.tsx", import.meta.url),
  "utf8",
);
const dashboardSource = await readFile(
  new URL("../src/pages/Dashboard.tsx", import.meta.url),
  "utf8",
);

test("consolidated ops deck exposes all six command views", () => {
  assert.deepEqual(
    OPS_DECK_TABS.map((t) => t.id),
    ["overview", "intel", "sales", "inventory", "approvals", "brand"],
  );
  assert.match(dashboardSource, /<OpsDeckTabBar/);
  assert.match(dashboardSource, /<IntelRankingsPanel/);
  assert.match(dashboardSource, /<SalesCampaignsPanel/);
  assert.match(dashboardSource, /<InventoryEconomicsPanel/);
  assert.match(dashboardSource, /<AgentsApprovalsPanel/);
  assert.match(dashboardSource, /<BrandPomelliPanel/);
});

test("consolidated ops deck computes no backend economics formulas client-side", () => {
  const forbidden = [
    "price - cost",
    "break_even_roas",
    "break_even_cac",
    "contribution_before_cac",
    "contribution_after_cac",
    "refund_lag_exposure",
  ];
  for (const formula of forbidden) {
    assert.equal(deckSource.includes(formula), false, `must not compute ${formula} in frontend`);
  }
  assert.match(deckSource, /useUnitEconomics\(\)/);
  assert.match(deckSource, /\/api\/services\/unit-economics/);
});

test("permission request drafts stay pending human approval with execution disabled", () => {
  const req = buildPermissionRequestDraft({
    action_type: "launch_product",
    target: "  Solar Lantern Pro  ",
    rationale: "  Positive backend contribution check  ",
    requested_budget_cap: 500,
  });
  assert.equal(req.target, "Solar Lantern Pro");
  assert.equal(req.rationale, "Positive backend contribution check");
  assert.equal(req.status, "pending_human_approval");
  assert.equal(req.execution_authorized, false);
  assert.equal(req.approval_id, null);
  assert.equal(req.approved_by, null);
});

test("Pomelli brand pack drafts remain draft-only with execution disabled", () => {
  const pack = buildPomelliBrandPackDraft({
    brand_name: " MarketOS ",
    source_url: "https://labs.google.com/pomelli/website/bS8xQzYDZ0Re4gYs8Ph_IC",
    voice_summary: "Telemetry-backed",
    target_audience: "Operators",
    palette_hex: "#13121B, #4F46E5, ",
    campaign_hooks: "Hook 1\n\nHook 2\n",
  });
  assert.equal(pack.brand_name, "MarketOS");
  assert.deepEqual(pack.palette_hex, ["#13121B", "#4F46E5"]);
  assert.deepEqual(pack.campaign_hooks, ["Hook 1", "Hook 2"]);
  assert.equal(pack.status, "draft");
  assert.equal(pack.execution_authorized, false);
});

test("consolidated ops deck embeds no provider credentials", () => {
  for (const token of ["sk-live-", "ghp_", "SHOPIFY_ACCESS_TOKEN", "STRIPE_SECRET_KEY"]) {
    assert.equal(deckSource.includes(token), false, `must not embed ${token}`);
  }
});
