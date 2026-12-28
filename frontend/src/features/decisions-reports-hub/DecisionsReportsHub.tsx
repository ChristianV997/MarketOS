import { useQuery } from "@tanstack/react-query";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { FileJson, FileText } from "lucide-react";
import {
  useBandit,
  useCapitalAllocation,
  useCausal,
  usePhase,
  usePredictionErrors,
  useSimulationScores,
} from "@/lib/api";
import { apiJson } from "@/lib/apiRequest";
import { cn } from "@/lib/utils";
import {
  buildExecutiveReportMarkdown,
  normalizePredictionErrors,
  normalizeReadiness,
  normalizeSimulationScores,
  type DecisionsReportSnapshot,
} from "./contracts/reportsAdapter.ts";

function downloadFile(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function DecisionsReportsHub() {
  const { data: phaseData } = usePhase();
  const { data: predErrData } = usePredictionErrors();
  const { data: simData } = useSimulationScores();
  const { data: causalData } = useCausal();
  const { data: banditData } = useBandit();
  const { data: allocData } = useCapitalAllocation();

  const { data: decisionsData } = useQuery<unknown>({
    queryKey: ["decisions_report"],
    queryFn: ({ signal }) => apiJson("/decisions", { signal }),
    refetchInterval: 15_000,
  });
  const { data: phase1Data } = useQuery<unknown>({
    queryKey: ["phase1_readiness_report"],
    queryFn: ({ signal }) => apiJson("/api/phase1/readiness", { signal }),
    refetchInterval: 30_000,
  });
  const { data: deployData } = useQuery<unknown>({
    queryKey: ["deployment_readiness_report"],
    queryFn: ({ signal }) => apiJson("/api/deployment/readiness", { signal }),
    refetchInterval: 30_000,
  });

  const phase1 = normalizeReadiness("Phase 1 Readiness", phase1Data);
  const deployment = normalizeReadiness("Deployment Readiness", deployData);
  const predictionErrors = normalizePredictionErrors(predErrData);
  const simulationScores = normalizeSimulationScores(simData);
  const decisions: Record<string, unknown>[] = Array.isArray(decisionsData)
    ? decisionsData
    : Array.isArray((decisionsData as { decisions?: unknown })?.decisions)
      ? ((decisionsData as { decisions: Record<string, unknown>[] }).decisions)
      : [];
  const causalEdges = Array.isArray(causalData)
    ? causalData
    : Array.isArray((causalData as { edges?: unknown })?.edges)
      ? ((causalData as { edges: unknown[] }).edges)
      : [];
  const phase = String((phaseData as { phase?: unknown })?.phase ?? "unknown");
  const banditSummary = banditData ? JSON.stringify(banditData).slice(0, 120) : "unavailable";

  const snapshot: DecisionsReportSnapshot = {
    generatedAt: new Date().toISOString(),
    phase,
    phase1,
    deployment,
    predictionErrors,
    simulationScores,
    decisionCount: decisions.length,
    causalEdgeCount: causalEdges.length,
    banditSummary,
  };

  return (
    <div className="space-y-5 text-[#E4E1EE]">
      <header className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#302F3E] bg-[#1B1B24] p-5">
        <div className="space-y-1">
          <p className="font-mono text-xs uppercase tracking-wider text-[#C3C0FF]">
            DECISIONS, REPLAY &amp; REPORTS COMMAND CENTER
          </p>
          <h2 className="text-xl font-semibold">Readiness, Calibration &amp; Executive Reports</h2>
          <p className="text-xs text-[#C7C4D8]">
            Blocked, fixture, and unavailable states are surfaced verbatim — never upgraded to live/ready.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() =>
              downloadFile(
                "marketos-executive-report.json",
                JSON.stringify(
                  { snapshot, allocation: allocData ?? null, decisions: decisions.slice(0, 25) },
                  null,
                  2,
                ),
                "application/json",
              )
            }
            className="inline-flex items-center gap-1.5 rounded border border-[#302F3E] bg-[#2A2933] px-3 py-1.5 text-xs font-semibold hover:bg-[#35343E]"
          >
            <FileJson size={14} aria-hidden="true" />
            Export JSON
          </button>
          <button
            type="button"
            onClick={() =>
              downloadFile(
                "marketos-executive-report.md",
                buildExecutiveReportMarkdown(snapshot),
                "text/markdown",
              )
            }
            className="inline-flex items-center gap-1.5 rounded bg-[#4F46E5] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#4D44E3]"
          >
            <FileText size={14} aria-hidden="true" />
            Export Markdown
          </button>
        </div>
      </header>

      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">Phase 1 Gate</p>
          <p className={cn("mt-1 font-mono text-lg font-semibold uppercase", phase1.honestBlocked ? "text-[#FBBF24]" : "text-[#34D399]")}>
            {phase1.status}
          </p>
          <p className="mt-1 text-xs text-[#918FA1]">{phase1.blockingCount} blocking gates</p>
        </div>
        <div className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">Deployment Gate</p>
          <p className={cn("mt-1 font-mono text-lg font-semibold uppercase", deployment.honestBlocked ? "text-[#FFB4AB]" : "text-[#34D399]")}>
            {deployment.status}
          </p>
          <p className="mt-1 text-xs text-[#918FA1]">{deployment.blockingCount} blocking gates</p>
        </div>
        <div className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">Decisions</p>
          <p className="mt-1 font-mono text-lg font-semibold text-[#E4E1EE] tabular-nums">{decisions.length}</p>
          <p className="mt-1 text-xs text-[#918FA1]">Phase: {phase}</p>
        </div>
        <div className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">Causal Graph</p>
          <p className="mt-1 font-mono text-lg font-semibold text-[#C3C0FF] tabular-nums">{causalEdges.length}</p>
          <p className="mt-1 text-xs text-[#918FA1]">edges reported</p>
        </div>
      </section>

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <article className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
          <p className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">
            Prediction Errors (GET /prediction_errors)
          </p>
          {predictionErrors.length > 0 ? (
            <ResponsiveContainer width="100%" height={180}>
              <AreaChart data={predictionErrors}>
                <CartesianGrid strokeDasharray="3 3" stroke="#302F3E" />
                <XAxis dataKey="idx" hide />
                <YAxis tick={{ fontSize: 10, fill: "#918FA1" }} />
                <Tooltip contentStyle={{ backgroundColor: "#35343E", borderColor: "#302F3E", color: "#E4E1EE" }} />
                <Area type="monotone" dataKey="absError" stroke="#C3C0FF" fill="#4F46E5" fillOpacity={0.25} />
              </AreaChart>
            </ResponsiveContainer>
          ) : (
            <p className="py-12 text-center text-xs text-[#918FA1]">No prediction error data yet.</p>
          )}
        </article>

        <article className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
          <p className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">
            Simulation Scores (GET /simulation/scores)
          </p>
          {simulationScores.length > 0 ? (
            <ResponsiveContainer width="100%" height={180}>
              <BarChart data={simulationScores}>
                <CartesianGrid strokeDasharray="3 3" stroke="#302F3E" />
                <XAxis dataKey="name" tick={{ fontSize: 10, fill: "#918FA1" }} />
                <YAxis tick={{ fontSize: 10, fill: "#918FA1" }} />
                <Tooltip contentStyle={{ backgroundColor: "#35343E", borderColor: "#302F3E", color: "#E4E1EE" }} />
                <Bar dataKey="score" fill="#34D399" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="py-12 text-center text-xs text-[#918FA1]">No simulation score data yet.</p>
          )}
        </article>
      </section>

      <article className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
        <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">
          Blocking Gates &amp; Next Actions
        </p>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {[phase1, deployment].map((r) => (
            <div key={r.label} className="rounded border border-[#302F3E] bg-[#1F1F28] p-3 text-xs">
              <p className="font-semibold text-[#E4E1EE]">{r.label}</p>
              <p className="mt-1 text-[#C7C4D8]">Next: {r.nextAction}</p>
              {r.blockingGates.length > 0 && (
                <ul className="mt-1 list-disc space-y-0.5 pl-4 font-mono text-[11px] text-[#FFB4AB]">
                  {r.blockingGates.map((g) => <li key={g}>{g}</li>)}
                </ul>
              )}
            </div>
          ))}
        </div>
      </article>
    </div>
  );
}
