import assert from "node:assert/strict";
import { test } from "node:test";
import { setTimeout as sleep } from "node:timers/promises";

import { importSrc } from "./helpers/load-ts.mjs";

// TanStack Query does not run intervals without a window.
globalThis.window ??= {};
const { QueryClient, QueryObserver } = await import("@tanstack/react-query");
const { ApiRequestError, pollEvery } = await importSrc("lib/apiRequest.ts");

const interval = (error) => pollEvery(5_000)({ state: { error } });

test("a refused sign-in or permission stops the polling", () => {
  assert.equal(interval(new ApiRequestError(401, "/risk")), false);
  assert.equal(interval(new ApiRequestError(403, "/risk")), false);
});

test("an unavailable server is asked again, but slowly", () => {
  assert.equal(interval(new ApiRequestError(503, "/risk")), 60_000);
});

test("success and ordinary failures keep the normal pace", () => {
  assert.equal(interval(null), 5_000);
  assert.equal(interval(new ApiRequestError(500, "/risk")), 5_000);
  assert.equal(interval(new TypeError("fetch failed")), 5_000);
});

async function requestsMade(status) {
  let calls = 0;
  const client = new QueryClient();
  const observer = new QueryObserver(client, {
    queryKey: ["probe", status],
    queryFn: async () => {
      calls += 1;
      if (status) throw new ApiRequestError(status, "/probe");
      return {};
    },
    retry: false,
    refetchInterval: pollEvery(10),
  });
  const unsubscribe = observer.subscribe(() => {});
  await sleep(120);
  unsubscribe();
  client.clear();
  return calls;
}

test("the query library really stops asking after a refusal", async () => {
  assert.equal(await requestsMade(401), 1);
  assert.ok((await requestsMade(null)) > 3);
});

test("every polled read in the API hooks goes through pollEvery", async () => {
  const { readFile } = await import("node:fs/promises");
  const source = await readFile(new URL("../src/lib/api.ts", import.meta.url), "utf8");
  for (const name of ["FAST", "MED ", "SLOW"]) assert.match(source, new RegExp(`const ${name} *= pollEvery\\(`));
  assert.doesNotMatch(source, /refetchInterval: *\d/);
});
