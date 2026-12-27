import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { test } from "node:test";

import {
  adaptServiceProjection,
  deriveOperatorReviewCues,
  neverUpgradeEvidenceClass,
  normalizeEvidenceClass,
  normalizeLifecycle,
} from "../src/features/service-delivery-workbench/lib/adaptServiceProjection.ts";
import { composeWorkbenchViewModel, moveSelection } from "../src/features/service-delivery-workbench/lib/composeWorkbenchViewModel.ts";
import { buildClientSafeServiceExport, EXPORT_OMIT_KEYS } from "../src/features/service-delivery-workbench/lib/exportClientSafeEngagement.ts";
import { EMPTY_FILTERS, filterEngagements } from "../src/features/service-delivery-workbench/lib/filterEngagements.ts";
import { HIGGSFIELD_CONTRACT_SOURCE, HIGGSFIELD_DRAFT_SKILLS } from "../src/features/service-delivery-workbench/lib/creativeAssetContract.ts";
import { buildDemoProjection, buildOneClientProjection, buildScaleProjection, buildTenClientProjection } from "../src/features/service-delivery-workbench/fixtures/buildFixtures.ts";
import { joinApiPath, resolveApiBaseUrl } from "../src/lib/apiBase.ts";
import { LIFECYCLE_STATES, PRIORITY_SERVICE_IDS } from "../src/features/service-delivery-workbench/contracts/serviceEngagementProjection.ts";

test("apiBase matches #213 join/resolve contract", () => {
  assert.equal(joinApiPath("", "/api/service-delivery/workbench"), "/api/service-delivery/workbench");
  assert.equal(joinApiPath("http://localhost:3000", "metrics"), "http://localhost:3000/metrics");
  assert.equal(typeof resolveApiBaseUrl(), "string");
});

test("lifecycle states cover the operator workflow including data_inadequate", () => {
  assert.deepEqual(LIFECYCLE_STATES, [
    "intake", "screening", "data_inadequate", "eligible", "scoped", "evidence_collection",
    "analysis", "draft_ready", "client_review", "revision_requested",
    "approved", "delivered", "renewal_candidate", "upsell_candidate",
    "paused", "cancelled", "rejected", "unavailable",
  ]);
});

test("data_inadequate is a dedicated lifecycle, not a generic warning", () => {
  const one = buildOneClientProjection();
  const engagement = one.engagements[0];
  assert.equal(engagement.lifecycle_state, "data_inadequate");
  assert.equal(engagement.eligibility.data_inadequate, true);
  assert.ok(engagement.eligibility.required_from_client.length >= 1);
  assert.match(engagement.eligibility.required_from_client[0].how_to_provide, /SKU|product|Upload|Provide/i);
  const view = composeWorkbenchViewModel({
    isLoading: false,
    errorMessage: null,
    projection: one,
    filters: EMPTY_FILTERS,
    selectedId: engagement.engagement_id,
  });
  assert.equal(view.surface, "blocked");
  assert.match(view.statusMessage, /data_inadequate/);
  assert.equal(view.exportPreview?.accepted, false);
  assert.match(String(view.exportPreview?.rejection_reason), /data_inadequate/);
});

test("evidence classes are never upgraded", () => {
  assert.equal(normalizeEvidenceClass("assumed"), "assumption");
  assert.equal(normalizeEvidenceClass("live"), "unavailable");
  assert.equal(neverUpgradeEvidenceClass("fixture", "live_validated"), "fixture");
  assert.equal(neverUpgradeEvidenceClass("observed", "assumption"), "assumption");
});

test("backend lifecycle aliases map onto the frontend vocabulary", () => {
  assert.equal(normalizeLifecycle("intake_requested", false), "intake");
  assert.equal(normalizeLifecycle("analysis_in_progress", false), "analysis");
  assert.equal(normalizeLifecycle("data_quality_assessed", true), "data_inadequate");
});

test("ten-client fixture covers all priority services and mixed states", () => {
  const ten = buildTenClientProjection();
  assert.equal(ten.engagements.length, 10);
  const services = new Set(ten.engagements.map((item) => item.service_id));
  for (const id of PRIORITY_SERVICE_IDS) assert.ok(services.has(id));
});

