/**
 * Same-origin client for the PROPOSED live consulting research report route.
 *
 * - Uses `resolveApiBaseUrl` / `joinApiPath` from `frontend/src/lib/apiBase.ts`.
 * - Never persists tokens or reports in browser web storage.
 * - Never sends a client-chosen workspace_id as authority.
 * - Credentials: `same-origin` for cookie sessions; optional Bearer from an
 *   injected per-request token reader (token not retained).
 * - Missing route → `unavailable`; 401 → `unauthorized`; 403 → `forbidden`.
 * - `fetch` is injectable for contract tests (not live validation).
 */

import { joinApiPath, resolveApiBaseUrl } from "../../../lib/apiBase.ts";
import { readAuthToken } from "../../../lib/authToken.ts";
import {
  LIVE_OPPORTUNITY_REVIEW_ENDPOINT,
  LIVE_PROPOSAL_DRAFT_ENDPOINT,
  LIVE_RESEARCH_REPORT_ENDPOINT,
  MAX_LIVE_RESEARCH_RESPONSE_CHARS,
  type ConsultingProposalDraftRequestV1,
  type LiveResearchReportRequestV1,
  type LiveResearchSession,
  type LiveResearchTransportKind,
  type StoredOpportunityReviewRequestV1,
} from "../contracts/liveResearchReport.ts";

export type LiveResearchFetchResult =
  | { kind: "ok"; status: number; payload: unknown }
  | { kind: Exclude<LiveResearchTransportKind, "ok" | "idle" | "loading">; reason: string; status?: number };

export const operatorResearchSession: LiveResearchSession = Object.freeze({
  getAccessToken: readAuthToken,
});

export interface LiveResearchFetchOptions {
  request: LiveResearchReportRequestV1;
  session?: LiveResearchSession | null;
  fetchImpl?: typeof fetch;
  baseUrl?: string;
  endpoint?: string;
  signal?: AbortSignal;
  /**
   * When true (default), skip the network if no session signal is present.
   * Production mounts have no AuthProvider today → auth_required.
   */
  requireSession?: boolean;
}

const ABSENT_STATUSES = new Set([404, 405, 501]);
const VALID_WORKSPACE_SELECTOR = /^[A-Za-z0-9._:-]{1,128}$/;
const VISIBLE_ASCII_TOKEN = /^[\x21-\x7e]+$/;

function hasForbiddenWorkspaceKey(value: unknown, depth = 0): boolean {
  if (depth > 8) return true;
  if (!value || typeof value !== "object") return false;
  if (Array.isArray(value)) return value.some((item) => hasForbiddenWorkspaceKey(item, depth + 1));
  const record = value as Record<string, unknown>;
  for (const [key, entry] of Object.entries(record)) {
    if ((key === "workspace_id" || key === "workspaceId") && entry !== undefined) return true;
    if (entry && typeof entry === "object" && hasForbiddenWorkspaceKey(entry, depth + 1)) return true;
  }
  return false;
}

async function readValidatedToken(
  session: LiveResearchSession | null | undefined,
): Promise<{ ok: true; token: string | null } | { ok: false; reason: string }> {
  if (!session?.getAccessToken) return { ok: true, token: null };
  let raw: string | null = null;
  try {
    raw = await session.getAccessToken();
  } catch {
    return { ok: false, reason: "token_reader_failed" };
  }
  if (typeof raw !== "string") return { ok: false, reason: "token_missing" };
  const trimmed = raw.trim();
  if (!trimmed || !VISIBLE_ASCII_TOKEN.test(trimmed)) return { ok: false, reason: "token_invalid" };
  return { ok: true, token: trimmed };
}

async function isWorkspaceSelectionRequired(response: Response): Promise<boolean> {
  try {
    const bodyText = await response.text();
    if (bodyText.length > 4096) return false;
    const parsed = JSON.parse(bodyText) as { detail?: unknown };
    if (parsed?.detail === "workspace_selection_required") return true;
    if (parsed?.detail && typeof parsed.detail === "object") {
      return (parsed.detail as { code?: unknown }).code === "workspace_selection_required";
    }
  } catch {
    // Non-JSON 400 falls through to generic http_400.
  }
  return false;
}

export function buildLiveResearchReportUrl(
  options: Pick<LiveResearchFetchOptions, "baseUrl" | "endpoint"> = {},
): string {
  const base = options.baseUrl ?? resolveApiBaseUrl();
  return joinApiPath(base, options.endpoint ?? LIVE_RESEARCH_REPORT_ENDPOINT);
}

