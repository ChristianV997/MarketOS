/**
 * Typed handoff for an authenticated, workspace-scoped live Market Research
 * report. PROPOSED — no route on main serves this contract today.
 *
 * Backend dependency (exact):
 * 1. Mount a FastAPI route at `LIVE_RESEARCH_REPORT_ENDPOINT` that composes
 *    `services.market_research.build_market_research_report` (or returns an
 *    already-shaped `consulting-research-surface-v1` packet).
 * 2. Gate with `require_principal` / `resolve_workspace_access` from
 *    `backend/identity/http.py`. Workspace authority MUST come from the
 *    verified principal (optional `X-MarketOS-Workspace` membership selector
 *    only). Reject body/query `workspace_id` as client authority.
 * 3. Deploy identity wiring (`get_token_verifier`, `get_workspace_repository`);
 *    until then gated routes fail closed as 503.
 *
 * This frontend never stores bearer tokens, never treats query-string
 * workspace ids as authority, and never upgrades fixture/demo packets to live.
 */

import { RESEARCH_SURFACE_VERSION } from "./researchSurface.ts";
import { MARKET_RESEARCH_REPORT_VERSION } from "../lib/mapMarketResearchReport.ts";

/** Same-origin authenticated routes served by `api/routes/consulting_research.py`. */
export const LIVE_RESEARCH_REPORT_ENDPOINT = "/api/consulting-research/report" as const;
export const LIVE_OPPORTUNITY_REVIEW_ENDPOINT = "/api/consulting-research/opportunity" as const;
export const LIVE_PROPOSAL_DRAFT_ENDPOINT = "/api/consulting-research/proposal-draft" as const;

export const LIVE_RESEARCH_REQUEST_VERSION = "consulting-live-research-request-v1" as const;
export const LIVE_OPPORTUNITY_REVIEW_REQUEST_VERSION = "stored-opportunity-review-request-v1" as const;
export const LIVE_PROPOSAL_DRAFT_REQUEST_VERSION = "consulting-proposal-draft-request-v1" as const;

/** Bound the JSON body we are willing to parse from a live response. */
export const MAX_LIVE_RESEARCH_RESPONSE_CHARS = 512 * 1024;

export const LIVE_RESEARCH_REPORT_VERSIONS = [
  RESEARCH_SURFACE_VERSION,
  MARKET_RESEARCH_REPORT_VERSION,
] as const;

export type LiveResearchReportVersion = (typeof LIVE_RESEARCH_REPORT_VERSIONS)[number];

/**
 * Operator-facing request fields. Workspace is intentionally omitted: the
 * server must resolve it from the authenticated session.
 */
export interface LiveResearchReportRequestV1 {
  request_version: typeof LIVE_RESEARCH_REQUEST_VERSION;
  /** Product / candidate query string. */
  query: string;
  category?: string | null;
  geography?: string | null;
  language?: string | null;
  /** Free-text buyer context; never treated as credentials. */
  buyer_context?: string | null;
  candidate_id?: string | null;
}

/** Exact request contract accepted by `POST /api/consulting-research/opportunity`. */
export interface StoredOpportunityReviewRequestV1 {
  request_version: typeof LIVE_OPPORTUNITY_REVIEW_REQUEST_VERSION;
  query: string;
  candidate_id?: string | null;
  geography?: string | null;
  language?: string | null;
  category?: string | null;
  buyer_context?: string | null;
  economics?: Record<string, unknown>;
}

/** Stored research subject selectors accepted inside proposal-draft `research` (no `request_version`). */
export interface StoredResearchSubjectV1 {
  query: string;
  candidate_id?: string | null;
  geography?: string | null;
  language?: string | null;
  category?: string | null;
  buyer_context?: string | null;
  economics?: Record<string, unknown>;
}

/** Offer ids and names from `services/consulting_offers`; the server refuses any other id. */
export const CONSULTING_OFFERS = [
  { id: "diagnostic-audit", name: "Diagnostic Audit" },
  { id: "market-research-sprint", name: "Market-Research Sprint" },
  { id: "unit-service-economics", name: "Unit and Service Economics" },
  { id: "supplier-logistics-feasibility", name: "Supplier and Logistics Feasibility" },
  { id: "marketing-publicity-strategy", name: "Marketing and Publicity Strategy" },
  { id: "full-commercial-assessment", name: "Full Commercial Assessment" },
] as const;

export const PROPOSAL_CURRENCIES = ["CAD", "EUR", "GBP", "MXN", "USD"] as const;

const CLIENT_ID = /^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$/;

/**
 * Exact request contract accepted by `POST /api/consulting-research/proposal-draft`.
 * `geography` and `language` describe the client's proposal. The ones inside
 * `research` are exact-match filters on stored evidence, so the two can differ.
 */
export interface ConsultingProposalDraftRequestV1 {
  request_version: typeof LIVE_PROPOSAL_DRAFT_REQUEST_VERSION;
  client_id: string;
  client_objective: string;
  geography: string;
  language: string;
  scope: string;
  selected_offer_ids: string[];
  pricing_currency: string;
  offering_kind?: string;
  research?: StoredResearchSubjectV1 | null;
  economics?: Record<string, unknown>;
  missing_information?: string[];
  assumptions?: string[];
}

export type LiveResearchTransportKind =
  | "idle"
  | "loading"
  | "auth_required"
  | "unauthorized"
  | "forbidden"
  | "unavailable"
  | "error"
  | "ok";

export type LiveResearchSourceStatus = "collected" | "missing" | "partial" | "stale" | "unavailable";

