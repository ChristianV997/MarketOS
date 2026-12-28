import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { pollEvery } from "./apiRequest.ts";

import { apiJson, readSignal } from "./apiRequest.ts";

const get = <T>(path: string, signal?: AbortSignal) => apiJson<T>(path, { signal: readSignal(signal) });

const post = <T>(path: string, body?: unknown) =>
  apiJson<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body != null ? JSON.stringify(body) : undefined,
  });

// Scalar params of the API's routes (product, action, category, price, ...)
// are plain FastAPI function args, which bind from the query string, not a
// JSON body — dict-typed params (validation, kill_criteria, ...) are the
// only ones that bind from a JSON body. This helper sends both: scalars as
// a query string, an optional dict payload as the JSON body.
async function postWithQuery<T>(
  path: string,
  query: Record<string, string | number | boolean | undefined>,
  body?: Record<string, unknown>
): Promise<T> {
  const qs = new URLSearchParams();
  Object.entries(query).forEach(([k, v]) => {
    if (v !== undefined) qs.set(k, String(v));
  });
  return post<T>(`${path}${qs.toString() ? `?${qs}` : ""}`, body);
}

const FAST = pollEvery(5_000);
const MED  = pollEvery(15_000);
const SLOW = pollEvery(60_000);

// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyData = any;

export const useMetricsData       = () => useQuery<AnyData>({ queryKey: ["metrics"],            queryFn: ({ signal }) => get("/metrics", signal),                         refetchInterval: FAST });
export const useSnapshot          = (opts?: { enabled?: boolean }) => useQuery<AnyData>({ queryKey: ["snapshot"], queryFn: ({ signal }) => get("/snapshot", signal), refetchInterval: FAST, ...opts });
export const useOpportunities     = () => useQuery<AnyData>({ queryKey: ["opportunities"],      queryFn: ({ signal }) => get("/opportunities?limit=30", signal),           refetchInterval: MED  });
export const useCampaigns         = () => useQuery<AnyData>({ queryKey: ["campaigns"],          queryFn: ({ signal }) => get("/campaigns", signal),                       refetchInterval: MED  });
export const useCreatives         = () => useQuery<AnyData>({ queryKey: ["creatives"],          queryFn: ({ signal }) => get("/creatives", signal),                       refetchInterval: MED  });
export const useGeo               = () => useQuery<AnyData>({ queryKey: ["geo"],                queryFn: ({ signal }) => get("/geo", signal),                             refetchInterval: MED  });
export const useAlerts            = () => useQuery<AnyData>({ queryKey: ["alerts"],             queryFn: ({ signal }) => get("/alerts", signal),                          refetchInterval: FAST });
export const useRisk              = () => useQuery<AnyData>({ queryKey: ["risk"],               queryFn: ({ signal }) => get("/risk", signal),                            refetchInterval: MED  });
export const useRiskStatus        = () => useQuery<AnyData>({ queryKey: ["risk_status"],        queryFn: ({ signal }) => get("/risk/status", signal),                     refetchInterval: FAST });
export const useAgents            = () => useQuery<AnyData>({ queryKey: ["agents"],             queryFn: ({ signal }) => get("/agents", signal),                          refetchInterval: MED  });
export const useRuntimeTasks      = () => useQuery<AnyData>({ queryKey: ["runtime_tasks"],      queryFn: ({ signal }) => get("/runtime/tasks", signal),                   refetchInterval: FAST });
export const useEvents            = (limit = 200) => useQuery<AnyData>({ queryKey: ["events", limit], queryFn: ({ signal }) => get(`/events?limit=${limit}`, signal),    refetchInterval: FAST });
export const usePredictionErrors  = () => useQuery<AnyData>({ queryKey: ["pred_errors"],        queryFn: ({ signal }) => get("/prediction_errors?limit=100", signal),     refetchInterval: MED  });
export const useCalibration       = () => useQuery<AnyData>({ queryKey: ["calibration"],        queryFn: ({ signal }) => get("/simulation/calibration", signal),          refetchInterval: SLOW });
export const useSimulationScores  = () => useQuery<AnyData>({ queryKey: ["sim_scores"],         queryFn: ({ signal }) => get("/simulation/scores?limit=20", signal),      refetchInterval: MED  });
export const usePlaybook          = () => useQuery<AnyData>({ queryKey: ["playbook"],           queryFn: ({ signal }) => get("/playbook", signal),                        refetchInterval: MED  });
export const usePortfolio         = () => useQuery<AnyData>({ queryKey: ["portfolio"],          queryFn: ({ signal }) => get("/portfolio", signal),                       refetchInterval: MED  });
export const useCapitalAllocation = () => useQuery<AnyData>({ queryKey: ["capital_allocation"], queryFn: ({ signal }) => get("/capital_allocation", signal),              refetchInterval: MED  });
export const useMacro             = () => useQuery<AnyData>({ queryKey: ["macro"],              queryFn: ({ signal }) => get("/macro", signal),                           refetchInterval: SLOW });
export const useCausal            = () => useQuery<AnyData>({ queryKey: ["causal"],             queryFn: ({ signal }) => get("/causal", signal),                          refetchInterval: SLOW });
export const useAccounts          = () => useQuery<AnyData>({ queryKey: ["accounts"],           queryFn: ({ signal }) => get("/accounts", signal),                        refetchInterval: MED  });
export const usePhase             = () => useQuery<AnyData>({ queryKey: ["phase"],              queryFn: ({ signal }) => get("/phase", signal),                           refetchInterval: MED  });
export const useBandit            = () => useQuery<AnyData>({ queryKey: ["bandit"],             queryFn: ({ signal }) => get("/bandit", signal),                          refetchInterval: SLOW });

