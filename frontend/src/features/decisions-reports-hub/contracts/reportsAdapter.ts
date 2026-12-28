export interface ReadinessSummary {
  label: string;
  /** False when the report itself could not be read. */
  loaded: boolean;
  status: string;
  /** null when the server did not list its gates, which is not the same as none. */
  blockingCount: number | null;
  blockingGates: string[];
  advisoryWarnings: string[];
  nextAction: string;
  honestBlocked: boolean;
}

/** null means "not loaded"; `notLoaded` says why. It never means zero or empty. */
export interface DecisionsReportSnapshot {
  generatedAt: string;
  phase: string | null;
  phase1: ReadinessSummary;
  deployment: ReadinessSummary;
  predictionErrors: { idx: number; error: number; absError: number }[] | null;
  simulationScores: { name: string; score: number }[] | null;
  decisionCount: number | null;
  causalEdgeCount: number | null;
  banditSummary: string | null;
  notLoaded?: { source: string; reason: string }[];
}

export const NOT_LOADED = "not loaded";

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function toStringList(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value.map((item) => String(item ?? "").trim()).filter(Boolean);
}

export function normalizeReadiness(label: string, payload: unknown): ReadinessSummary {
  if (!isRecord(payload)) {
    return {
      label,
      loaded: false,
      status: "unavailable",
      blockingCount: null,
      blockingGates: [],
      advisoryWarnings: [],
      nextAction: NOT_LOADED,
      honestBlocked: true,
    };
  }
  const sentStatus = payload.overall_status ?? payload.status ?? payload.readiness_status;
  const rawStatus = typeof sentStatus === "string" && sentStatus.trim() ? sentStatus.toLowerCase() : "unknown";
  const sentGates = payload.blocking_gates ?? payload.blockers;
  const blockingGates = toStringList(sentGates);
  const blockingCount = Array.isArray(sentGates) ? blockingGates.length : null;
  const advisoryWarnings = toStringList(payload.advisory_warnings ?? payload.warnings);
  const nextAction = String(
    payload.next_best_action ?? payload.recommended_next_action ?? payload.next_action ?? "none given by the server",
  );
  // Only an explicit "ready" with an empty list of gates counts; anything else is unverified.
  const honestBlocked = rawStatus !== "ready" || blockingCount !== 0;

  return {
    label,
    loaded: true,
    status: rawStatus,
    blockingCount,
    blockingGates,
    advisoryWarnings,
    nextAction,
    honestBlocked,
  };
}

/** `/phase` nests the name: `{ phase: { phase: "EXPLORE", ... }, allocation }`. */
export function readPhaseName(payload: unknown): string {
  const phase = isRecord(payload) ? payload.phase : undefined;
  const name = isRecord(phase) ? phase.phase : phase;
  return typeof name === "string" && name ? name : "unknown";
}

export function describeGateCount(summary: ReadinessSummary): string {
  return summary.blockingCount === null ? (summary.loaded ? "not reported" : NOT_LOADED) : String(summary.blockingCount);
}

export function normalizePredictionErrors(payload: unknown): { idx: number; error: number; absError: number }[] {
  const rows = Array.isArray(payload)
    ? payload
    : isRecord(payload) && Array.isArray(payload.errors)
      ? payload.errors
      : isRecord(payload) && Array.isArray(payload.prediction_errors)
        ? payload.prediction_errors
        : [];
  const out: { idx: number; error: number; absError: number }[] = [];
  rows.slice(-40).forEach((row, idx) => {
    const val = isRecord(row)
      ? Number(row.error ?? row.residual ?? row.abs_error ?? NaN)
      : Number(row);
    if (Number.isFinite(val)) {
      out.push({ idx, error: val, absError: Math.abs(val) });
    }
  });
  return out;
}

export function normalizeSimulationScores(payload: unknown): { name: string; score: number }[] {
  const rows = Array.isArray(payload)
    ? payload
    : isRecord(payload) && Array.isArray(payload.scores)
      ? payload.scores
      : isRecord(payload) && Array.isArray(payload.simulation_scores)
        ? payload.simulation_scores
        : [];
  const out: { name: string; score: number }[] = [];
  rows.slice(0, 12).forEach((row, idx) => {
    if (!isRecord(row)) return;
    const score = Number(row.rank_score ?? row.score ?? row.expected_roas ?? row.predicted_score ?? NaN);
    if (Number.isFinite(score)) {
      out.push({ name: String(row.product ?? row.candidate ?? row.name ?? `cand-${idx + 1}`).slice(0, 20), score });
    }
  });
  return out;
}

function readinessSection(summary: ReadinessSummary): string[] {
  const list = (items: string[]) => (summary.loaded ? items.join(", ") || "none" : NOT_LOADED);
  return [
    `## ${summary.label}`,
    `- **Status:** \`${summary.status}\` (blocked/unverified: ${summary.honestBlocked})`,
    `- **Blocking Gates (${describeGateCount(summary)}):** ${summary.blockingCount === null ? describeGateCount(summary) : list(summary.blockingGates)}`,
    `- **Advisory Warnings:** ${list(summary.advisoryWarnings)}`,
    `- **Next Action:** ${summary.nextAction}`,
    "",
  ];
}

export function buildExecutiveReportMarkdown(snapshot: DecisionsReportSnapshot): string {
  const notLoaded = snapshot.notLoaded ?? [];
  const lines: string[] = [
    "# MarketOS Executive Decisions & Readiness Report",
    "",
    `- **Generated:** ${snapshot.generatedAt}`,
    `- **Phase:** ${snapshot.phase === null ? NOT_LOADED : `\`${snapshot.phase}\``}`,
    `- **Decisions Loaded:** ${snapshot.decisionCount ?? NOT_LOADED}`,
    `- **Causal Edges:** ${snapshot.causalEdgeCount ?? NOT_LOADED}`,
    `- **Bandit State:** ${snapshot.banditSummary ?? NOT_LOADED}`,
    "",
    ...(notLoaded.length > 0
      ? ["## Not Loaded", "", ...notLoaded.map(({ source, reason }) => `- **${source}:** ${reason}`), ""]
      : []),
    ...readinessSection(snapshot.phase1),
    ...readinessSection(snapshot.deployment),
    "_Read-only report snapshot. Blocked, fixture, or unverified statuses are preserved verbatim._",
    "",
  ];
  return lines.join("\n");
}
