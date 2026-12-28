/** Read-only browser client for the canonical-event operator routes. */

import { apiFetch, ApiRequestError, describeStatus } from "./apiRequest.ts";

export type EventSource = "jsonl" | "supabase_staging";

export interface EventQueryParams {
  workspace_id?: string;
  event_type?: string;
  aggregate_type?: string;
  aggregate_id?: string;
  correlation_id?: string;
  source?: EventSource;
  limit?: number;
  offset?: number;
}

export interface EventRecordView {
  event_id: string;
  workspace_id: string | null;
  event_type: string;
  aggregate_type: string;
  aggregate_id: string;
  occurred_at: number;
  source: string;
  correlation_id: string | null;
  causation_id: string | null;
  replay_hash: string;
  payload_summary: Record<string, unknown>;
  metadata_summary: Record<string, unknown>;
  dry_run: boolean;
  advisory: boolean;
  read_only: boolean;
  pii_redacted: boolean;
  authority_flags: string[];
}

export interface EventTimeline {
  workspace_id: string | null;
  events: EventRecordView[];
  event_type_counts: Record<string, number>;
  aggregate_type_counts: Record<string, number>;
  first_occurred_at: number | null;
  last_occurred_at: number | null;
  warnings: string[];
}

export interface CommerceRunSummary {
  workspace_id: string | null;
  run_id: string;
  query: string;
  status: string;
  candidate_count: number;
  selected_candidate: string | null;
  economics_present: boolean;
  creative_packet_present: boolean;
  landing_page_packet_present: boolean;
  store_draft_packet_present: boolean;
  approval_packet_present: boolean;
  vendor_recommendations_present: boolean;
  event_count: number;
  warnings: string[];
  blockers: string[];
}

export interface ShopifyImportSummary {
  workspace_id: string | null;
  batch_id: string;
  product_count: number;
  variant_count: number;
  collection_count: number;
  order_count: number;
  line_item_count: number;
  customer_count: number;
  pii_redacted: boolean;
  observed_revenue_total: number;
  average_order_value: number;
  event_count: number;
  warnings: string[];
}

export interface ScoreDimensionView {
  name: string;
  raw_value: number | null;
  normalized_value: number | null;
  weight: number;
  contribution: number;
  reason: string;
  provenance: "observed" | "derived" | "assumed" | "unavailable";
  is_unknown: boolean;
}

export interface OpportunityScoreView {
  candidate_id: string;
  product_name: string;
  dimensions: ScoreDimensionView[];
  composite_score: number;
  confidence: number;
  observed_pct: number;
  derived_pct: number;
  assumed_pct: number;
  unknown_pct: number;
  reasons: string[];
  risks: string[];
  unknowns: string[];
  blockers: string[];
  recommended_action: string;
  operator_override: { score: number; reason?: string } | null;
}

export interface OpportunityRankingSummary {
  workspace_id: string | null;
  run_id: string;
  query: string;
  top_candidate_id: string | null;
  candidate_count: number;
  scores: OpportunityScoreView[];
  event_count: number;
}

export interface CompetitorOfferView {
  source: string;
  source_url: string;
  crawl_timestamp: number;
  external_listing_id: string;
  title: string;
  field_status: Record<string, string>;
  price: number | null;
  currency: string;
  availability: string;
  shipping_cost: number | null;
  brand: string;
  seller: string;
  rating: number | null;
  review_count: number | null;
  variant_count: number | null;
  image: string;
  confidence: number;
  warnings: string[];
}

export interface MarginView {
  candidate_id: string;
  observed_gross_margin: number | null;
  observed_margin_low: number | null;
  observed_margin_high: number | null;
  observed_supplier_advantage: number | null;
  observed_pricing_confidence: number;
  observed_margin_confidence: number;
  provenance: Record<string, string>;
  warnings: string[];
}

export interface CompetitionSummaryView {
  workspace_id: string | null;
  run_id: string;
  query: string;
  observed_competitor_count: number;
  observed_median_price: number | null;
  market_saturation: number | null;
  market_maturity: string;
  confidence: number;
  offers: CompetitorOfferView[];
  margin: MarginView | null;
  event_count: number;
}