/** Normalized per-source row for the operational panel (display only). */
export interface LiveResearchSourceObservation {
  source_id: string;
  label: string;
  status: LiveResearchSourceStatus;
  observed_at: string | null;
  provenance: string | null;
  detail: string | null;
}

/**
 * Optional injected session. MarketOS has no production AuthProvider today;
 * when absent the surface stays `auth_required` and does not call the network.
 * Tokens are read per request by the host and must not be persisted here.
 */
export interface LiveResearchSession {
  /** Opaque access token for Authorization header, if the host uses Bearer. */
  getAccessToken?: () => Promise<string | null>;
  /** True when a same-origin cookie session is believed present. */
  hasCookieSession?: boolean;
}

export function buildLiveResearchRequest(input: {
  query: string;
  category?: string;
  geography?: string;
  language?: string;
  buyer_context?: string;
  candidate_id?: string;
}): LiveResearchReportRequestV1 {
  return {
    request_version: LIVE_RESEARCH_REQUEST_VERSION,
    query: input.query.trim(),
    category: input.category?.trim() || null,
    geography: input.geography?.trim() || null,
    language: input.language?.trim() || null,
    buyer_context: input.buyer_context?.trim() || null,
    candidate_id: input.candidate_id?.trim() || null,
  };
}

/** Builds the proposal request, or says which required field the server would refuse. */
export function buildProposalDraftRequest(input: {
  clientId: string;
  objective: string;
  geography: string;
  language: string;
  scope: string;
  offerIds: readonly string[];
  currency: string;
  research: StoredResearchSubjectV1 | null;
}): { ok: true; request: ConsultingProposalDraftRequestV1 } | { ok: false; message: string } {
  const clientId = input.clientId.trim();
  if (!CLIENT_ID.test(clientId)) {
    return { ok: false, message: "Enter a client id: letters, numbers, '.', '_' or '-', starting with a letter or number." };
  }
  const objective = input.objective.trim();
  if (!objective) return { ok: false, message: "Enter a client objective first." };
  const geography = input.geography.trim();
  if (!geography) return { ok: false, message: "Enter the client geography." };
  const language = input.language.trim();
  if (!language) return { ok: false, message: "Enter the proposal language." };
  const scope = input.scope.trim();
  if (!scope) return { ok: false, message: "Enter the proposal scope." };
  const currency = input.currency.trim().toUpperCase();
  if (!PROPOSAL_CURRENCIES.some((item) => item === currency)) {
    return { ok: false, message: `Pricing currency must be one of ${PROPOSAL_CURRENCIES.join(", ")}.` };
  }
  const offerIds = CONSULTING_OFFERS.map((offer) => offer.id).filter((id) => input.offerIds.includes(id));
  if (!offerIds.length) return { ok: false, message: "Select at least one offer." };
  return {
    ok: true,
    request: {
      request_version: LIVE_PROPOSAL_DRAFT_REQUEST_VERSION,
      client_id: clientId,
      client_objective: objective,
      geography,
      language,
      scope,
      selected_offer_ids: offerIds,
      pricing_currency: currency,
      research: input.research,
    },
  };
}

export function liveResearchBoundaryCopy(
  kind: LiveResearchTransportKind,
  reason?: string | null,
  endpointPath: string = LIVE_RESEARCH_REPORT_ENDPOINT,
): {
  title: string;
  body: string;
} {
  switch (kind) {
    case "auth_required":
      return {
        title: "Authentication required",
        body:
          reason === "session_provider_unavailable"
            ? "No verified session provider is mounted in this app. Live research stays blocked until an authenticated session and a gated report route exist. Demo/fixture packets are not live evidence."
            : "Sign in with a verified session to request live research. Demo/fixture packets are not live evidence.",
      };
    case "unauthorized":
      return {
        title: "Unauthorized",
        body: "The session was rejected (401). Live research was not loaded. Demo/fixture mode was not activated.",
      };
    case "forbidden":
      return {
        title: "Forbidden",
        body: "This session cannot access live research for the resolved workspace (403). Demo/fixture mode was not activated.",
      };
    case "unavailable":
      return {
        title: "Live research unavailable",
        body:
          reason === "no_stored_evidence"
            ? "The authenticated route responded (404), but no stored market evidence exists for this query in your workspace yet. Store research evidence first; demo/fixture packets are not substituted."
            : reason === "endpoint_not_available"
              ? `No authenticated route serves ${endpointPath} yet. Backend must expose a principal-gated Market Research route before this panel can show operational results.`
              : "Live research is unavailable. Demo/fixture packets are not substituted automatically.",
      };
    case "error":
      return {
        title: "Live research request failed",
        body:
          reason === "workspace_selection_required"
            ? "Select one of your client memberships in X-MarketOS-Workspace before requesting a proposal draft (HTTP 400)."
            : reason === "invalid_client_selector"
              ? "Client membership selector must be 1–128 characters using letters, numbers, '.', '_', ':', or '-'."
              : "The request failed safely. Payload contents are not shown. Demo/fixture mode was not activated.",
      };
    case "loading":
      return {
        title: "Requesting live research",
        body: "Waiting for the authenticated report response. No fixture fallback runs during this request.",
      };
    case "ok":
      return {
        title: "Live research response",
        body: "Server-backed packet for review only. Still draft; not launch authorization.",
      };
    case "idle":
    default:
      return {
        title: "Live research idle",
        body: "Submit a candidate query to request an authenticated report. Local JSON import is not the operational path.",
      };
  }
}
