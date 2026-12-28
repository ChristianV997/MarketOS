// Fills in and submits the real consulting research page against a mock that refuses what the backend refuses.
import { mount, until } from "./helpers/mini-dom.mjs";

import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { afterEach, test } from "node:test";
import { createElement } from "react";

import { importSrc } from "./helpers/load-ts.mjs";
import { proposalRequestRefusal } from "./helpers/proposal-contract.mjs";

const FEATURE = "features/consulting-research-surface";
const { ConsultingResearchSurfacePage } = await importSrc(`${FEATURE}/ConsultingResearchSurfacePage`);
const { CONSULTING_OFFERS } = await importSrc(`${FEATURE}/contracts/liveResearchReport`);
const { fetchLiveOpportunityReview, fetchLiveProposalDraft } = await importSrc(`${FEATURE}/lib/liveResearchReportApi`);

const read = (path) => readFileSync(new URL(path, import.meta.url), "utf8");
/** Also posted to the real route by tests/identity/test_flagship_workflow.py. */
const REQUEST = JSON.parse(read("./fixtures/proposal-draft-request.json"));
const session = { getAccessToken: async () => "operator" };

let screen;
afterEach(() => {
  screen?.unmount();
  screen = null;
});

async function open() {
  const sent = [];
  const fetchImpl = async (url, init) => {
    const body = JSON.parse(init.body);
    sent.push({ url, body, headers: init.headers });
    if (url.endsWith("/opportunity")) return Response.json({ marker: "REVIEW-SHOWN" });
    const refusal = proposalRequestRefusal(body);
    return refusal ? Response.json({ detail: refusal }, { status: 422 }) : Response.json({ marker: "DRAFT-SHOWN" });
  };
  screen = await mount(createElement(ConsultingResearchSurfacePage, { session, fetchImpl, apiBaseUrl: "" }));
  return sent;
}

const FIELDS = {
  "Candidate / product query": "portable blender",
  Geography: "US",
  "Client workspace (X-MarketOS-Workspace)": "ws_client",
  "Client id": "client-alpha",
  "Client objective": REQUEST.client_objective,
  "Client geography": "Mexico",
  "Proposal language": "es-MX",
  Scope: REQUEST.scope,
};

async function fill(fields = FIELDS) {
  for (const [label, value] of Object.entries(fields)) await screen.type(label, value);
}

async function draft() {
  await fill();
  await screen.tick("Unit and Service Economics");
  await screen.tick("Diagnostic Audit");
  await screen.submit("Generate proposal draft");
  await until(() => screen.text().includes("DRAFT-SHOWN"), "the draft");
}

test("the proposal form sends the request the backend accepts", async () => {
  const sent = await open();
  await draft();
  assert.equal(sent.length, 1);
  assert.deepEqual(sent[0].body, REQUEST);
  assert.equal(sent[0].headers["X-MarketOS-Workspace"], "ws_client");
});

test("each missing required field is named and nothing is sent", async () => {
  const sent = await open();
  await fill();
  await screen.submit("Generate proposal draft");
  await until(() => screen.text().includes("Select at least one offer."), "the offer message");
  await screen.tick("Diagnostic Audit");
  for (const [label, message] of [
    ["Client workspace (X-MarketOS-Workspace)", "Enter the client workspace"],
    ["Client id", "Enter a client id"],
    ["Client objective", "Enter a client objective"],
    ["Client geography", "Enter the client geography"],
    ["Proposal language", "Enter the proposal language"],
    ["Scope", "Enter the proposal scope"],
    ["Pricing currency", "Pricing currency must be one of"],
  ]) {
    await screen.type(label, " ");
    await screen.submit("Generate proposal draft");
    await until(() => screen.text().includes(message), message);
    await screen.type(label, FIELDS[label] ?? "USD");
  }
  assert.deepEqual(sent, []);
});

test("a draft goes when the client changes, and a review and draft go when the query changes", async () => {
  await open();
  await draft();
  await screen.click("Review stored opportunity");
  await until(() => screen.text().includes("REVIEW-SHOWN"), "the review");

  await screen.type("Client workspace (X-MarketOS-Workspace)", "ws_other");
  await until(() => !screen.text().includes("DRAFT-SHOWN"), "the old client's draft to go");
  assert.ok(screen.text().includes("REVIEW-SHOWN"), "the review is about the product, not the client");

  await screen.submit("Generate proposal draft");
  await until(() => screen.text().includes("DRAFT-SHOWN"), "the new draft");
  await screen.type("Candidate / product query", "desk lamp");
  await until(() => !/REVIEW-SHOWN|DRAFT-SHOWN/.test(screen.text()), "the old review and draft to go");
});

test("the review and proposal calls work when the API is on another host", async () => {
  const seen = [];
  const options = {
    session,
    baseUrl: "https://api.example.test",
    fetchImpl: async (url, init) => {
      seen.push(url);
      assert.notEqual(init.mode, "same-origin", "a browser rejects a cross-host call in same-origin mode");
      assert.equal(init.redirect, "error");
      return Response.json({});
    },
  };
  const review = { request_version: "stored-opportunity-review-request-v1", query: "portable blender" };
  assert.equal((await fetchLiveOpportunityReview({ ...options, request: review })).kind, "ok");
  assert.equal((await fetchLiveProposalDraft({ ...options, request: REQUEST, clientWorkspaceHeader: "ws_client" })).kind, "ok");
  assert.deepEqual(seen, ["opportunity", "proposal-draft"].map((name) => `https://api.example.test/api/consulting-research/${name}`));
});

test("a 400 that asks for a workspace is named", async () => {
  const result = await fetchLiveProposalDraft({
    session, request: REQUEST, baseUrl: "",
    fetchImpl: async () => Response.json({ detail: { code: "workspace_selection_required" } }, { status: 400 }),
  });
  assert.equal(result.reason, "workspace_selection_required");
});

test("the offered ids are the backend's catalog", () => {
  const source = read("../../services/consulting_offers/schemas.py").match(/^OFFER_IDS = \(([^)]*)\)/m)[1];
  assert.deepEqual(CONSULTING_OFFERS.map((offer) => offer.id), [...source.matchAll(/"([^"]+)"/g)].map((match) => match[1]));
});