function sessionPresent(session: LiveResearchSession | null | undefined): boolean {
  if (!session) return false;
  if (session.hasCookieSession === true) return true;
  if (typeof session.getAccessToken === "function") return true;
  return false;
}

export async function fetchLiveResearchReport(
  options: LiveResearchFetchOptions,
): Promise<LiveResearchFetchResult> {
  const requireSession = options.requireSession !== false;
  if (requireSession && !sessionPresent(options.session)) {
    return { kind: "auth_required", reason: "session_provider_unavailable" };
  }

  if (!options.request.query?.trim()) {
    return { kind: "error", reason: "query_required" };
  }

  // Reject accidental client workspace authority fields if a caller stuffed them
  // onto the request object beyond the typed shape.
  const rawRequest = options.request as LiveResearchReportRequestV1 & {
    workspace_id?: unknown;
    workspaceId?: unknown;
  };
  if (rawRequest.workspace_id != null || rawRequest.workspaceId != null) {
    return { kind: "error", reason: "client_workspace_authority_rejected" };
  }

  const fetchImpl = options.fetchImpl ?? (typeof fetch === "function" ? fetch : undefined);
  if (!fetchImpl) return { kind: "unavailable", reason: "fetch_unavailable" };

  const headers: Record<string, string> = {
    Accept: "application/json",
    "Content-Type": "application/json",
  };

  if (options.session?.getAccessToken) {
    const tokenResult = await readValidatedToken(options.session);
    if (!tokenResult.ok) return { kind: "auth_required", reason: tokenResult.reason };
    headers.Authorization = `Bearer ${tokenResult.token}`;
  }

  if (options.signal?.aborted) return { kind: "error", reason: "request_aborted" };
  let response: Response;
  try {
    response = await fetchImpl(buildLiveResearchReportUrl(options), {
      method: "POST",
      headers,
      credentials: "same-origin",
      mode: "same-origin",
      redirect: "error",
      body: JSON.stringify(options.request),
      signal: options.signal,
    });
  } catch (error) {
    const aborted = error instanceof Error && error.name === "AbortError";
    return { kind: "error", reason: aborted ? "request_aborted" : "network_error" };
  }

  if (response.status === 401) return { kind: "unauthorized", reason: "http_401", status: 401 };
  if (response.status === 403) return { kind: "forbidden", reason: "http_403", status: 403 };
  if (response.status === 404) {
    try {
      const bodyText = await response.text();
      if (bodyText.length <= 4096) {
        const parsed = JSON.parse(bodyText) as { detail?: unknown };
        if (parsed?.detail === "report_unavailable" || parsed?.detail === "review_unavailable") {
          return { kind: "unavailable", reason: "no_stored_evidence", status: 404 };
        }
      }
    } catch {
      // Non-JSON or empty 404 falls through to endpoint_not_available.
    }
    return { kind: "unavailable", reason: "endpoint_not_available", status: 404 };
  }
  if (ABSENT_STATUSES.has(response.status)) {
    return { kind: "unavailable", reason: "endpoint_not_available", status: response.status };
  }
  if (response.status === 503) {
    return { kind: "unavailable", reason: "identity_or_service_unavailable", status: 503 };
  }
  if (!response.ok) return { kind: "error", reason: `http_${response.status}`, status: response.status };

  let text: string;
  try {
    text = await response.text();
  } catch {
    return { kind: "error", reason: "network_error", status: response.status };
  }
  if (text.length > MAX_LIVE_RESEARCH_RESPONSE_CHARS) {
    return { kind: "error", reason: "payload_too_large", status: response.status };
  }

  try {
    return { kind: "ok", status: response.status, payload: JSON.parse(text) as unknown };
  } catch {
    return { kind: "error", reason: "malformed_json", status: response.status };
  }
}