export interface MarketOpportunityReportView {
  candidate_id: string;
  product_name: string;
  opportunity_score: number | null;
  opportunity_confidence: number | null;
  supplier_summary: { attempted: boolean; unit_cost: number | null; shipping_cost: number | null; supplier: string | null; source_url: string };
  competition_summary: { observed_competitor_count: number; market_saturation: number | null; market_maturity: string; confidence: number };
  observed_pricing: { median: number | null; mean: number | null; min: number | null; max: number | null };
  observed_supplier_cost: number | null;
  observed_margin: Partial<MarginView>;
  market_risks: string[];
  strengths: string[];
  weaknesses: string[];
  missing_evidence: string[];
  operator_actions: string[];
  recommended_next_step: string;
}

export interface ProductClusterView {
  cluster_id: string;
  name: string;
  member_ids: string[];
  representative_id: string;
  confidence: number;
  common_attributes: Record<string, unknown>;
  price_range: { min: number | null; max: number | null; median: number | null };
  supplier_diversity: number;
  competition_diversity: number;
}

export interface PortfolioMovementView {
  candidate_id: string;
  score_delta: number | null;
  confidence_delta: number | null;
  rank_delta: number | null;
  change_kind: "new" | "removed" | "improved" | "declined" | "unchanged";
}

export interface ResearchQualityView {
  evidence_coverage: number;
  supplier_coverage: number;
  competition_coverage: number;
  observed_pricing_coverage: number;
  market_confidence: number;
  research_completeness: number;
  unknown_ratio: number;
  research_freshness: number;
}

export interface ResearchPortfolioSummaryView {
  workspace_id: string | null;
  run_id: string;
  top_candidate_id: string | null;
  candidate_count: number;
  cluster_count: number;
  quality: ResearchQualityView | null;
  bucket_counts: Record<string, number>;
  clusters: ProductClusterView[];
  movements: PortfolioMovementView[];
  event_count: number;
}

export interface EventsReadiness {
  jsonl_path_configured: boolean;
  supabase_staging: { configured: boolean; missing_env?: string[]; read_only: boolean; server_side_only: boolean; write_gate_enabled?: boolean };
  read_only: boolean;
  mutated: boolean;
}

export interface Phase1Readiness {
  overall_status: "ready" | "partially_ready" | "blocked" | "not_configured" | "fixture_only" | "live_observed" | "degraded" | "unknown";
  overall_score: number;
  blocking_gates: string[];
  advisory_warnings: string[];
  next_best_action: string;
  next_best_prompt_hint: string;
  supplier_readiness: { status: string; observed_field_count: number; coverage: number; price_observed: boolean; inventory_observed: boolean; shipping_observed: boolean };
  competition_readiness: { status: string; observed_offer_count: number; pricing_coverage: number };
  commerce_run_readiness: { status: string; run_quality: string; overall_confidence: number; evidence_completeness: number; assumption_percentage: number | null };
  credential_readiness: { status: string; provider: string; credentials_present: boolean; live_flag_enabled: boolean };
  validation_pack_readiness: { status: string; report_present: boolean; live_probe_status: string };
  safety_readiness: { status: string; read_only: boolean; no_mutation_authority: boolean };
  forbidden_next_phases: string[];
  read_only: boolean;
  mutated: boolean;
  network_calls: boolean;
}
export interface BenchmarkMatrixView { top_candidate_id: string | null; next_best_action: string; evidence_mode: string; warnings: string[]; candidates: Array<{ candidate: { candidate_id: string; title: string }; evidence_completeness: number; risk_level: string; commercial_decision: string; next_best_action: string; supplier_evidence: { score: number }; competition_evidence: { score: number }; economics: { margin_quality: string; assumption_ratio: number }; validation_priority: { priority: string; target: string } }>; read_only: boolean; mutated: boolean; network_calls: boolean; }
export interface PublicMarketBenchmarkView { evidence_mode: string; candidates_tested: number; competitor_pages_attempted: number; competitor_offers_observed: number; pricing_coverage: number; top_candidate_from_public_market: string | null; public_evidence_confidence: number; remaining_supplier_blocker: string; next_best_action: string; warnings: string[]; read_only: boolean; mutated: boolean; }

export interface PublicCommerceRunRequest {
  query: string;
  workspace_id?: string;
  max_signals: number;
  max_candidates: number;
  allow_public_network: boolean;
  include_shopify_fixture_context: boolean;
  source: "google_news_rss";
  event_target: "none" | "jsonl" | "supabase_staging" | "both";
  operator_note?: string;
  attempt_supplier_evidence?: boolean;
  supplier_candidate_urls?: string[];
  use_opportunity_ranking?: boolean;
  attempt_competition_evidence?: boolean;
  competitor_urls?: string[];
}

