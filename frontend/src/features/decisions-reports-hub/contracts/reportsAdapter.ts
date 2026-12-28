export interface ReadinessSummary {
  label: string;
  status: string;
  blockingCount: number;
  blockingGates: string[];
  advisoryWarnings: string[];
  nextAction: string;
  honestBlocked: boolean;
}

export interface DecisionsReportSnapshot {
  generatedAt: string;
  phase: string;
  phase1: ReadinessSummary;
  deployment: ReadinessSummary;
  predictionErrors: { idx: number; error: number; absError: number }[];
  simulationScores: { name: string; score: number }[];
  decisionCount: number;
  causalEdgeCount: number;
  banditSummary: string;
}

const NON_READY_MARKERS = new Set([
  "blocked",
  "fixture_only",
  "not_configured",
  "unavailable",
  "unknown",
  "incomplete",
  "missing",
  "degraded",
  "hold",
]);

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
      status: "unavailable",
      blockingCount: 0,
      blockingGates: [],
      advisoryWarnings: [],
      nextAction: "Connect backend readiness endpoint",
      honestBlocked: true,
    };
  }
  const rawStatus = String(
    payload.overall_status ?? payload.status ?? payload.readiness_status ?? "unknown",
  ).toLowerCase();
  const blockingGates = toStringList(payload.blocking_gates ?? payload.blockers);
  const advisoryWarnings = toStringList(payload.advisory_warnings ?? payload.warnings);
  const nextAction = String(
    payload.next_best_action ?? payload.next_action ?? "Review blocking gates before promotion",
  );
  const honestBlocked = blockingGates.length > 0 || NON_READY_MARKERS.has(rawStatus);

  return {
    label,
    status: rawStatus,
    blockingCount: blockingGates.length,
    blockingGates,
    advisoryWarnings,
    nextAction,
    honestBlocked,
  };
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
    const score = Number(row.score ?? row.expected_roas ?? row.predicted_score ?? NaN);
    if (Number.isFinite(score)) {
      out.push({ name: String(row.product ?? row.candidate ?? row.name ?? `cand-${idx + 1}`).slice(0, 20), score });
    }
  });
  return out;
}

export function buildExecutiveReportMarkdown(snapshot: DecisionsReportSnapshot): string {
  const lines: string[] = [
    "# MarketOS Executive Decisions & Readiness Report",
    "",
    `- **Generated:** ${snapshot.generatedAt}`,
    `- **Phase:** \`${snapshot.phase}\``,
    `- **Decisions Loaded:** ${snapshot.decisionCount}`,
    `- **Causal Edges:** ${snapshot.causalEdgeCount}`,
    `- **Bandit State:** ${snapshot.banditSummary}`,
    "",
    `## ${snapshot.phase1.label}`,
    `- **Status:** \`${snapshot.phase1.status}\` (blocked/unverified: ${snapshot.phase1.honestBlocked})`,
    `- **Blocking Gates (${snapshot.phase1.blockingCount}):** ${snapshot.phase1.blockingGates.join(", ") || "none"}`,
    `- **Advisory Warnings:** ${snapshot.phase1.advisoryWarnings.join(", ") || "none"}`,
    `- **Next Action:** ${snapshot.phase1.nextAction}`,
    "",
    `## ${snapshot.deployment.label}`,
    `- **Status:** \`${snapshot.deployment.status}\` (blocked/unverified: ${snapshot.deployment.honestBlocked})`,
    `- **Blocking Gates (${snapshot.deployment.blockingCount}):** ${snapshot.deployment.blockingGates.join(", ") || "none"}`,
    `- **Next Action:** ${snapshot.deployment.nextAction}`,
    "",
    "_Read-only report snapshot. Blocked, fixture, or unverified statuses are preserved verbatim._",
    "",
  ];
  return lines.join("\n");
}