async function postConsultingJson(options: {
  endpoint: string;
  body: Record<string, unknown>;
  session?: LiveResearchSession | null;
  fetchImpl?: typeof fetch;
  baseUrl?: string;
  signal?: AbortSignal;
  clientWorkspaceHeader?: string | null;
}): Promise<LiveResearchFetchResult> {
  if (!sessionPresent(options.session)) {
    return { kind: "auth_required", reason: "session_provider_unavailable" };
  }
  if (hasForbiddenWorkspaceKey(options.body)) {
    return { kind: "error", reason: "client_workspace_authority_rejected" };
  }
  const fetchImpl = options.fetchImpl ?? (typeof fetch === "function" ? fetch : undefined);
  if (!fetchImpl) return { kind: "unavailable", reason: "fetch_unavailable" };

  const headers: Record<string, string> = {
    Accept: "application/json",
    "Content-Type": "application/json",
  };
  const selector = options.clientWorkspaceHeader?.trim() ?? "";
  if (selector) {
    if (!VALID_WORKSPACE_SELECTOR.test(selector)) {
      return { kind: "error", reason: "invalid_client_selector" };
    }
    headers["X-MarketOS-Workspace"] = selector;
  }
  if (options.session?.getAccessToken) {
    const tokenResult = await readValidatedToken(options.session);
    if (!tokenResult.ok) return { kind: "auth_required", reason: tokenResult.reason };
    headers.Authorization = `Bearer ${tokenResult.token}`;
  }
  if (options.signal?.aborted) return { kind: "error", reason: "request_aborted" };

  let response: Response;
  try {
    response = await fetchImpl(joinApiPath(options.baseUrl ?? resolveApiBaseUrl(), options.endpoint), {
      method: "POST",
      headers,
      credentials: "same-origin",
      mode: "same-origin",
      redirect: "error",
      body: JSON.stringify(options.body),
      signal: options.signal,
    });
  } catch (error) {
    const aborted = error instanceof Error && error.name === "AbortError";
    return { kind: "error", reason: aborted ? "request_aborted" : "network_error" };
  }
  if (response.status === 400 && await isWorkspaceSelectionRequired(response)) {
    return { kind: "error", reason: "workspace_selection_required", status: 400 };
  }
  if (response.status === 401) return { kind: "unauthorized", reason: "http_401", status: 401 };
  if (response.status === 403) return { kind: "forbidden", reason: "http_403", status: 403 };
  if (response.status === 404) {
    try {
      const bodyText = await response.text();
      if (bodyText.length <= 4096) {
        const parsed = JSON.parse(bodyText) as { detail?: unknown };
        if (parsed?.detail === "review_unavailable" || parsed?.detail === "report_unavailable") {
          return { kind: "unavailable", reason: "no_stored_evidence", status: 404 };
        }
      }
    } catch {
      // Fall through to endpoint_not_available.
    }
    return { kind: "unavailable", reason: "endpoint_not_available", status: 404 };
  }
  if (response.status === 503) {
    return { kind: "unavailable", reason: "identity_or_service_unavailable", status: 503 };
  }
  if (!response.ok) return { kind: "error", reason: `http_${response.status}`, status: response.status };

  let text: string;
  try {
    text = await response.text();
  } catch {
    return { kind: "error", reason: "network_error", status: response.status };
  }
  if (text.length > MAX_LIVE_RESEARCH_RESPONSE_CHARS) {
    return { kind: "error", reason: "payload_too_large", status: response.status };
  }
  try {
    return { kind: "ok", status: response.status, payload: JSON.parse(text) as unknown };
  } catch {
    return { kind: "error", reason: "malformed_json", status: response.status };
  }
}

export async function fetchLiveOpportunityReview(options: {
  request: StoredOpportunityReviewRequestV1;
  session?: LiveResearchSession | null;
  fetchImpl?: typeof fetch;
  baseUrl?: string;
  signal?: AbortSignal;
}): Promise<LiveResearchFetchResult> {
  if (!options.request.query?.trim()) {
    return { kind: "error", reason: "query_required" };
  }
  return postConsultingJson({
    endpoint: LIVE_OPPORTUNITY_REVIEW_ENDPOINT,
    body: { ...options.request } as Record<string, unknown>,
    session: options.session,
    fetchImpl: options.fetchImpl,
    baseUrl: options.baseUrl,
    signal: options.signal,
  });
}

export async function fetchLiveProposalDraft(options: {
  request: ConsultingProposalDraftRequestV1;
  session?: LiveResearchSession | null;
  fetchImpl?: typeof fetch;
  baseUrl?: string;
  signal?: AbortSignal;
  clientWorkspaceHeader?: string | null;
}): Promise<LiveResearchFetchResult> {
  if (!options.request.client_objective?.trim()) {
    return { kind: "error", reason: "client_objective_required" };
  }
  return postConsultingJson({
    endpoint: LIVE_PROPOSAL_DRAFT_ENDPOINT,
    body: { ...options.request } as Record<string, unknown>,
    session: options.session,
    fetchImpl: options.fetchImpl,
    baseUrl: options.baseUrl,
    signal: options.signal,
    clientWorkspaceHeader: options.clientWorkspaceHeader,
  });
}