test("filters preserve source order", () => {
  const demo = buildDemoProjection();
  const filtered = filterEngagements(demo.engagements, {
    ...EMPTY_FILTERS,
    serviceId: "launch-draft-pack",
  });
  const original = demo.engagements.filter((item) => item.service_id === "launch-draft-pack");
  assert.deepEqual(
    filtered.map((item) => item.engagement_id),
    original.map((item) => item.engagement_id),
  );
});

test("client-safe export omits internal secrets and private notes", () => {
  const ten = buildTenClientProjection();
  const internal = ten.engagements.find((item) => item.internal_prompt);
  assert.ok(internal);
  const exported = buildClientSafeServiceExport({
    ...internal,
    eligibility: { ...internal.eligibility, data_inadequate: false, required_from_client: [] },
    lifecycle_state: "draft_ready",
  });
  assert.equal(exported.accepted, true);
  const blob = JSON.stringify(exported.payload);
  assert.equal(blob.includes("SYSTEM PROMPT"), false);
  assert.equal(blob.includes("INTERNAL:"), false);
  assert.equal(blob.includes("contribution = fee"), false);
  for (const key of EXPORT_OMIT_KEYS) {
    assert.equal(Object.prototype.hasOwnProperty.call(exported.payload, key), false);
  }
});

test("secret-shaped values fail closed", () => {
  const one = buildOneClientProjection().engagements[0];
  const poisoned = {
    ...one,
    eligibility: { ...one.eligibility, data_inadequate: false, required_from_client: [] },
    evidence: [{
      ...one.evidence[0],
      summary: "token sk-live-abcdefghijklmnopqrstuvwxyz",
    }],
  };
  const exported = buildClientSafeServiceExport(poisoned);
  assert.equal(exported.accepted, false);
  assert.match(String(exported.rejection_reason), /secret/i);
});

test("adapter refuses to upgrade a weaker base evidence class", () => {
  const result = adaptServiceProjection({
    schema_version: "service-engagement-projection-v1",
    engagements: [{
      engagement_id: "eng-upgrade",
      service_id: "product-validation-sprint",
      lifecycle_state: "analysis",
      evidence: [{
        evidence_id: "e1",
        title: "claim",
        base_class: "fixture",
        evidence_class: "live_validated",
        summary: "must remain fixture",
      }],
    }],
  });
  assert.equal(result.projection.engagements[0].evidence[0].evidence_class, "fixture");
});

test("adapter rejects unsupported versions without inventing economics", () => {
  const result = adaptServiceProjection({ schema_version: "other-v9", engagements: [{ fee: 12 }] });
  assert.equal(result.rejected, true);
  assert.equal(result.projection.engagements.length, 0);
  assert.equal(result.projection.live_endpoint_status, "unavailable");
});

test("keyboard helper moves within the filtered list only", () => {
  const rows = buildTenClientProjection().engagements.slice(0, 3);
  assert.equal(moveSelection(rows, rows[0].engagement_id, 1), rows[1].engagement_id);
  assert.equal(moveSelection(rows, rows[0].engagement_id, -1), rows[0].engagement_id);
});

test("Higgsfield remains draft/unavailable metadata", () => {
  assert.equal(HIGGSFIELD_CONTRACT_SOURCE, "https://github.com/higgsfield-ai/skills");
  assert.equal(HIGGSFIELD_DRAFT_SKILLS.length, 4);
  for (const skill of HIGGSFIELD_DRAFT_SKILLS) {
    assert.equal(skill.generation_enabled, false);
    assert.equal(skill.publication_enabled, false);
    assert.equal(skill.status, "unavailable");
  }
});

test("surface states include empty blocked unavailable loading stale partial success", () => {
  const loading = composeWorkbenchViewModel({
    isLoading: true, errorMessage: null, projection: null, filters: EMPTY_FILTERS, selectedId: null,
  });
  assert.equal(loading.surface, "loading");
  const empty = composeWorkbenchViewModel({
    isLoading: false, errorMessage: null, projection: null, filters: EMPTY_FILTERS, selectedId: null,
  });
  assert.equal(empty.surface, "empty");
  const unavailable = composeWorkbenchViewModel({
    isLoading: false, errorMessage: "boom", projection: null, filters: EMPTY_FILTERS, selectedId: null,
  });
  assert.equal(unavailable.surface, "unavailable");
});

