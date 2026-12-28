import { useEffect, useId, useRef, useState, type FormEvent } from "react";
import { onAuthTokenProviderChange, readAuthToken } from "../../lib/authToken.ts";
import { ConsultingResearchSurface } from "./components/ConsultingResearchSurface.tsx";
import {
  buildLiveResearchRequest,
  buildProposalDraftRequest,
  CONSULTING_OFFERS,
  LIVE_OPPORTUNITY_REVIEW_ENDPOINT,
  LIVE_OPPORTUNITY_REVIEW_REQUEST_VERSION,
  LIVE_PROPOSAL_DRAFT_ENDPOINT,
  LIVE_RESEARCH_REPORT_ENDPOINT,
  liveResearchBoundaryCopy,
  type LiveResearchSession,
  type LiveResearchSourceObservation,
  type LiveResearchTransportKind,
} from "./contracts/liveResearchReport.ts";
import { buildSurfaceFixture } from "./fixtures/surfaceFixture.ts";
import {
  adaptLiveResearchResponse,
  unwrapLiveResearchEnvelope,
} from "./lib/adaptLiveResearchResponse.ts";
import {
  fetchLiveOpportunityReview,
  fetchLiveProposalDraft,
  fetchLiveResearchReport,
  operatorResearchSession,
} from "./lib/liveResearchReportApi.ts";
import {
  loadLocalResearchReportFile,
  localReportRejectionMessage,
} from "./lib/loadLocalResearchReport.ts";

const RESPONSE_SECRET = /sk-live-|sk-test-|ghp_|github_pat_|AKIA[0-9A-Z]{16}|xoxb-|AIza[0-9A-Za-z_-]{35}|-----begin|bearer\s+[a-z0-9._-]{10,}|eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}/i;
const RESPONSE_LEAK_KEY = /(cross[ _-]?client|internal[ _-]?prompt|internal[ _-]?formula|raw[ _-]?payload|api[ _-]?key)/i;

function hasUnsafeResponseContent(value: unknown, depth = 0): boolean {
  if (depth > 16) return true;
  if (typeof value === "string") return RESPONSE_SECRET.test(value) || RESPONSE_LEAK_KEY.test(value);
  if (Array.isArray(value)) return value.some((item) => hasUnsafeResponseContent(item, depth + 1));
  if (!value || typeof value !== "object") return false;
  return Object.entries(value as Record<string, unknown>).some(
    ([key, item]) => RESPONSE_LEAK_KEY.test(key) || hasUnsafeResponseContent(item, depth + 1),
  );
}

export type OperatorSurfaceMode = "live" | "demo";

export interface ConsultingResearchSurfacePageProps {
  /**
   * Omission uses the shared operator token reader. Explicit null stays signed out.
   */
  session?: LiveResearchSession | null;
  /** Injectable fetch for contract tests only. */
  fetchImpl?: typeof fetch;
  /** Test-only base URL override. */
  apiBaseUrl?: string;
}

/**
 * Mountable operator page at `/operator/consulting-research`.
 *
 * Operational path: authenticated same-origin live research (contract handoff).
 * Demo/fixture path: explicit opt-in only — never a silent fallback for live failures.
 */
export function ConsultingResearchSurfacePage(props: ConsultingResearchSurfacePageProps = {}) {
  const [epoch, setEpoch] = useState(0);
  useEffect(() => onAuthTokenProviderChange(() => setEpoch(previous => previous + 1)), []);
  // Drop all workspace-local state, including the form and demo, on session change.
  return <ResearchSessionPage key={epoch} {...props} />;
}

