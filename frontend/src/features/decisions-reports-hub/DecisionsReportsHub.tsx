import { useRef } from "react";
import { useQuery, type UseQueryResult } from "@tanstack/react-query";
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
import { describeQueryFailure, QueryErrorNotice } from "@/components/OperatorUi";
import { ApiRequestError, apiJson } from "@/lib/apiRequest";
import { cn } from "@/lib/utils";
import {
  buildExecutiveReportMarkdown,
  describeGateCount,
  NOT_LOADED,
  normalizePredictionErrors,
  normalizeReadiness,
  normalizeSimulationScores,
  readPhaseName,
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

interface Read {
  source: string;
  state: "loaded" | "loading" | "failed";
  data: unknown;
  error: unknown;
  retry: () => void;
}

/** What one query knows now. Data from before a failure is not passed on as current. */
function useRead(source: string, path: string, query: UseQueryResult<unknown>): Read {
  const lastError = useRef<unknown>(null);
  const body = query.data as { error?: unknown } | null | undefined;
  // Some routes answer 200 with { error } when they fail.
  const refusal = typeof body?.error === "string" ? new ApiRequestError(200, path) : null;
  // A query with no data drops its error while it asks again, so remember what it said.
  if (query.status !== "pending") lastError.current = query.error ?? refusal;
  const error = lastError.current ?? (query.status === "pending" ? query.failureReason : null);
  return {
    source,
    state: error ? "failed" : query.status === "pending" ? "loading" : "loaded",
    data: error ? undefined : query.data,
    error,
    retry: () => { void query.refetch(); },
  };
}

function ChartPlaceholder({ read, empty }: { read: Read; empty: string }) {
  const text = read.state === "loaded" ? empty : read.state === "loading" ? "loading…" : `Data ${NOT_LOADED}.`;
  return <p className="py-12 text-center text-xs text-[#918FA1]">{text}</p>;
}

export function DecisionsReportsHub() {
  const phaseRead = useRead("Phase", "/phase", usePhase());
  const errorsRead = useRead("Prediction errors", "/prediction_errors", usePredictionErrors());
  const scoresRead = useRead("Simulation scores", "/simulation/scores", useSimulationScores());
  const causalRead = useRead("Causal graph", "/causal", useCausal());
  const banditRead = useRead("Bandit", "/bandit", useBandit());
  const allocationRead = useRead("Capital allocation", "/capital_allocation", useCapitalAllocation());
  const decisionsRead = useRead("Decisions", "/decisions", useQuery<unknown>({
    queryKey: ["decisions_report"],
    queryFn: ({ signal }) => apiJson("/decisions", { signal }),
    refetchInterval: 15_000,
  }));
  const phase1Read = useRead("Phase 1 readiness", "/api/phase1/readiness", useQuery<unknown>({
    queryKey: ["phase1_readiness_report"],
    queryFn: ({ signal }) => apiJson("/api/phase1/readiness", { signal }),
    refetchInterval: 30_000,
  }));
  const deploymentRead = useRead("Deployment readiness", "/api/deployment/readiness", useQuery<unknown>({
    queryKey: ["deployment_readiness_report"],
    queryFn: ({ signal }) => apiJson("/api/deployment/readiness", { signal }),
    refetchInterval: 30_000,
  }));
  const reads = [
    phaseRead, errorsRead, scoresRead, causalRead, banditRead, allocationRead, decisionsRead, phase1Read, deploymentRead,
  ];

  // One notice per reason, naming every read it stopped.
  const failures = new Map<string, Read[]>();
  for (const read of reads) {
    if (read.state !== "failed") continue;
    const reason = describeQueryFailure(read.error);
    failures.set(reason, [...(failures.get(reason) ?? []), read]);
  }

  const phase1 = normalizeReadiness("Phase 1 Readiness", phase1Read.data);
  const deployment = normalizeReadiness("Deployment Readiness", deploymentRead.data);
  const predictionErrors = errorsRead.state === "loaded" ? normalizePredictionErrors(errorsRead.data) : null;
  const simulationScores = scoresRead.state === "loaded" ? normalizeSimulationScores(scoresRead.data) : null;
  // Both routes answer with a plain list; any other shape was not understood, so it has no count.
  const decisions = Array.isArray(decisionsRead.data) ? decisionsRead.data : null;
  const causalEdges = Array.isArray(causalRead.data) ? causalRead.data : null;
  const phase = phaseRead.state === "loaded" ? readPhaseName(phaseRead.data) : null;

  const snapshot: DecisionsReportSnapshot = {
    generatedAt: new Date().toISOString(),
    phase,
    phase1,
    deployment,
    predictionErrors,
    simulationScores,
    decisionCount: decisions?.length ?? null,
    causalEdgeCount: causalEdges?.length ?? null,
    banditSummary: banditRead.state === "loaded" ? JSON.stringify(banditRead.data) : null,
    notLoaded: reads
      .filter((read) => read.state !== "loaded")
      .map((read) => ({
        source: read.source,
        reason: read.state === "loading" ? "Still loading when this was exported." : describeQueryFailure(read.error),
      })),
  };
  const missing = (read: Read) => (read.state === "loading" ? "loading…" : NOT_LOADED);
  const gateStatus = (read: Read, status: string) => (read.state === "loaded" ? status : missing(read));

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
                  { snapshot, allocation: allocationRead.data ?? null, decisions },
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

      {[...failures].map(([reason, failed]) => (
        <QueryErrorNotice
          key={reason}
          error={failed[0].error}
          label={failed.map((read) => read.source).join(", ")}
          onRetry={() => failed.forEach((read) => read.retry())}
        />
      ))}

      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">Phase 1 Gate</p>
          <p className={cn("mt-1 font-mono text-lg font-semibold uppercase", phase1.honestBlocked ? "text-[#FBBF24]" : "text-[#34D399]")}>
            {gateStatus(phase1Read, phase1.status)}
          </p>
          <p className="mt-1 text-xs text-[#918FA1]">Blocking gates: {phase1Read.state === "loading" ? "loading…" : describeGateCount(phase1)}</p>
        </div>
        <div className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">Deployment Gate</p>
          <p className={cn("mt-1 font-mono text-lg font-semibold uppercase", deployment.honestBlocked ? "text-[#FFB4AB]" : "text-[#34D399]")}>
            {gateStatus(deploymentRead, deployment.status)}
          </p>
          <p className="mt-1 text-xs text-[#918FA1]">Blocking gates: {deploymentRead.state === "loading" ? "loading…" : describeGateCount(deployment)}</p>
        </div>
        <div className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">Decisions</p>
          <p className="mt-1 font-mono text-lg font-semibold text-[#E4E1EE] tabular-nums">{decisions?.length ?? missing(decisionsRead)}</p>
          <p className="mt-1 text-xs text-[#918FA1]">Phase: {phase ?? missing(phaseRead)}</p>
        </div>
        <div className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
          <p className="text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">Causal Graph</p>
          <p className="mt-1 font-mono text-lg font-semibold text-[#C3C0FF] tabular-nums">{causalEdges?.length ?? missing(causalRead)}</p>
          <p className="mt-1 text-xs text-[#918FA1]">{causalEdges ? "edges reported" : "edges"}</p>
        </div>
      </section>

      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <article className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
          <p className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">
            Prediction Errors (GET /prediction_errors)
          </p>
          {predictionErrors?.length ? (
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
            <ChartPlaceholder read={errorsRead} empty="No prediction error data yet." />
          )}
        </article>

        <article className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-4">
          <p className="mb-3 text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">
            Simulation Scores (GET /simulation/scores)
          </p>
          {simulationScores?.length ? (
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
            <ChartPlaceholder read={scoresRead} empty="No simulation score data yet." />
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
