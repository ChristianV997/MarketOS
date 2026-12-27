import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import { afterEach, test } from "node:test";
import React from "react";
import ReactDOMServer from "react-dom/server";
import { MemoryRouter } from "react-router-dom";

import { importSrc } from "./helpers/load-ts.mjs";

const auth = await importSrc("lib/authToken.ts");
const { useWsStore } = await importSrc("store/ws.ts");
const { useRuntimeStore } = await importSrc("runtimeStore.ts");
const { fetchEventTimeline, runPublicCommerceMvp } = await importSrc("lib/canonicalEventsApi.ts");
const { fetchOwnerPerformanceReport } = await importSrc("features/owner-performance/lib/fetchOwnerPerformance.ts");
const { DEMO_OBSERVED_REPORT } = await importSrc("features/owner-performance/fixtures/demoReport.ts");
const {
  OPERATOR_JOURNEY_STAGES,
  OperatorJourneyBar,
  isOperatorJourneyPath,
} = await importSrc("components/OperatorJourneyBar.tsx");

const realFetch = globalThis.fetch;

afterEach(() => {
  auth.setAuthTokenProvider(null);
  useWsStore.getState().reset();
  useRuntimeStore.getState().clear();
  globalThis.fetch = realFetch;
});

test("sidebar exposes all 7 operator workflow surfaces with distinct icons and supervised label", async () => {
  const sidebar = await readFile(new URL("../src/components/layout/Sidebar.tsx", import.meta.url), "utf8");
  for (const route of [
    "/operator/consulting-research",
    "/operator/events",
    "/operator/first-phase",
    "/operator/research",
    "/operator/performance",
    "/operator/approval-ledger",
    "/operator/services",
    "/client/profile",
  ]) {
    assert.ok(sidebar.includes(`"${route}"`), `missing sidebar route ${route}`);
  }
  const entries = [...sidebar.matchAll(/to:\s*"([^"]+)",\s*icon:\s*(\w+)/g)];
  const operatorIcons = entries
    .filter(([_, to]) => to.startsWith("/operator/") || to === "/client/profile")
    .map(([_, __, icon]) => icon);
  assert.equal(new Set(operatorIcons).size, operatorIcons.length, "each operator/client workflow link uses a distinct icon");
  assert.doesNotMatch(sidebar, /autonomous/i);
  assert.match(sidebar, /supervised\s*·\s*dry-run/i);
});

test("operator journey bar renders 7 ordered stages only on operator/research routes with aria-current", () => {
  assert.equal(OPERATOR_JOURNEY_STAGES.length, 7);
  assert.equal(isOperatorJourneyPath("/"), false);
  assert.equal(isOperatorJourneyPath("/campaigns"), false);
  assert.equal(isOperatorJourneyPath("/client/profile"), false);
  assert.equal(isOperatorJourneyPath("/research"), true);
  assert.equal(isOperatorJourneyPath("/operator/first-phase"), true);

  const nonOperatorHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(MemoryRouter, null, React.createElement(OperatorJourneyBar, { pathname: "/" })),
  );
  assert.equal(nonOperatorHtml, "");

  const cockpitHtml = ReactDOMServer.renderToStaticMarkup(
    React.createElement(
      MemoryRouter,
      null,
      React.createElement(OperatorJourneyBar, { pathname: "/operator/first-phase" }),
    ),
  );
  assert.match(cockpitHtml, /role="region"/);
  assert.match(cockpitHtml, /aria-label="Operator workflow stages"/);
  assert.doesNotMatch(cockpitHtml, /<(?:nav|header|main)\b/);
  assert.match(cockpitHtml, /href="\/operator\/first-phase"[^>]*aria-current="page"|aria-current="page"[^>]*href="\/operator\/first-phase"/);
  const decodedHtml = cockpitHtml.replaceAll("&amp;", "&");
  for (const stage of OPERATOR_JOURNEY_STAGES) {
    assert.ok(decodedHtml.includes(stage.label), stage.label);
  }
});