test("component sources expose required accessibility contracts", async () => {
  const page = await readFile(new URL("../src/pages/ServiceDeliveryWorkbench.tsx", import.meta.url), "utf8");
  const table = await readFile(new URL("../src/features/service-delivery-workbench/components/PipelineTable.tsx", import.meta.url), "utf8");
  const chrome = await readFile(new URL("../src/features/service-delivery-workbench/components/WorkbenchChrome.tsx", import.meta.url), "utf8");
  const workflow = await readFile(new URL("../src/features/service-delivery-workbench/components/EngagementWorkflow.tsx", import.meta.url), "utf8");
  const sidebar = await readFile(new URL("../src/components/layout/Sidebar.tsx", import.meta.url), "utf8");
  const main = await readFile(new URL("../src/main.tsx", import.meta.url), "utf8");
  assert.match(chrome, /aria-live="polite"/);
  assert.match(table, /<table/);
  assert.match(table, /scope="col"/);
  assert.match(table, /ArrowDown/);
  assert.match(table, /Evidence/);
  assert.match(table, /Economics/);
  assert.match(table, /Owner/);
  assert.match(table, /Not live validated|not live validated/i);
  assert.match(chrome, /focus-visible:outline/);
  assert.match(workflow, /data_inadequate/);
  assert.match(workflow, /required_from_client/);
  assert.match(workflow, /Operator review cues/);
  assert.match(workflow, /never live validation|planning copies only/i);
  assert.match(page, /Service delivery workbench/);
  assert.match(page, /Skip to service pipeline/);
  assert.match(page, /not commercially validated/);
  assert.match(table, /Home/);
  assert.match(table, /End/);
  assert.match(workflow, /Package and scope review/);
  assert.match(workflow, /Client review \/ revision \/ approval \/ delivery/);
  assert.match(workflow, /Draft report preview/);
  assert.match(sidebar, /\/operator\/services/);
  assert.match(main, /\/operator\/services/);
});

test("operator review cues expose evidence economics and owner without authority", () => {
  const demo = buildDemoProjection();
  const engagement = demo.engagements[0];
  assert.equal(engagement.operator_review_cues.nba_executes_live_action, false);
  assert.equal(engagement.operator_review_cues.economics_display_only, true);
  assert.equal(engagement.operator_review_cues.economics_frontend_calculates, false);
  assert.equal(engagement.operator_review_cues.evidence_not_live_validated, true);
  assert.ok(engagement.operator_review_cues.evidence_count >= 0);
  assert.match(engagement.operator_review_cues.review_note, /planning copies|never live validation/i);

  const adapted = adaptServiceProjection({
    report_version: "service-delivery-plane-v1",
    engagements: [{
      engagement_id: "eng-cue-1",
      package_id: "product-validation-sprint",
      lifecycle_state: "analysis",
      workspace_id: "ws-1",
      client_id: "c-1",
      read_only: true,
      network_calls: false,
      mutated: false,
      evidence_set: [{
        evidence_id: "ev-1",
        title: "Manual import",
        evidence_class: "manual_import",
        summary: "fixture copy",
      }],
      economics: {
        authority: "backend_service_economics",
        frontend_calculates: false,
        fee: {
          amount_label: "1200.00",
          currency: "USD",
          evidence_class: "assumption",
          source: "backend_service_economics",
          display_only: true,
        },
        contribution: null,
        planning_assumption_note: "planning only",
      },
      next_best_action: {
        action: "Review evidence classes before asking the client for more records.",
        owner: "operator",
        executes_live_action: false,
        rationale: "read-only",
      },
      operator_review_cues: {
        nba_owner: "operator",
        nba_action_short: "Review evidence classes before asking the client for more records.",
        nba_executes_live_action: true,
        evidence_count: 1,
        strongest_evidence_class: "live_validated",
        weakest_evidence_class: "manual_import",
        evidence_not_live_validated: false,
        fee_evidence_class: "assumption",
        contribution_evidence_class: "unavailable",
        economics_display_only: false,
        economics_frontend_calculates: true,
        data_inadequate: false,
        financial_ready: true,
        review_note: "producer note",
      },
    }],
  });
  const cues = adapted.projection.engagements[0].operator_review_cues;
  assert.equal(cues.nba_executes_live_action, false);
  assert.equal(cues.economics_display_only, true);
  assert.equal(cues.economics_frontend_calculates, false);
  assert.equal(cues.evidence_not_live_validated, true);
  assert.equal(cues.fee_evidence_class, "assumption");
  assert.equal(cues.contribution_evidence_class, "unavailable");
  assert.equal(cues.financial_ready, false);
  assert.notEqual(cues.strongest_evidence_class, "live_validated");

  const forged = deriveOperatorReviewCues({
    evidence: [{ evidence_id: "e", title: "t", evidence_class: "fixture", summary: "", collected_at: null }],
    economics: {
      authority: "backend_service_economics",
      frontend_calculates: false,
      fee: null,
      contribution: null,
      contribution_unavailable_reason: "missing",
      planning_assumption_note: "n",
    },
    next_best_action: {
      action: "Wait",
      owner: "blocked",
      executes_live_action: false,
      rationale: "r",
    },
    eligibility: { eligible: false, data_inadequate: false, reasons: [], required_from_client: [] },
    financial_readiness: { ready: false, missing: [], note: "n" },
    producerCues: { strongest_evidence_class: "live_validated", evidence_not_live_validated: false },
  });
  assert.equal(forged.strongest_evidence_class, "fixture");
  assert.equal(forged.evidence_not_live_validated, true);
});

