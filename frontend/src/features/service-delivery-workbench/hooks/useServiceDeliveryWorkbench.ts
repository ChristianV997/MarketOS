import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { FUTURE_WORKBENCH_PATH } from "../contracts/serviceEngagementProjection.ts";
import { buildDemoProjection } from "../fixtures/buildFixtures.ts";
import { adaptServiceProjection } from "../lib/adaptServiceProjection.ts";
import { composeWorkbenchViewModel } from "../lib/composeWorkbenchViewModel.ts";
import { EMPTY_FILTERS, type WorkbenchFilters } from "../lib/filterEngagements.ts";
import { apiFetch, ApiRequestError, describeStatus } from "@/lib/apiRequest";
import { onAuthTokenProviderChange } from "@/lib/authToken";

/**
 * Probes the canonical GET through the shared apiFetch helper (apiBase + bearer token + AbortSignal).
 * Never POSTs. A missing or refused route stays unavailable; fixtures are display-only, never success.
 */
async function probeWorkbenchProjection(signal?: AbortSignal): Promise<unknown> {
  const response = await apiFetch(FUTURE_WORKBENCH_PATH, { method: "GET", signal });
  if (!response.ok) {
    throw new ApiRequestError(response.status, FUTURE_WORKBENCH_PATH, `${describeStatus(response.status)} ${FUTURE_WORKBENCH_PATH}`);
  }
  return response.json();
}

export function useServiceDeliveryWorkbench() {
  const probe = useQuery({
    queryKey: ["service-delivery-workbench-projection"],
    queryFn: ({ signal }) => probeWorkbenchProjection(signal),
    retry: false,
    refetchOnWindowFocus: false,
  });

  const [demoMode, setDemoMode] = useState(false);

  const adapted = useMemo(() => {
    // An explicit demo choice wins: the server can answer 200 with nothing to show.
    if (demoMode) {
      return adaptServiceProjection(buildDemoProjection(), "fixture");
    }
    if (probe.data) {
      return adaptServiceProjection(probe.data, "live-get");
    }
    return { projection: null, rejected: false, rejection_reason: null };
  }, [probe.data, demoMode]);

  const projection = adapted.projection;
  const [filters, setFilters] = useState<WorkbenchFilters>(EMPTY_FILTERS);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    return onAuthTokenProviderChange(() => {
      setDemoMode(false);
      setFilters(EMPTY_FILTERS);
      setSelectedId(null);
    });
  }, []);

  const view = composeWorkbenchViewModel({
    isLoading: probe.isLoading && !demoMode,
    errorMessage: adapted.rejected
      ? adapted.rejection_reason
      : probe.isError
        ? demoMode
          ? `Canonical ${FUTURE_WORKBENCH_PATH} unavailable (${probe.error instanceof Error ? probe.error.message : "error"}). Showing explicit demo fixtures only.`
          : `Canonical ${FUTURE_WORKBENCH_PATH} unavailable (${probe.error instanceof Error ? probe.error.message : "error"}). No demo data was substituted.`
        : null,
    projection,
    filters,
    selectedId,
  });

  return {
    projection,
    filters,
    setFilters,
    selectedId: view.selected?.engagement_id ?? selectedId,
    setSelectedId,
    view,
    demoMode,
    isFetching: probe.isFetching,
    loadDemoFixtures: () => setDemoMode(true),
    clearDemoFixtures: () => setDemoMode(false),
    retryLive: () => {
      setDemoMode(false);
      void probe.refetch();
    },
    recovery: "Retry the live endpoint or explicitly opt in to demo fixtures. Do not treat demo fixtures as live client evidence.",
  };
}