test("operator session control stays strictly in-memory with zero persistence or logging sinks", async () => {
  const source = await readFile(new URL("../src/components/OperatorSessionControl.tsx", import.meta.url), "utf8");
  assert.doesNotMatch(source, /localStorage|sessionStorage|indexedDB|document\.cookie|console\./);
  assert.doesNotMatch(source, /method:\s*["']POST["']|\bfetch\(/);
  assert.match(source, /type="password"/);
  assert.match(source, /autoComplete="off"/);
  assert.match(source, /setAuthTokenProvider/);
});

test("ws and runtime stores clear completely on reset / session boundary", () => {
  useWsStore.getState().handleMessage({ type: "snapshot", cycle: 99, phase: "SCALE" });
  useWsStore.getState().handleMessage({ type: "tick", capital: 1500, avg_roas: 2.1 });
  useWsStore.getState().handleMessage({ type: "worker", worker: "w-1" });
  useWsStore.getState().handleMessage({ type: "task_inventory", total: 4 });
  useRuntimeStore.getState().append({ type: "cycle", ts: 1 });

  assert.equal(useWsStore.getState().snapshot?.cycle, 99);
  assert.equal(useWsStore.getState().capitalHistory.length, 1);
  assert.equal(useRuntimeStore.getState().events.length, 1);

  useWsStore.getState().reset();
  useRuntimeStore.getState().clear();

  assert.equal(useWsStore.getState().snapshot, null);
  assert.deepEqual(useWsStore.getState().capitalHistory, []);
  assert.deepEqual(useWsStore.getState().roasHistory, []);
  assert.equal(useWsStore.getState().lastWorker, null);
  assert.equal(useWsStore.getState().taskInventory, null);
  assert.deepEqual(useRuntimeStore.getState().events, []);
});

test("service delivery workbench and owner performance attach bearer tokens and forward AbortSignal", async () => {
  const workbenchHook = await readFile(
    new URL("../src/features/service-delivery-workbench/hooks/useServiceDeliveryWorkbench.ts", import.meta.url),
    "utf8",
  );
  assert.doesNotMatch(workbenchHook, /\bfetch\(/);
  assert.match(workbenchHook, /apiFetch\(FUTURE_WORKBENCH_PATH,\s*\{\s*method:\s*"GET",\s*signal\s*\}\)/);
  assert.match(workbenchHook, /onAuthTokenProviderChange/);

  const seen = [];
  const mockFetch = async (url, init) => {
    seen.push({ url, init });
    if (init?.signal?.aborted) {
      const err = new Error("The operation was aborted.");
      err.name = "AbortError";
      throw err;
    }
    return new Response(JSON.stringify(DEMO_OBSERVED_REPORT), {
      status: 200,
      headers: { "Content-Type": "application/json" },
    });
  };

  // Signed out: no Authorization header
  await fetchOwnerPerformanceReport(mockFetch);
  assert.equal(seen[0].init.headers.Authorization, undefined);
  assert.equal(seen[0].init.redirect, undefined);

  // Signed in: Authorization bearer attached + redirect refused + signal forwarded
  auth.setAuthTokenProvider(() => "tok-owner-perf.123");
  const controller = new AbortController();
  await fetchOwnerPerformanceReport(mockFetch, { signal: controller.signal });
  assert.equal(seen[1].init.headers.Authorization, "Bearer tok-owner-perf.123");
  assert.equal(seen[1].init.redirect, "error");
  assert.equal(seen[1].init.signal, controller.signal);

  // Aborted request rethrows AbortError instead of disguising cancellation as endpoint unavailable
  controller.abort();
  await assert.rejects(
    () => fetchOwnerPerformanceReport(mockFetch, { signal: controller.signal }),
    (err) => err instanceof Error && err.name === "AbortError",
  );
});

test("canonical events client forwards AbortSignal and operator event dashboard omits caller workspace_id", async () => {
  const calls = [];
  globalThis.fetch = async (url, init) => {
    calls.push({ url: String(url), init });
    return new Response(JSON.stringify({ events: [], event_type_counts: {}, aggregate_type_counts: {}, first_occurred_at: null, last_occurred_at: null, warnings: [], workspace_id: "ws-server" }), { status: 200 });
  };
  auth.setAuthTokenProvider(() => "tok-events.456");
  const controller = new AbortController();
  await fetchEventTimeline({ source: "jsonl", limit: 25 }, controller.signal);
  assert.equal(calls[0].url, "/api/events/timeline?source=jsonl&limit=25");
  assert.equal(calls[0].init.headers.get("authorization"), "Bearer tok-events.456");
  assert.equal(calls[0].init.signal, controller.signal);
  assert.doesNotMatch(calls[0].url, /workspace_id/);

  globalThis.fetch = async (url, init) => {
    calls.push({ url: String(url), init });
    return new Response(JSON.stringify({ status: "blocked", public_source_status: "blocked", signal_count: 0, candidate_count: 0, selected_candidate: null, event_count: 0, event_type_counts: {}, write_targets: [], warnings: [], blockers: [], read_only: true, advisory: true, mutated: false }), { status: 200 });
  };
  await runPublicCommerceMvp({
    query: "desk lamp",
    max_signals: 5,
    max_candidates: 5,
    allow_public_network: true,
    include_shopify_fixture_context: false,
    source: "google_news_rss",
    event_target: "none",
  });
  const sentBody = JSON.parse(calls[1].init.body);
  assert.equal("workspace_id" in sentBody, false, "caller never asserts workspace_id; server binds access.workspace_id");

  const eventDashboard = await readFile(new URL("../src/pages/OperatorEventDashboard.tsx", import.meta.url), "utf8");
  assert.doesNotMatch(eventDashboard, /publicWorkspace/);
  assert.match(eventDashboard, /enabled:\s*tab\s*===\s*"timeline"/);
  assert.match(eventDashboard, /enabled:\s*tab\s*===\s*"commerce"/);
  assert.match(eventDashboard, /onAuthTokenProviderChange/);
  assert.doesNotMatch(eventDashboard, /â€¦/);
});

test("main router lazy-loads route chunks and clears ws + runtime + query caches on session change", async () => {
  const main = await readFile(new URL("../src/main.tsx", import.meta.url), "utf8");
  assert.match(main, /lazy\(\(\)\s*=>\s*import\("\.\/pages\/Dashboard"\)\)/);
  assert.match(main, /lazy\(\(\)\s*=>\s*import\("\.\/pages\/FirstPhaseEvidenceCockpit"\)\)/);
  assert.match(main, /lazy\(\(\)\s*=>\s*import\("\.\/pages\/OwnerPerformance"\)\)/);
  assert.match(main, /path:\s*"\/operator\/performance"/);
  assert.match(main, /useWsStore\.getState\(\)\.reset\(\)/);
  assert.match(main, /useRuntimeStore\.getState\(\)\.clear\(\)/);
  assert.match(main, /queryClient\.resetQueries\(\)/);
});

test("a public run still in flight at a session switch never reports into the new session", async () => {
  const { MutationObserver, QueryClient } = await import("@tanstack/react-query");
  let finish;
  const observer = new MutationObserver(new QueryClient(), { mutationFn: () => new Promise((resolve) => { finish = resolve; }) });
  const unsubscribe = observer.subscribe(() => {});
  const shown = [];
  const run = observer.mutate(undefined, { onSuccess: (result) => shown.push(result) });
  await new Promise((resolve) => setTimeout(resolve, 0));
  observer.reset();
  finish("previous workspace result");
  await run;
  assert.deepEqual(shown, []);
  unsubscribe();

  const eventDashboard = await readFile(new URL("../src/pages/OperatorEventDashboard.tsx", import.meta.url), "utf8");
  assert.match(eventDashboard, /onAuthTokenProviderChange\(\(\) => \{[^}]*publicRun\.reset\(\)/);
});