test("selection outside the current filter is announced without inventing rows", () => {
  const demo = buildDemoProjection();
  const hiddenId = demo.engagements.find((item) => item.lifecycle_state === "data_inadequate")?.engagement_id
    ?? demo.engagements[0].engagement_id;
  const view = composeWorkbenchViewModel({
    isLoading: false,
    errorMessage: null,
    projection: demo,
    filters: { ...EMPTY_FILTERS, lifecycle: "draft_ready" },
    selectedId: hiddenId,
  });
  if (view.filtered.length === 0) {
    assert.equal(view.surface, "empty");
    return;
  }
  assert.equal(view.selectionOutsideFilter, true);
  assert.match(view.statusMessage, /left the filter/i);
  assert.ok(view.diagnostics.some((item) => /selection_outside_filter/.test(item)));
  assert.ok(view.selected);
  assert.notEqual(view.selected.engagement_id, hiddenId);
});

test("scale fixture exists for one hundred engagements", () => {
  const scale = buildScaleProjection(100, 30, 15);
  assert.equal(scale.engagements.length, 100);
  assert.equal(scale.engagements[0].evidence.length, 30);
  assert.equal(scale.engagements[0].deliverables.length, 15);
});

test("mixed evidence classes are not labelled live validated (#450)", () => {
  const cuesFor = (...classes) => deriveOperatorReviewCues({
    evidence: classes.map((evidence_class) => ({ evidence_class })),
    economics: {},
    next_best_action: { owner: "operator", action: "review" },
    eligibility: { data_inadequate: false },
    financial_readiness: { ready: false },
  });
  for (const classes of [[], ["observed"], ["live_validated", "observed"], ["live_validated", "derived", "supplier_claimed"]]) {
    assert.equal(cuesFor(...classes).evidence_not_live_validated, true, classes.join("+") || "none");
  }
  assert.equal(cuesFor("live_validated", "live_validated").evidence_not_live_validated, false);
});

test("fixture compose never reports success or live_validated", () => {
  const demo = buildDemoProjection();
  const view = composeWorkbenchViewModel({
    isLoading: false,
    errorMessage: null,
    projection: demo,
    filters: EMPTY_FILTERS,
    selectedId: demo.engagements[0].engagement_id,
  });
  assert.notEqual(view.surface, "success");
  assert.equal(view.liveEndpointUnavailable, true);
});