export interface PublicCommerceRunReport {
  status: string;
  public_source_status?: string;
  signal_count?: number;
  candidate_count?: number;
  selected_candidate?: string | null;
  event_count?: number;
  event_type_counts?: Record<string, number>;
  write_targets?: string[];
  warnings?: string[];
  blockers?: string[];
  read_only?: boolean;
  advisory?: boolean;
  mutated?: boolean;
  supplier_evidence_attempted?: boolean;
  opportunity_ranking_used?: boolean;
  competition_evidence_attempted?: boolean;
}

function queryString(params: EventQueryParams = {}): string {
  const query = new URLSearchParams();
  const allowed: Array<keyof EventQueryParams> = ["workspace_id", "event_type", "aggregate_type", "aggregate_id", "correlation_id", "source", "limit", "offset"];
  for (const key of allowed) {
    const value = params[key];
    if (value !== undefined && value !== "") query.set(key, String(value));
  }
  return query.toString() ? `?${query}` : "";
}

async function get<T>(path: string, params?: EventQueryParams, signal?: AbortSignal): Promise<T> {
  const response = await apiFetch(`${path}${queryString(params)}`, { method: "GET", signal });
  if (!response.ok) {
    throw new ApiRequestError(response.status, path, `Unable to load operator events (${describeStatus(response.status)}).`);
  }
  return response.json() as Promise<T>;
}

async function post<T>(path: string, body: unknown, signal?: AbortSignal): Promise<T> {
  const response = await apiFetch(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    signal,
  });
  if (!response.ok) {
    throw new ApiRequestError(response.status, path, `Unable to run public Commerce MVP test (${describeStatus(response.status)}).`);
  }
  return response.json() as Promise<T>;
}

export const fetchEventTimeline = (params: EventQueryParams, signal?: AbortSignal) => get<EventTimeline>("/api/events/timeline", params, signal);
export const fetchEvents = (params: EventQueryParams, signal?: AbortSignal) => get<{ timeline: EventTimeline }>("/api/events", params, signal);
export const fetchCommerceRuns = (params: EventQueryParams, signal?: AbortSignal) => get<{ runs: CommerceRunSummary[]; read_only: boolean }>("/api/events/commerce-runs", params, signal);
export const fetchShopifyImports = (params: EventQueryParams, signal?: AbortSignal) => get<{ imports: ShopifyImportSummary[]; read_only: boolean }>("/api/events/shopify-imports", params, signal);
export const fetchEventsReadiness = (signal?: AbortSignal) => get<EventsReadiness>("/api/events/readiness", undefined, signal);
export const fetchPhase1Readiness = (signal?: AbortSignal) => get<Phase1Readiness>("/api/phase1/readiness", undefined, signal);
export const fetchBenchmarkMatrix = (signal?: AbortSignal) => get<BenchmarkMatrixView>("/api/phase1/benchmark-matrix", undefined, signal);
export const fetchPublicMarketBenchmark = (signal?: AbortSignal) => get<PublicMarketBenchmarkView>("/api/phase1/public-market-benchmark", undefined, signal);
export const fetchSupplierEvidenceEvents = (params: EventQueryParams, signal?: AbortSignal) => get<{ events: EventRecordView[]; read_only: boolean }>("/api/events/supplier-evidence", params, signal);
export const fetchOpportunityRankings = (params: EventQueryParams, signal?: AbortSignal) => get<{ rankings: OpportunityRankingSummary[]; read_only: boolean }>("/api/events/opportunity-rankings", params, signal);
export const fetchCompetitionSummaries = (params: EventQueryParams, signal?: AbortSignal) => get<{ summaries: CompetitionSummaryView[]; read_only: boolean }>("/api/events/competition-summaries", params, signal);
export const fetchResearchPortfolios = (params: EventQueryParams, signal?: AbortSignal) => get<{ portfolios: ResearchPortfolioSummaryView[]; read_only: boolean }>("/api/events/research-portfolio", params, signal);
export const runPublicCommerceMvp = (request: PublicCommerceRunRequest, signal?: AbortSignal) => post<PublicCommerceRunReport>("/api/commerce-mvp/public-run", request, signal);
