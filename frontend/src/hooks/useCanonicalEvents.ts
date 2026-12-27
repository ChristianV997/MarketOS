import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { fetchBenchmarkMatrix, fetchCommerceRuns, fetchCompetitionSummaries, fetchEventTimeline, fetchEvents, fetchEventsReadiness, fetchPhase1Readiness, fetchPublicMarketBenchmark, fetchOpportunityRankings, fetchResearchPortfolios, fetchShopifyImports, fetchSupplierEvidenceEvents, runPublicCommerceMvp, type EventQueryParams, type PublicCommerceRunRequest } from "@/lib/canonicalEventsApi";

const key = (name: string, params?: EventQueryParams) => ["canonical-events", name, params ?? {}] as const;
const options = { staleTime: 30_000 };

export interface EventHookOptions {
  enabled?: boolean;
}

export const useEventTimeline = (params: EventQueryParams, opts?: EventHookOptions) => useQuery({ queryKey: key("timeline", params), queryFn: ({ signal }) => fetchEventTimeline(params, signal), ...options, ...opts });
export const useEventRecords = (params: EventQueryParams, opts?: EventHookOptions) => useQuery({ queryKey: key("records", params), queryFn: ({ signal }) => fetchEvents(params, signal), ...options, ...opts });
export const useCommerceRuns = (params: EventQueryParams, opts?: EventHookOptions) => useQuery({ queryKey: key("commerce-runs", params), queryFn: ({ signal }) => fetchCommerceRuns(params, signal), ...options, ...opts });
export const useShopifyImports = (params: EventQueryParams, opts?: EventHookOptions) => useQuery({ queryKey: key("shopify-imports", params), queryFn: ({ signal }) => fetchShopifyImports(params, signal), ...options, ...opts });
export const useSupplierEvidenceEvents = (params: EventQueryParams, opts?: EventHookOptions) => useQuery({ queryKey: key("supplier-evidence", params), queryFn: ({ signal }) => fetchSupplierEvidenceEvents(params, signal), ...options, ...opts });
export const useOpportunityRankings = (params: EventQueryParams, opts?: EventHookOptions) => useQuery({ queryKey: key("opportunity-rankings", params), queryFn: ({ signal }) => fetchOpportunityRankings(params, signal), ...options, ...opts });
export const useCompetitionSummaries = (params: EventQueryParams, opts?: EventHookOptions) => useQuery({ queryKey: key("competition-summaries", params), queryFn: ({ signal }) => fetchCompetitionSummaries(params, signal), ...options, ...opts });
export const useResearchPortfolios = (params: EventQueryParams, opts?: EventHookOptions) => useQuery({ queryKey: key("research-portfolios", params), queryFn: ({ signal }) => fetchResearchPortfolios(params, signal), ...options, ...opts });
export const useEventsReadiness = (opts?: EventHookOptions) => useQuery({ queryKey: key("readiness"), queryFn: ({ signal }) => fetchEventsReadiness(signal), ...options, ...opts });
export const usePhase1Readiness = (opts?: EventHookOptions) => useQuery({ queryKey: key("phase1-readiness"), queryFn: ({ signal }) => fetchPhase1Readiness(signal), ...options, ...opts });
export const useBenchmarkMatrix = (opts?: EventHookOptions) => useQuery({ queryKey: key("benchmark-matrix"), queryFn: ({ signal }) => fetchBenchmarkMatrix(signal), ...options, ...opts });
export const usePublicMarketBenchmark = (opts?: EventHookOptions) => useQuery({ queryKey: key("public-market-benchmark"), queryFn: ({ signal }) => fetchPublicMarketBenchmark(signal), ...options, ...opts });

export function usePublicCommerceMvpRun() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (request: PublicCommerceRunRequest) => runPublicCommerceMvp(request),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["canonical-events"] }),
  });
}
