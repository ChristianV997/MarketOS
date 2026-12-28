import { useState, useSyncExternalStore } from "react";
import { notifyManager, useQueryClient, type Query, type QueryCache } from "@tanstack/react-query";

import { ApiRequestError } from "../lib/apiRequest.ts";

/**
 * The first screen query whose newest attempt failed, or null.
 *
 * A polling query with no data drops its error while it asks again, so the
 * timestamps decide whether it is still failing and `seen` keeps what it said.
 * A query every screen has switched off does not count: the live feed replaced it.
 */
export function findLoadFailure(cache: QueryCache, seen: WeakMap<Query, unknown>): unknown {
  for (const query of cache.getAll()) {
    const { error, errorUpdatedAt, dataUpdatedAt } = query.state;
    if (error) seen.set(query, error);
    if (query.isActive() && errorUpdatedAt > dataUpdatedAt && seen.has(query)) return seen.get(query);
  }
  return null;
}

export function LoadFailureText({ error }: { error: unknown }) {
  if (!error) return null;
  return (
    <div role="status" className="mx-4 mt-3 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
      <p className="font-semibold">
        Some data did not load. {error instanceof ApiRequestError ? error.message : "The API did not answer with data."}
      </p>
      <p className="mt-1">Zeros and empty lists on this page may not be real.</p>
    </div>
  );
}

/** Says when any screen's data failed to load. Pages otherwise draw it as empty. */
export function LoadFailureNotice() {
  const cache = useQueryClient().getQueryCache();
  const [seen] = useState(() => new WeakMap<Query, unknown>());
  const read = () => findLoadFailure(cache, seen);
  const error = useSyncExternalStore(
    (onChange) => cache.subscribe(notifyManager.batchCalls(onChange)),
    read,
    read,
  );
  return <LoadFailureText error={error} />;
}
