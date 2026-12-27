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

  const adapted = useMemo(() => {
    if (probe.data) {
      return adaptServiceProjection(probe.data, "live-get");
    }
    const fixture = adaptServiceProjection(buildDemoProjection(), "fixture");
    return fixture;
  }, [probe.data]);

  const projection = adapted.projection;
  const [filters, setFilters] = useState<WorkbenchFilters>(EMPTY_FILTERS);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    return onAuthTokenProviderChange(() => {
      setFilters(EMPTY_FILTERS);
      setSelectedId(null);
    });
  }, []);

  const view = composeWorkbenchViewModel({
    isLoading: probe.isLoading,
    errorMessage: adapted.rejected
      ? adapted.rejection_reason
      : probe.isError
        ? `Canonical ${FUTURE_WORKBENCH_PATH} unavailable (${probe.error instanceof Error ? probe.error.message : "error"}). Showing fixture/manual copies only.`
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
    recovery: "Clear filters or reload fixtures. Live fetch remains unavailable until a canonical projection ships. Do not treat this board as live client evidence.",
  };
}