test("adapter maps a #261 plane-shaped engagement without recalculating economics", () => {
  const result = adaptServiceProjection({
    report_version: "service-delivery-plane-v1",
    generated_at: "2026-09-18T00:00:00Z",
    packages: [],
    engagements: [{
      engagement_id: "eng-plane-1",
      client_id: "client-a",
      workspace_id: "ws-a",
      package_id: "client_product_validation_sprint",
      scope: "Named SKU review only",
      lifecycle_state: "client_review",
      data_quality_state: "eligible",
      intake_data: { sku: "ABC-1" },
      evidence_set: [{ evidence_id: "e1", title: "fixture shot", evidence_class: "fixture", summary: "screening copy" }],
      deliverable_ids: ["pack-1"],
      fee: { amount: "1200.00", currency: "USD", evidence_class: "assumption" },
      contribution: null,
      assumptions: ["planning fee copy"],
      missing_information: [],
    }],
  });
  assert.equal(result.rejected, false);
  assert.equal(result.projection.input_contract, "service-delivery-plane-v1");
  assert.equal(result.projection.availability, "manual_import");
  assert.equal(result.projection.live_endpoint_status, "unavailable");
  assert.equal(result.projection.engagements[0].service_id, "product-validation-sprint");
  assert.equal(result.projection.engagements[0].lifecycle_state, "client_review");
  assert.equal(result.projection.engagements[0].economics.frontend_calculates, false);
  assert.equal(result.projection.engagements[0].economics.fee?.amount_label, "1200.00");
  assert.equal(result.projection.engagements[0].evidence[0].evidence_class, "fixture");
});

test("adapter rejects duplicate ids, missing ids, malformed artifacts, leakage, and secrets", () => {
  assert.equal(adaptServiceProjection({
    schema_version: "service-engagement-projection-v1",
    engagements: [
      { engagement_id: "dup", service_id: "product-validation-sprint" },
      { engagement_id: "dup", service_id: "launch-draft-pack" },
    ],
  }).rejection_reason?.startsWith("duplicate_engagement_id"), true);
  assert.equal(adaptServiceProjection({
    schema_version: "service-engagement-projection-v1",
    engagements: [{ service_id: "product-validation-sprint" }],
  }).rejection_reason, "missing_engagement_id");
  assert.equal(adaptServiceProjection(null).rejected, true);
  assert.match(String(adaptServiceProjection({
    schema_version: "service-engagement-projection-v1",
    engagements: [{
      engagement_id: "leak",
      service_id: "product-validation-sprint",
      cross_client_data: { other: "ws-b" },
    }],
  }).rejection_reason), /secret_or_cross_workspace|cross_workspace/);
  assert.equal(adaptServiceProjection({
    schema_version: "service-engagement-projection-v1",
    engagements: [{
      engagement_id: "sec",
      service_id: "product-validation-sprint",
      evidence: [{ title: "x", summary: "sk-live-abcdefghijklmnopqrstuvwxyz" }],
    }],
  }).rejected, true);
});

test("data_inadequate export lists exact missing client input", () => {
  const engagement = buildOneClientProjection().engagements[0];
  const exported = buildClientSafeServiceExport(engagement);
  assert.equal(exported.accepted, false);
  assert.match(String(exported.rejection_reason), /Missing client input/);
  assert.equal(Array.isArray(exported.payload?.required_from_client), true);
});

test("hook source uses shared apiFetch (#213 apiBase + bearer token) and never POSTs", async () => {
  const source = await readFile(new URL("../src/features/service-delivery-workbench/hooks/useServiceDeliveryWorkbench.ts", import.meta.url), "utf8");
  const requestHelper = await readFile(new URL("../src/lib/apiRequest.ts", import.meta.url), "utf8");
  assert.match(source, /apiFetch/);
  assert.match(requestHelper, /joinApiPath/);
  assert.match(requestHelper, /resolveApiBaseUrl/);
  assert.match(source, /adaptServiceProjection/);
  assert.doesNotMatch(source, /method: "POST"/);
  assert.doesNotMatch(source, /\.sort\(/);
});

test("adapter and filter sources never sort or recalculate contribution", async () => {
  const adapter = await readFile(new URL("../src/features/service-delivery-workbench/lib/adaptServiceProjection.ts", import.meta.url), "utf8");
  const filter = await readFile(new URL("../src/features/service-delivery-workbench/lib/filterEngagements.ts", import.meta.url), "utf8");
  assert.doesNotMatch(adapter, /\.sort\(/);
  assert.doesNotMatch(filter, /\.sort\(/);
  assert.match(adapter, /frontend_calculates: false/);
});