function ResearchSessionPage(props: ConsultingResearchSurfacePageProps) {
  const pending = useRef<AbortController | null>(null);
  const opportunityPending = useRef<AbortController | null>(null);
  const proposalPending = useRef<AbortController | null>(null);
  useEffect(() => () => {
    pending.current?.abort();
    opportunityPending.current?.abort();
    proposalPending.current?.abort();
  }, []);
  const inputId = useId();
  const demoToggleId = useId();
  const [mode, setMode] = useState<OperatorSurfaceMode>("live");

  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [geography, setGeography] = useState("");
  const [language, setLanguage] = useState("");
  const [buyerContext, setBuyerContext] = useState("");

  const [liveKind, setLiveKind] = useState<LiveResearchTransportKind>("auth_required");
  const [liveReason, setLiveReason] = useState<string | null>("session_provider_unavailable");
  const [liveSources, setLiveSources] = useState<LiveResearchSourceObservation[]>([]);
  const [liveEvidenceLabel, setLiveEvidenceLabel] = useState<string | null>(null);

  const [reviewState, setReviewState] = useState<{ loading: boolean; error: string | null; data: unknown | null }>({ loading: false, error: null, data: null });
  const [proposalObjective, setProposalObjective] = useState("");
  const [proposalScope, setProposalScope] = useState("");
  const [proposalCurrency, setProposalCurrency] = useState("USD");
  const [proposalClientId, setProposalClientId] = useState("");
  const [proposalGeography, setProposalGeography] = useState("");
  const [proposalLanguage, setProposalLanguage] = useState("");
  const [proposalOfferIds, setProposalOfferIds] = useState<string[]>([]);
  const [clientMembershipSelector, setClientMembershipSelector] = useState("");
  const [proposalState, setProposalState] = useState<{ loading: boolean; error: string | null; data: unknown | null }>({ loading: false, error: null, data: null });

  const [packet, setPacket] = useState<unknown | null>(null);
  const [loading, setLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [sourceLabel, setSourceLabel] = useState("no packet loaded — awaiting authenticated live report");
  const [demoEnabled, setDemoEnabled] = useState(false);

  // Reflect an already-mounted in-memory bearer session on initial render instead of showing a stale warning.
  useEffect(() => {
    let active = true;
    const session = props.session === undefined ? operatorResearchSession : props.session;
    if (!session) return undefined;
    if (session.hasCookieSession) {
      setLiveKind((current) => (current === "auth_required" ? "idle" : current));
      setLiveReason((current) => (current === "session_provider_unavailable" ? null : current));
      return undefined;
    }
    const reader = session.getAccessToken ?? readAuthToken;
    void reader().then((token) => {
      if (!active || !token) return;
      setLiveKind((current) => (current === "auth_required" ? "idle" : current));
      setLiveReason((current) => (current === "session_provider_unavailable" ? null : current));
    }).catch(() => {});
    return () => { active = false; };
  }, [props.session]);

  const boundary = liveResearchBoundaryCopy(liveKind, liveReason, LIVE_RESEARCH_REPORT_ENDPOINT);

  function clearProposal() {
    proposalPending.current?.abort();
    setProposalState({ loading: false, error: null, data: null });
  }

  /** The review and the draft describe one subject, so neither may outlive a change to it. */
  function changeSubject(set: (value: string) => void, value: string) {
    set(value);
    opportunityPending.current?.abort();
    setReviewState({ loading: false, error: null, data: null });
    clearProposal();
  }

  /** A draft belongs to one client, so it goes when the client changes. */
  function changeClient(set: (value: string) => void, value: string) {
    set(value);
    clearProposal();
  }

  async function onOpportunityReview() {
    if (!query.trim()) {
      setReviewState({ loading: false, error: "Enter a candidate / product query first.", data: null });
      return;
    }
    opportunityPending.current?.abort();
    const controller = new AbortController();
    opportunityPending.current = controller;
    setReviewState({ loading: true, error: null, data: null });
    const result = await fetchLiveOpportunityReview({
      request: {
        request_version: LIVE_OPPORTUNITY_REVIEW_REQUEST_VERSION,
        query: query.trim(),
        category: category.trim() || null,
        geography: geography.trim() || null,
        language: language.trim() || null,
        buyer_context: buyerContext.trim() || null,
      },
      session: props.session === undefined ? operatorResearchSession : props.session,
      fetchImpl: props.fetchImpl,
      baseUrl: props.apiBaseUrl,
      signal: controller.signal,
    });
    if (controller.signal.aborted) return;
    if (result.kind !== "ok") {
      setReviewState({
        loading: false,
        error: `${result.kind}: ${liveResearchBoundaryCopy(result.kind, result.reason, LIVE_OPPORTUNITY_REVIEW_ENDPOINT).body}`,
        data: null,
      });
      return;
    }
    if (hasUnsafeResponseContent(result.payload)) {
      setReviewState({ loading: false, error: "Response rejected by client-side secret/leak screen. Payload not shown.", data: null });
      return;
    }
    setReviewState({ loading: false, error: null, data: result.payload });
  }

  async function onProposalDraftSubmit(event: FormEvent) {
    event.preventDefault();
    proposalPending.current?.abort();
    const built = buildProposalDraftRequest({
      clientId: proposalClientId,
      objective: proposalObjective,
      geography: proposalGeography,
      language: proposalLanguage,
      scope: proposalScope,
      offerIds: proposalOfferIds,
      currency: proposalCurrency,
      research: query.trim()
        ? {
          query: query.trim(),
          category: category.trim() || null,
          geography: geography.trim() || null,
          language: language.trim() || null,
          buyer_context: buyerContext.trim() || null,
        }
        : null,
    });
    const refusal = !clientMembershipSelector.trim()
      ? "Enter the client workspace (X-MarketOS-Workspace)."
      : built.ok ? null : built.message;
    if (!built.ok || refusal) {
      setProposalState({ loading: false, error: refusal, data: null });
      return;
    }
    const controller = new AbortController();
    proposalPending.current = controller;
    setProposalState({ loading: true, error: null, data: null });
    const result = await fetchLiveProposalDraft({
      request: built.request,
      clientWorkspaceHeader: clientMembershipSelector.trim(),
      session: props.session === undefined ? operatorResearchSession : props.session,
      fetchImpl: props.fetchImpl,
      baseUrl: props.apiBaseUrl,
      signal: controller.signal,
    });
    if (controller.signal.aborted) return;
    if (result.kind !== "ok") {
      setProposalState({
        loading: false,
        error: `${result.kind}: ${liveResearchBoundaryCopy(result.kind, result.reason, LIVE_PROPOSAL_DRAFT_ENDPOINT).body}`,
        data: null,
      });
      return;
    }
    if (hasUnsafeResponseContent(result.payload)) {
      setProposalState({ loading: false, error: "Response rejected by client-side secret/leak screen. Payload not shown.", data: null });
      return;
    }
    setProposalState({ loading: false, error: null, data: result.payload });
  }

  function resetLiveOperational() {
    pending.current?.abort();
    opportunityPending.current?.abort();
    proposalPending.current?.abort();
    setLiveKind("auth_required");
    setLiveReason("session_provider_unavailable");
    setLiveSources([]);
    setLiveEvidenceLabel(null);
    setClientMembershipSelector("");
    setProposalClientId("");
    setReviewState({ loading: false, error: null, data: null });
    setProposalState({ loading: false, error: null, data: null });
    setPacket(null);
    setErrorMessage(null);
    setLoading(false);
    setSourceLabel("no packet loaded — awaiting authenticated live report");
  }

  async function onLiveSubmit(event: FormEvent) {
    event.preventDefault();
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setMode("live");
    setLoading(true);
    setErrorMessage(null);
    setLiveKind("loading");
    setLiveReason(null);
    setLiveSources([]);
    setLiveEvidenceLabel(null);
    // Deliberately do NOT load fixture on failure.
    setPacket(null);
    setSourceLabel("live request in flight — no fixture fallback");

    const request = buildLiveResearchRequest({
      query,
      category,
      geography,
      language,
      buyer_context: buyerContext,
    });

    try {
      const result = await fetchLiveResearchReport({
        request,
        session: props.session === undefined ? operatorResearchSession : props.session,
        signal: controller.signal,
        fetchImpl: props.fetchImpl,
        baseUrl: props.apiBaseUrl,
      });

      if (controller.signal.aborted) return;
      if (result.kind !== "ok") {
        setLiveKind(result.kind);
        setLiveReason(result.reason);
        setErrorMessage(liveResearchBoundaryCopy(result.kind, result.reason).body);
        setSourceLabel(`live transport · ${result.kind} · ${result.reason}`);
        return;
      }

      const adapted = adaptLiveResearchResponse(unwrapLiveResearchEnvelope(result.payload));
      if (!adapted.ok) {
        setLiveKind("error");
        setLiveReason(adapted.reason);
        setErrorMessage(liveResearchBoundaryCopy("error", adapted.reason).body);
        setSourceLabel(`live transport · rejected · ${adapted.reason}`);
        return;
      }

      setLiveKind("ok");
      setLiveReason(null);
      setLiveSources(adapted.sources);
      setLiveEvidenceLabel(adapted.evidenceLabel);
      setPacket(adapted.packet);
      setSourceLabel(`live transport packet · ${adapted.evidenceLabel} · not source verification · memory only`);
    } catch {
      if (controller.signal.aborted) return;
      setLiveKind("error");
      setLiveReason("unexpected_failure");
      setErrorMessage(liveResearchBoundaryCopy("error", "unexpected_failure").body);
      setSourceLabel("live transport · error · unexpected_failure");
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  async function onDemoFileChosen(fileList: FileList | null) {
    if (!demoEnabled || mode !== "demo") return;
    const file = fileList?.[0];
    if (!file) return;
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setLoading(true);
    setErrorMessage(null);
    try {
      const result = await loadLocalResearchReportFile(file);
      if (controller.signal.aborted) return;
      if (!result.ok) {
        setErrorMessage(localReportRejectionMessage(result.reason));
        return;
      }
      setPacket(result.packet);
      setSourceLabel(`Demo/fixture — not live evidence · ${result.source} · ${file.name}`);
    } catch {
      if (!controller.signal.aborted) setErrorMessage("Selected report could not be read. Payload not shown.");
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }

  function enterDemoMode() {
    pending.current?.abort();
    setLoading(false);
    setDemoEnabled(true);
    setMode("demo");
    setLiveKind("idle");
    setLiveReason(null);
    setLiveSources([]);
    setLiveEvidenceLabel(null);
    setPacket(buildSurfaceFixture());
    setErrorMessage(null);
    setSourceLabel("Demo/fixture — not live evidence · fixture demo packet");
  }

  function resetDemoFixture() {
    if (!demoEnabled || mode !== "demo") return;
    pending.current?.abort();
    setLoading(false);
    setPacket(buildSurfaceFixture());
    setErrorMessage(null);
    setSourceLabel("Demo/fixture — not live evidence · fixture demo packet");
  }

  function leaveDemoForLive() {
    setMode("live");
    setDemoEnabled(false);
    resetLiveOperational();
  }

  return (
    <div className="min-w-0 space-y-3 p-3 sm:p-4">
      <section
        aria-labelledby="consulting-research-live-heading"
        className="rounded border border-zinc-700 bg-zinc-950/40 p-3 text-sm text-zinc-200"
      >
        <h2 id="consulting-research-live-heading" className="text-base font-semibold text-zinc-100">
          Live research (authenticated)
        </h2>
        <p className="mt-1 text-zinc-400">
          Operational path uses the same-origin API client and a verified session.
          Workspace authority is resolved by the server — this form does not accept a
          workspace id. No provider credentials are collected in the browser.
        </p>
        <div
          role="status"
          aria-live="polite"
          className="mt-3 rounded border border-amber-700/60 bg-amber-950/30 p-3 text-amber-50"
        >
          <p className="font-medium">{boundary.title}</p>
          <p className="mt-1 text-sm text-amber-100/90">{boundary.body}</p>
          {liveReason ? (
            <p className="mt-1 text-xs text-amber-200/80">Transport reason: {liveReason}</p>
          ) : null}
        </div>

        <form className="mt-3 grid gap-2 sm:grid-cols-2" onSubmit={onLiveSubmit}>
          <label className="block sm:col-span-2">
            <span className="text-xs text-zinc-400">Candidate / product query</span>
            <input
              required
              value={query}
              onChange={(event) => changeSubject(setQuery, event.target.value)}
              className="mt-1 w-full rounded border border-zinc-600 bg-zinc-900 px-2 py-1.5 text-zinc-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-400"
              autoComplete="off"
            />
          </label>
          <label className="block">
            <span className="text-xs text-zinc-400">Category</span>
            <input
              value={category}
              onChange={(event) => changeSubject(setCategory, event.target.value)}
              className="mt-1 w-full rounded border border-zinc-600 bg-zinc-900 px-2 py-1.5 text-zinc-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-400"
              autoComplete="off"
            />
          </label>
          <label className="block">
            <span className="text-xs text-zinc-400">Geography</span>
            <input
              value={geography}
              onChange={(event) => changeSubject(setGeography, event.target.value)}
              className="mt-1 w-full rounded border border-zinc-600 bg-zinc-900 px-2 py-1.5 text-zinc-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-400"
              autoComplete="off"
            />
          </label>
          <label className="block">
            <span className="text-xs text-zinc-400">Language</span>
            <input
              value={language}
              onChange={(event) => changeSubject(setLanguage, event.target.value)}
              className="mt-1 w-full rounded border border-zinc-600 bg-zinc-900 px-2 py-1.5 text-zinc-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-400"
              autoComplete="off"
            />
          </label>
          <label className="block sm:col-span-2">
            <span className="text-xs text-zinc-400">Buyer context</span>
            <textarea
              value={buyerContext}
              onChange={(event) => changeSubject(setBuyerContext, event.target.value)}
              rows={2}
              className="mt-1 w-full rounded border border-zinc-600 bg-zinc-900 px-2 py-1.5 text-zinc-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-400"
            />
          </label>
          <div className="flex flex-wrap gap-2 sm:col-span-2">
            <button
              type="submit"
              className="rounded border border-[#4F46E5] bg-[#4F46E5] px-3 py-1.5 text-sm font-medium text-white hover:bg-[#4D44E3] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF]"
            >
              Request live report
            </button>
            <button
              type="button"
              onClick={() => void onOpportunityReview()}
              disabled={reviewState.loading}
              className="rounded border border-[#302F3E] bg-[#1F1F28] px-3 py-1.5 text-sm text-[#E4E1EE] hover:bg-[#2A2933] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF] disabled:opacity-50"
            >
              {reviewState.loading ? "Reviewing opportunity…" : "Review stored opportunity"}
            </button>
            <button
              type="button"
              className="rounded border border-zinc-600 px-3 py-1.5 text-sm text-zinc-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-400"
              onClick={() => {
                setMode("live");
                resetLiveOperational();
              }}
            >
              Reset live request
            </button>
          </div>
        </form>

        {(reviewState.error || reviewState.data) ? (
          <div className="mt-3 rounded border border-[#302F3E] bg-[#1B1B24] p-3 text-xs text-[#E4E1EE]" aria-label="Stored opportunity review result">
            <p className="font-semibold text-[#C3C0FF]">Stored opportunity &amp; economics review (server-computed, requires review)</p>
            {reviewState.error ? (
              <p role="alert" className="mt-1 text-[#FFB4AB]">{reviewState.error}</p>
            ) : (
              <pre className="mt-2 max-h-72 overflow-auto rounded bg-[#0E0D16] p-2 font-mono text-[11px] text-[#C7C4D8]">
                {JSON.stringify(reviewState.data, null, 2)}
              </pre>
            )}
          </div>
        ) : null}

        <form className="mt-4 space-y-2 rounded border border-[#302F3E] bg-[#1B1B24] p-3" onSubmit={onProposalDraftSubmit} aria-labelledby="proposal-draft-heading">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h3 id="proposal-draft-heading" className="text-sm font-semibold text-[#E4E1EE]">
              Client-safe proposal draft
            </h3>
            <span className="rounded border border-[#413F82] bg-[#413F82]/30 px-2 py-0.5 text-[11px] text-[#E2DFFF]">
              Draft only · human approval required
            </span>
          </div>
          <p className="text-xs text-[#C7C4D8]">
            Calls POST /api/consulting-research/proposal-draft using server-stored research gaps as open unknowns. Never approves, sends, or fabricates a draft on refusal.
          </p>
          <p className="text-xs text-[#C7C4D8]">
            Every field is required. Client geography and language describe the proposal; the research fields above only pick the stored evidence.
          </p>
          <div className="grid gap-2 sm:grid-cols-3">
            <label className="block">
              <span className="text-xs text-[#C7C4D8]">Client workspace (X-MarketOS-Workspace)</span>
              <input
                required
                maxLength={128}
                value={clientMembershipSelector}
                onChange={(event) => changeClient(setClientMembershipSelector, event.target.value)}
                placeholder="ws_client"
                autoComplete="off"
                className="mt-1 w-full rounded border border-[#302F3E] bg-[#0E0D16] px-2 py-1.5 text-sm text-[#E4E1EE] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF]"
              />
            </label>
            <label className="block">
              <span className="text-xs text-[#C7C4D8]">Client id</span>
              <input
                required
                maxLength={128}
                value={proposalClientId}
                onChange={(event) => changeClient(setProposalClientId, event.target.value)}
                placeholder="client-alpha"
                autoComplete="off"
                className="mt-1 w-full rounded border border-[#302F3E] bg-[#0E0D16] px-2 py-1.5 text-sm text-[#E4E1EE] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF]"
              />
            </label>
            <label className="block">
              <span className="text-xs text-[#C7C4D8]">Pricing currency</span>
              <input
                required
                maxLength={3}
                value={proposalCurrency}
                onChange={(event) => setProposalCurrency(event.target.value)}
                placeholder="USD"
                autoComplete="off"
                className="mt-1 w-full rounded border border-[#302F3E] bg-[#0E0D16] px-2 py-1.5 text-sm text-[#E4E1EE] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF]"
              />
            </label>
            <label className="block sm:col-span-3">
              <span className="text-xs text-[#C7C4D8]">Client objective</span>
              <input
                required
                maxLength={512}
                value={proposalObjective}
                onChange={(event) => setProposalObjective(event.target.value)}
                placeholder="Validate demand and landed-cost economics"
                autoComplete="off"
                className="mt-1 w-full rounded border border-[#302F3E] bg-[#0E0D16] px-2 py-1.5 text-sm text-[#E4E1EE] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF]"
              />
            </label>
            <label className="block">
              <span className="text-xs text-[#C7C4D8]">Client geography</span>
              <input
                required
                maxLength={512}
                value={proposalGeography}
                onChange={(event) => setProposalGeography(event.target.value)}
                placeholder="Mexico"
                autoComplete="off"
                className="mt-1 w-full rounded border border-[#302F3E] bg-[#0E0D16] px-2 py-1.5 text-sm text-[#E4E1EE] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF]"
              />
            </label>
            <label className="block">
              <span className="text-xs text-[#C7C4D8]">Proposal language</span>
              <input
                required
                maxLength={512}
                value={proposalLanguage}
                onChange={(event) => setProposalLanguage(event.target.value)}
                placeholder="es-MX"
                autoComplete="off"
                className="mt-1 w-full rounded border border-[#302F3E] bg-[#0E0D16] px-2 py-1.5 text-sm text-[#E4E1EE] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF]"
              />
            </label>
            <label className="block sm:col-span-3">
              <span className="text-xs text-[#C7C4D8]">Scope</span>
              <input
                required
                maxLength={512}
                value={proposalScope}
                onChange={(event) => setProposalScope(event.target.value)}
                placeholder="Phase 1 research &amp; unit-economics review"
                autoComplete="off"
                className="mt-1 w-full rounded border border-[#302F3E] bg-[#0E0D16] px-2 py-1.5 text-sm text-[#E4E1EE] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF]"
              />
            </label>
          </div>
          <fieldset className="text-sm text-[#E4E1EE]">
            <legend className="text-xs text-[#C7C4D8]">Offers (select at least one)</legend>
            <div className="mt-1 grid gap-1 sm:grid-cols-2">
              {CONSULTING_OFFERS.map((offer) => (
                <label key={offer.id} className="flex items-center gap-2">
                  <input
                    type="checkbox"
                    checked={proposalOfferIds.includes(offer.id)}
                    onChange={(event) => {
                      const { checked } = event.target;
                      setProposalOfferIds((current) => checked
                        ? [...current, offer.id]
                        : current.filter((id) => id !== offer.id));
                    }}
                  />
                  {offer.name}
                </label>
              ))}
            </div>
          </fieldset>
          <button
            type="submit"
            disabled={proposalState.loading}
            className="rounded border border-[#4F46E5] bg-[#4F46E5] px-3 py-1.5 text-sm font-medium text-white hover:bg-[#4D44E3] focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF] disabled:opacity-50"
          >
            {proposalState.loading ? "Drafting proposal…" : "Generate proposal draft"}
          </button>
          {proposalState.error ? (
            <p role="alert" className="text-xs text-[#FFB4AB]">{proposalState.error}</p>
          ) : null}
          {proposalState.data ? (
            <pre className="max-h-72 overflow-auto rounded bg-[#0E0D16] p-2 font-mono text-[11px] text-[#C7C4D8]">
              {JSON.stringify(proposalState.data, null, 2)}
            </pre>
          ) : null}
        </form>

        {liveSources.length > 0 ? (
          <div className="mt-3 overflow-x-auto" aria-label="Per-source live research status">
            <p className="mb-1 text-xs text-zinc-400">
              Per-source status{liveEvidenceLabel ? ` · evidence: ${liveEvidenceLabel}` : ""}
            </p>
            <table className="min-w-[32rem] text-left text-xs">
              <thead>
                <tr className="text-zinc-400">
                  <th scope="col">Source</th>
                  <th scope="col">Status</th>
                  <th scope="col">Observed at</th>
                  <th scope="col">Provenance</th>
                  <th scope="col">Detail</th>
                </tr>
              </thead>
              <tbody>
                {liveSources.map((source) => (
                  <tr key={source.source_id} className="border-t border-zinc-800">
                    <th scope="row" className="py-1 pr-2 font-medium text-zinc-200">{source.label}</th>
                    <td className="py-1 pr-2">{source.status}</td>
                    <td className="py-1 pr-2">{source.observed_at ?? "not reported"}</td>
                    <td className="py-1 pr-2">{source.provenance ?? "not reported"}</td>
                    <td className="py-1">{source.detail ?? "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        ) : null}
      </section>

      <section
        aria-labelledby="consulting-research-demo-heading"
        className="rounded border border-dashed border-zinc-600 bg-zinc-950/20 p-3 text-sm text-zinc-300"
      >
        <h2 id="consulting-research-demo-heading" className="text-base font-semibold text-zinc-100">
          Demo/fixture — not live evidence
        </h2>
        <p className="mt-1 text-xs text-amber-100/90" role="note">
          Deliberate development path only. Fixture, manual, and local JSON are never live
          validation or launch authority. Failed live requests never fall back here automatically.
        </p>
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <label htmlFor={demoToggleId} className="flex items-center gap-2 text-sm">
            <input
              id={demoToggleId}
              type="checkbox"
              checked={demoEnabled && mode === "demo"}
              onChange={(event) => {
                if (event.target.checked) enterDemoMode();
                else leaveDemoForLive();
              }}
            />
            Enable demo/fixture path
          </label>
          {mode === "demo" && demoEnabled ? (
            <>
              <label htmlFor={inputId} className="sr-only">
                Select local research report JSON file (demo only)
              </label>
              <input
                id={inputId}
                type="file"
                accept="application/json,.json"
                className="max-w-full text-sm file:mr-3 file:rounded file:border-0 file:bg-zinc-800 file:px-3 file:py-1.5 file:text-zinc-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-400"
                onChange={(event) => {
                  void onDemoFileChosen(event.target.files);
                  event.target.value = "";
                }}
              />
              <button
                type="button"
                className="rounded border border-zinc-600 px-3 py-1.5 text-sm text-zinc-100 focus-visible:outline focus-visible:outline-2 focus-visible:outline-indigo-400"
                onClick={resetDemoFixture}
              >
                Reset demo fixture
              </button>
            </>
          ) : null}
        </div>
      </section>

      <p className="text-xs text-zinc-500">Active source: {sourceLabel}</p>
      <p className="text-xs text-zinc-500">Operator mode: {mode === "demo" ? "Demo/fixture — not live evidence" : "Live (authenticated boundary)"}</p>

      {packet != null ? (
        <ConsultingResearchSurface
          packet={packet}
          loading={loading}
          errorMessage={errorMessage}
        />
      ) : (
        <section
          aria-labelledby="consulting-research-empty-heading"
          className="rounded border border-zinc-800 p-4 text-sm text-zinc-300"
        >
          <h2 id="consulting-research-empty-heading" className="text-base font-semibold text-zinc-100">
            No research packet loaded
          </h2>
          <p className="mt-1">
            {loading
              ? "Live request in progress…"
              : errorMessage ??
                "Authenticate and use a server-backed report, or deliberately enable the demo/fixture path. No approve, spend, publish, or launch controls are offered here."}
          </p>
        </section>
      )}
    </div>
  );
}