export function useTriggerCycle() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: () => post("/cycle"), onSuccess: () => qc.invalidateQueries() });
}
export function usePauseRunner() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: () => post("/runner/pause"), onSuccess: () => qc.invalidateQueries({ queryKey: ["snapshot"] }) });
}
export function useResumeRunner() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: () => post("/runner/resume"), onSuccess: () => qc.invalidateQueries({ queryKey: ["snapshot"] }) });
}
export function useActivateKillSwitch() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (reason: string) => post("/risk/killswitch/activate", { reason }), onSuccess: () => qc.invalidateQueries() });
}
export function useDeactivateKillSwitch() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: () => post("/risk/killswitch/deactivate"), onSuccess: () => qc.invalidateQueries() });
}
export function useCampaignOverride() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: ({ id, action }: { id: string; action: string }) => postWithQuery(`/campaigns/${encodeURIComponent(id)}/override`, { action }), onSuccess: () => qc.invalidateQueries({ queryKey: ["campaigns"] }) });
}
export function useTikTokLaunch() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: (product: string) => postWithQuery<AnyData>("/tiktok/launch", { product }), onSuccess: () => qc.invalidateQueries() });
}

// ── services.* module routes (api/routes/services.py) ───────────────────
// Form-submitted actions, not polling reads — mutation hooks, matching the
// pattern above, not the useQuery polling hooks used for read-only panels.

export interface UnitEconomicsInput {
  product: string; cost: number; price: number; shipping?: number;
  category?: string; geo?: string; workspace?: string;
}
export function useUnitEconomics() {
  return useMutation({
    mutationFn: (input: UnitEconomicsInput) =>
      postWithQuery<AnyData>("/api/services/unit-economics", { ...input }),
  });
}

export interface EcommerceOperatorInput {
  product: string; category?: string; budget_ceiling?: number;
  attribution_method?: string; proposed_scale_amount?: number;
  live_action?: boolean; workspace?: string;
  validation?: Record<string, unknown>; unit_economics?: Record<string, unknown>;
  supplier_assumptions?: Record<string, unknown>; kill_criteria?: Record<string, unknown>;
}
export function useEcommerceOperator() {
  return useMutation({
    mutationFn: ({
      validation, unit_economics, supplier_assumptions, kill_criteria, ...query
    }: EcommerceOperatorInput) =>
      postWithQuery<AnyData>("/api/services/ecommerce-operator", query, {
        validation, unit_economics, supplier_assumptions, kill_criteria,
      }),
  });
}

export interface ProductAuditInput {
  product: string; category?: string; price?: number; workspace?: string;
}
export function useProductAudit() {
  return useMutation({
    mutationFn: (input: ProductAuditInput) =>
      postWithQuery<AnyData>("/api/services/product-audit", { ...input }),
  });
}

export interface CreativeGrowthInput {
  product: string; category?: string; workspace?: string;
}
export function useCreativeGrowth() {
  return useMutation({
    mutationFn: (input: CreativeGrowthInput) =>
      postWithQuery<AnyData>("/api/services/creative-growth", { ...input }),
  });
}

export interface CustomerIntelligenceInput {
  business_type: string; vertical?: string; target_geo?: string;
  category?: string; workspace?: string;
}
export function useCustomerIntelligence() {
  return useMutation({
    mutationFn: (input: CustomerIntelligenceInput) =>
      postWithQuery<AnyData>("/api/services/customer-intelligence", { ...input }),
  });
}

export interface DigitalProductInput {
  offer_name: string; product_type?: string; target_customer?: string;
  transformation_promised?: string; price?: number; target_buyers?: number;
  has_existing_audience?: boolean; workspace?: string;
}
export function useDigitalProduct() {
  return useMutation({
    mutationFn: (input: DigitalProductInput) =>
      postWithQuery<AnyData>("/api/services/digital-product", { ...input }),
  });
}

export interface SalesAutomationInput {
  vertical: string; workspace?: string;
}
export function useSalesAutomation() {
  return useMutation({
    mutationFn: ({ vertical, workspace }: SalesAutomationInput) =>
      postWithQuery<AnyData>("/api/services/sales-automation", { vertical, workspace }),
  });
}

export interface ProfitStackAdvisorInput {
  business_name: string; business_model?: string; target_geo?: string;
  expected_monthly_revenue?: number; expected_monthly_orders?: number;
  margin_sensitivity?: string; is_white_labeled_client_facing?: boolean;
  postiz_legal_approval?: boolean; category?: string;
  supplier_cost?: number; retail_price?: number; workspace?: string;
}
export function useProfitStackAdvisor() {
  return useMutation({
    mutationFn: (input: ProfitStackAdvisorInput) =>
      postWithQuery<AnyData>("/api/services/profit-stack-advisor", { ...input }),
  });
}
