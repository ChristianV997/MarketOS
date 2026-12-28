import { useState } from "react";
import { Link } from "react-router-dom";
import {
  AreaChart, Area, BarChart, Bar, ReferenceLine,
  XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid,
} from "recharts";
import { useWsStore } from "@/store/ws";
import { useMetricsData, usePlaybook, useSnapshot, useTriggerCycle, usePauseRunner, useResumeRunner } from "@/lib/api";
import { resolveApiBaseUrl } from "@/lib/apiBase";
import { describeActionFailure } from "@/lib/apiRequest";
import { cn, fmt, fmtK, fmtPct, fmtTs, reportedError } from "@/lib/utils";
import {
  AgentsApprovalsPanel,
  BrandPomelliPanel,
  IntelRankingsPanel,
  InventoryEconomicsPanel,
  OpsDeckTabBar,
  ReadState,
  SalesCampaignsPanel,
  useReadFailure,
  type OpsDeckTab,
} from "@/components/ConsolidatedOpsDeck";
import { TrendingUp, Zap, Target, Activity, Play, Pause, RefreshCw, type LucideIcon } from "lucide-react";

const TIMEFRAMES = ["24H", "7D", "30D"] as const;
type Timeframe = typeof TIMEFRAMES[number];
const HOUR_MS = 3_600_000;
const TIMEFRAME_MS: Record<Timeframe, number> = { "24H": 24 * HOUR_MS, "7D": 7 * 24 * HOUR_MS, "30D": 30 * 24 * HOUR_MS };

const PHASE_BADGE: Record<string, string> = {
  RESEARCH: "bg-secondary-container text-on-secondary-container",
  EXPLORE:  "bg-warning-container text-on-warning-container",
  VALIDATE: "bg-tertiary-container text-on-tertiary-container",
  SCALE:    "bg-success-container text-on-success-container",
};

const PHASE_TEXT: Record<string, string> = {
  RESEARCH: "text-primary",
  EXPLORE:  "text-warning",
  VALIDATE: "text-tertiary",
  SCALE:    "text-success",
};

function Panel({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <article className={cn("rounded-xl bg-surface-container-low border border-outline-variant", className)}>
      {children}
    </article>
  );
}

function KpiTile({ label, value, sub, icon: Icon, accent }: {
  label: string;
  value: string;
  sub?: string;
  icon: LucideIcon;
  accent?: string;
}) {
  return (
    <div className="h-full rounded bg-surface-container border border-outline-variant p-gutter-md flex flex-col justify-between gap-gutter-sm">
      <div className="flex items-center justify-between gap-gutter-sm">
        <span className="font-label text-[11px] uppercase tracking-wider text-outline">{label}</span>
        <span className="w-7 h-7 rounded bg-surface-container-high border border-outline-variant flex items-center justify-center text-on-surface-variant shrink-0">
          <Icon size={14} strokeWidth={1.75} aria-hidden="true" />
        </span>
      </div>
      <div className="flex flex-col gap-gutter-xs">
        <p className={cn("font-mono text-headline-md tabular-nums", accent ?? "text-on-surface")}>{value}</p>
        {sub && <p className="font-body text-body-sm text-on-surface-variant tabular-nums">{sub}</p>}
      </div>
    </div>
  );
}

const LABEL_STYLES: Record<string, string> = {
  WINNER:  "bg-success-container text-on-success-container",
  LOSER:   "bg-error-container text-on-error-container",
  NEUTRAL: "bg-surface-container-high text-on-surface-variant",
};

const CUSTOM_TOOLTIP = ({ active, payload }: { active?: boolean; payload?: { value: number; name: string }[] }) => {
  if (!active || !payload?.length) return null;
  return (
    <div className="bg-surface-container-highest border border-outline-variant rounded px-3 py-2 text-xs">
      {payload.map((p) => (
        <div key={p.name} className="flex gap-2">
          <span className="text-on-surface-variant">{p.name}</span>
          <span className="text-on-surface font-mono tabular-nums">
            {typeof p.value === "number" ? p.value.toFixed(4) : p.value}
          </span>
        </div>
      ))}
    </div>
  );
};

export default function Dashboard() {
  const [timeframe, setTimeframe] = useState<Timeframe>("24H");
  const [activeTab, setActiveTab] = useState<OpsDeckTab>("overview");

  const liveSnap       = useWsStore((s) => s.snapshot);
  const capitalHistory = useWsStore((s) => s.capitalHistory);
  const roasHistory    = useWsStore((s) => s.roasHistory);
  const lastWorker     = useWsStore((s) => s.lastWorker);
  const lastWorkerStatus = useWsStore((s) => s.lastWorkerStatus);

  const { data: metrics } = useMetricsData();
  const playbookQuery     = usePlaybook();
  const pb                = playbookQuery.data;
  const restQuery         = useSnapshot();
  const restFailure       = useReadFailure(restQuery);
  const restError         = reportedError(restQuery.data);
  const restSnap          = restError ? undefined : restQuery.data;
  const snap              = liveSnap ?? restSnap;
  const snapQuery         = liveSnap ? { ...restQuery, data: liveSnap, error: null, failureReason: null } : restQuery;

  const triggerCycle = useTriggerCycle();
  const pauseRunner  = usePauseRunner();
  const resumeRunner = useResumeRunner();
  // Only the most recent control reports, so an old failure does not outlive a later attempt.
  const lastControl  = [triggerCycle, pauseRunner, resumeRunner].reduce((a, b) => (b.submittedAt > a.submittedAt ? b : a));

  // Undefined until a read brings them: a missing number is shown as "—", never as zero.
  const capital: number | undefined = snap?.capital ?? metrics?.capital;
  const avgRoas: number | undefined = snap?.avg_roas ?? metrics?.avg_roas;
  const winRate: number | undefined = snap?.win_rate;
  const signals: number | undefined = snap?.signal_count;
  const phase     = snap?.phase ?? "—";
  const regime    = snap?.regime ?? metrics?.detected_regime ?? "—";
  const cycles: number | undefined = snap?.cycle ?? metrics?.total_cycles;
  const regimeLabel = regime !== "—" ? regime : snap ? "No regime reported" : "Not loaded";

  const apiBaseLabel = resolveApiBaseUrl() || "same-origin proxy";

  // The stream's samples carry the time they arrived. Only those since this page opened are kept.
  const since     = Date.now() - TIMEFRAME_MS[timeframe];
  const inWindow  = ([ts]: [number, number]) => ts >= since;
  const capWindow = capitalHistory.filter(inWindow);
  const capData   = capWindow.map(([ts, v]) => ({ t: fmtTs(ts), v }));
  const roasData  = roasHistory.filter(inWindow).map(([ts, v]) => ({ t: fmtTs(ts), v }));
  const peakRoas  = roasData.length > 0 ? Math.max(...roasData.map((d) => d.v)) : null;

  const decisions = snap?.recent_decisions ?? [];
  const signals_  = snap?.top_signals ?? [];
  const playbooks = pb?.playbooks ?? snap?.top_playbooks ?? [];
  const patterns  = pb?.patterns ?? snap?.patterns ?? {};
  const topHooks  = patterns?.top_hooks ?? [];
  const hookScores: Record<string, number> = patterns?.hook_scores ?? {};

  const hookData = topHooks
    .slice(0, 6)
    .map((h: string) => ({ hook: h.slice(0, 30), score: hookScores[h] ?? 0 }));

  const hasLiveSnapshot = Boolean(liveSnap);
  const [sourceLabel, sourceStyle] =
    restFailure     ? ["READ FAILED", "bg-error-container text-on-error-container"]
    : snap          ? ["SYNCED", "bg-success-container text-on-success-container"]
    : restError     ? ["SERVER ERROR", "bg-error-container text-on-error-container"]
    :                 ["LOADING", "bg-warning-container text-on-warning-container"];

  return (
    <div className="p-gutter-md lg:p-gutter-xl max-w-[1440px] w-full mx-auto flex flex-col gap-gutter-xl">
      {/* Hero Command Brief + Command Signal Split */}
      <section aria-label="Command overview and runtime signal" className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md items-stretch">
        <Panel className="lg:col-span-8 p-gutter-xl flex flex-col justify-between gap-gutter-lg">
          <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-gutter-md">
            <div className="flex flex-col gap-gutter-sm max-w-xl">
              <span className="font-mono text-mono-sm uppercase text-primary tracking-wider">
                SUPERVISED OPS
              </span>
              <h1 className="font-headline text-display-lg-mobile lg:text-display-lg text-on-surface text-balance">
                Steer capital, creatives, and risk from one place.
              </h1>
              <p className="font-body text-body-md text-on-surface-variant text-pretty">
                Unified command layer for MarketOS v2.0. Monitor live cycle telemetry, enforce ROAS floors, and inspect cohort reallocations.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-gutter-sm shrink-0">
              <button
                type="button"
                onClick={() => triggerCycle.mutate()}
                disabled={triggerCycle.isPending}
                className="inline-flex items-center justify-center gap-gutter-sm px-gutter-md py-gutter-sm rounded bg-primary-container text-on-primary-container hover:bg-inverse-primary transition-colors duration-state-change ease-state-change focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary disabled:opacity-40 disabled:pointer-events-none"
              >
                <RefreshCw size={15} aria-hidden="true" />
                <span className="font-label text-label-lg">Run Cycle</span>
              </button>
              <button
                type="button"
                onClick={() => pauseRunner.mutate()}
                className="inline-flex items-center justify-center gap-gutter-sm px-gutter-md py-gutter-sm rounded bg-surface-container-high text-on-surface border border-outline-variant hover:bg-surface-container-highest transition-colors duration-state-change ease-state-change focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary disabled:opacity-40 disabled:pointer-events-none"
              >
                <Pause size={15} aria-hidden="true" />
                <span className="font-label text-label-lg">Pause</span>
              </button>
              <button
                type="button"
                onClick={() => resumeRunner.mutate()}
                className="inline-flex items-center justify-center gap-gutter-sm px-gutter-md py-gutter-sm rounded bg-surface-container-high text-on-surface border border-outline-variant hover:bg-surface-container-highest transition-colors duration-state-change ease-state-change focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary disabled:opacity-40 disabled:pointer-events-none"
              >
                <Play size={15} aria-hidden="true" />
                <span className="font-label text-label-lg">Resume</span>
              </button>
            </div>
          </div>

          {lastControl.isError && (
            <p role="alert" className="text-body-sm text-error bg-error-container/40 border border-error/30 rounded px-3 py-2">
              {describeActionFailure(lastControl.error)}
            </p>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-gutter-sm items-stretch">
            <KpiTile
              label="CAPITAL"
              value={fmtK(capital)}
              icon={TrendingUp}
              accent={capital == null ? undefined : capital > 0 ? "text-success" : "text-error"}
              sub={regimeLabel}
            />
            <KpiTile
              label="AVG ROAS"
              value={avgRoas == null ? "—" : `${fmt(avgRoas)}×`}
              icon={Zap}
              accent={avgRoas == null ? undefined : avgRoas >= 1.2 ? "text-success" : "text-error"}
              sub="1.20× floor"
            />
            <KpiTile
              label="WIN RATE"
              value={fmtPct(winRate)}
              icon={Target}
              sub={cycles == null ? "Not loaded" : `${cycles.toLocaleString()} cycles`}
            />
            <KpiTile
              label="SIGNALS"
              value={signals?.toLocaleString() ?? "—"}
              icon={Activity}
              accent={PHASE_TEXT[phase] ?? "text-on-surface"}
              sub={phase}
            />
          </div>
        </Panel>

        <Panel className="lg:col-span-4 p-gutter-lg flex flex-col justify-between gap-gutter-md">
          <header className="flex items-start justify-between gap-gutter-sm">
            <div className="flex flex-col gap-gutter-xs">
              <h2 className="font-headline text-title-md text-on-surface">Command signal</h2>
              <p className="font-body text-body-sm text-on-surface-variant">
                Current operator context from the supervised runtime.
              </p>
            </div>
            <span
              className={cn(
                "inline-flex px-gutter-sm py-gutter-xs rounded-full font-label text-[11px] uppercase shrink-0",
                hasLiveSnapshot
                  ? "bg-success-container text-on-success-container"
                  : "bg-surface-container-high text-on-surface-variant",
              )}
            >
              {hasLiveSnapshot ? "STREAM" : snap ? "REST" : "NO DATA"}
            </span>
          </header>

          <div className="flex flex-col gap-gutter-sm">
            <div className="rounded bg-surface-container border border-outline-variant p-gutter-md flex items-center justify-between gap-gutter-sm">
              <div className="flex flex-col gap-gutter-xs min-w-0">
                <span className="font-title text-title-sm text-on-surface">Backend source</span>
                <span className="font-mono text-mono-sm text-outline truncate">{apiBaseLabel}</span>
              </div>
              <span
                className={cn(
                  "inline-flex px-gutter-sm py-gutter-xs rounded-full font-label text-[11px] uppercase shrink-0",
                  sourceStyle,
                )}
              >
                {sourceLabel}
              </span>
            </div>

            <div className="rounded bg-surface-container border border-outline-variant p-gutter-md flex items-center justify-between gap-gutter-sm">
              <div className="flex flex-col gap-gutter-xs min-w-0">
                <span className="font-title text-title-sm text-on-surface">Operating regime</span>
                <span className="font-mono text-mono-sm text-outline truncate">
                  {regimeLabel}
                </span>
              </div>
              <span
                className={cn(
                  "inline-flex px-gutter-sm py-gutter-xs rounded-full font-label text-[11px] uppercase shrink-0",
                  PHASE_BADGE[phase] ?? "bg-secondary-container text-on-secondary-container",
                )}
              >
                {phase}
              </span>
            </div>

            <div className="rounded bg-surface-container border border-outline-variant p-gutter-md flex items-center justify-between gap-gutter-sm">
              <div className="flex flex-col gap-gutter-xs min-w-0">
                <span className="font-title text-title-sm text-on-surface">Last worker</span>
                <span className="font-mono text-mono-sm text-outline truncate">
                  {lastWorker ?? "No worker update yet"}
                </span>
              </div>
              <span className="inline-flex px-gutter-sm py-gutter-xs rounded-full bg-surface-container-high text-on-surface-variant font-label text-[11px] uppercase shrink-0">
                {lastWorkerStatus ?? "NOT REPORTED"}
              </span>
            </div>
          </div>
        </Panel>
      </section>

      {/* Consolidated Multi-Domain Command Views */}
      <OpsDeckTabBar activeTab={activeTab} onChange={setActiveTab} />

      {activeTab === "intel" && <IntelRankingsPanel />}
      {activeTab === "sales" && <SalesCampaignsPanel />}
      {activeTab === "inventory" && <InventoryEconomicsPanel />}
      {activeTab === "approvals" && <AgentsApprovalsPanel />}
      {activeTab === "brand" && <BrandPomelliPanel />}

      {activeTab === "overview" && (
      <>
      {/* Performance Curves Row */}
      <section aria-label="Performance curves" className="grid grid-cols-1 lg:grid-cols-2 gap-gutter-md items-stretch">
        <Panel className="p-gutter-lg flex flex-col gap-gutter-md">
          <header className="flex flex-wrap items-center justify-between gap-gutter-sm">
            <div className="flex flex-col gap-gutter-xs">
              <span className="font-label text-[11px] uppercase tracking-wider text-outline">CAPITAL CURVE</span>
              <span className="font-mono text-mono-md text-on-surface tabular-nums">
                {fmtK(capital)} current · {capData.length} samples
                {capWindow.length > 0 && ` since ${new Date(capWindow[0][0]).toLocaleString("en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hour12: false })}`}
              </span>
            </div>
            <div
              role="tablist"
              aria-label="Capital curve timeframe"
              className="inline-flex items-center gap-gutter-xs p-gutter-xs rounded bg-surface-container-lowest border border-outline-variant"
            >
              {TIMEFRAMES.map((tf) => (
                <button
                  key={tf}
                  type="button"
                  role="tab"
                  aria-selected={timeframe === tf}
                  tabIndex={timeframe === tf ? 0 : -1}
                  onClick={() => setTimeframe(tf)}
                  className={cn(
                    "px-gutter-sm py-gutter-xs rounded-sm font-label text-[11px] transition-colors duration-state-change",
                    timeframe === tf
                      ? "bg-surface-container-high text-on-surface"
                      : "text-outline hover:text-on-surface",
                  )}
                >
                  {tf}
                </button>
              ))}
            </div>
          </header>
          <ResponsiveContainer width="100%" height={160}>
            <AreaChart data={capData}>
              <defs>
                <linearGradient id="capGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#4F46E5" stopOpacity={0.35} />
                  <stop offset="100%" stopColor="#4F46E5" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#302F3E" />
              <XAxis dataKey="t" hide />
              <YAxis hide domain={["auto", "auto"]} />
              <Tooltip content={<CUSTOM_TOOLTIP />} />
              <Area type="monotone" dataKey="v" name="capital" stroke="#C3C0FF" strokeWidth={2}
                fill="url(#capGrad)" dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        </Panel>

        <Panel className="p-gutter-lg flex flex-col gap-gutter-md">
          <header className="flex flex-wrap items-center justify-between gap-gutter-sm">
            <div className="flex flex-col gap-gutter-xs">
              <span className="font-label text-[11px] uppercase tracking-wider text-outline">ROAS TREND</span>
              <span className="font-mono text-mono-md text-on-surface tabular-nums">
                {avgRoas == null ? "—" : `${fmt(avgRoas)}×`} avg · 1.20× floor
              </span>
            </div>
            <span
              className={cn(
                "inline-flex items-center px-gutter-sm py-gutter-xs rounded-full font-mono text-mono-sm tabular-nums",
                peakRoas != null
                  ? "bg-success-container text-on-success-container"
                  : "bg-surface-container-high text-on-surface-variant",
              )}
            >
              {peakRoas != null ? `PEAK ${fmt(peakRoas)}×` : "NO SAMPLES"}
            </span>
          </header>
          <ResponsiveContainer width="100%" height={160}>
            <AreaChart data={roasData}>
              <defs>
                <linearGradient id="roasGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor="#34D399" stopOpacity={0.25} />
                  <stop offset="100%" stopColor="#34D399" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid strokeDasharray="3 3" stroke="#302F3E" />
              <XAxis dataKey="t" hide />
              <YAxis hide domain={["auto", "auto"]} />
              <ReferenceLine y={1.2} stroke="#FBBF24" strokeDasharray="5 4" strokeWidth={1.25} />
              <Tooltip content={<CUSTOM_TOOLTIP />} />
              <Area type="monotone" dataKey="v" name="roas" stroke="#34D399" strokeWidth={2}
                fill="url(#roasGrad)" dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        </Panel>
      </section>

      {/* Decision Log & Signal Feed */}
      <section aria-label="Decisions and live signals" className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md items-stretch">
        <Panel className="lg:col-span-7 overflow-hidden flex flex-col">
          <div className="px-gutter-lg py-gutter-md border-b border-outline-variant flex items-center justify-between gap-gutter-sm">
            <span className="font-label text-[11px] uppercase tracking-wider text-outline">Decision Log</span>
            <span className="font-mono text-mono-sm text-on-surface-variant tabular-nums">
              {snap ? decisions.slice(0, 15).length : "—"} evaluations
            </span>
          </div>
          <div className="overflow-auto max-h-[280px]">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="text-outline border-b border-outline-variant">
                  {["Product", "ROAS", "CTR", "CVR", "Regime", "Label"].map((h) => (
                    <th key={h} scope="col" className="px-gutter-md py-gutter-sm font-label text-[11px] uppercase tracking-wider">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant">
                {decisions.slice(0, 15).map((d: Record<string, unknown>, i: number) => (
                  <tr key={i} className="hover:bg-surface-container transition-colors duration-state-change">
                    <td className="px-gutter-md py-gutter-sm font-body text-body-sm text-on-surface">
                      {String(d.product || "—").slice(0, 18)}
                    </td>
                    <td className={cn("px-gutter-md py-gutter-sm font-mono text-mono-sm tabular-nums", (d.roas as number) >= 1.2 ? "text-success" : "text-error")}>
                      {fmt(d.roas as number)}
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-sm text-on-surface-variant tabular-nums">
                      {fmt(d.ctr as number, 3)}
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-sm text-on-surface-variant tabular-nums">
                      {fmt(d.cvr as number, 3)}
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-sm text-primary">
                      {String(d.env_regime ?? "—")}
                    </td>
                    <td className="px-gutter-md py-gutter-sm">
                      <span className={cn(
                        "inline-flex px-2 py-0.5 rounded-full font-label text-[10px] uppercase",
                        LABEL_STYLES[String(d.label ?? "NEUTRAL")] ?? LABEL_STYLES.NEUTRAL,
                      )}>
                        {String(d.label ?? "—")}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <ReadState query={snapQuery} label="Decisions" empty={decisions.length === 0 && "Awaiting decisions…"} className="py-8 text-center" />
          </div>
        </Panel>

        <Panel className="lg:col-span-5 overflow-hidden flex flex-col">
          <div className="px-gutter-lg py-gutter-md border-b border-outline-variant flex items-center justify-between gap-gutter-sm">
            <span className="font-label text-[11px] uppercase tracking-wider text-outline">Signal Feed</span>
            <span className="font-mono text-mono-sm text-primary tabular-nums">{snap ? signals_.slice(0, 12).length : "—"} shown</span>
          </div>
          <div className="overflow-auto max-h-[280px] divide-y divide-outline-variant">
            {signals_.slice(0, 12).map((s: Record<string, unknown>, i: number) => (
              <div key={i} className="px-gutter-lg py-gutter-sm flex items-center justify-between gap-gutter-md hover:bg-surface-container transition-colors duration-state-change">
                <div className="flex items-center gap-gutter-sm min-w-0">
                  <span className="w-2 h-2 rounded-full bg-primary shrink-0" aria-hidden="true" />
                  <div className="min-w-0">
                    <p className="font-body text-body-sm text-on-surface truncate">{String(s.product ?? "—")}</p>
                    <p className="font-body text-[11px] text-outline truncate">{String(s.source ?? "")}</p>
                  </div>
                </div>
                <span className="font-mono text-mono-sm text-primary shrink-0 tabular-nums">
                  {fmt(s.score as number)}
                </span>
              </div>
            ))}
            <ReadState query={snapQuery} label="Signals" empty={signals_.length === 0 && "No signals yet"} className="py-8 text-center" />
          </div>
        </Panel>
      </section>

      {/* Active Playbooks & Top Hooks */}
      <section aria-label="Playbooks and creative hooks" className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md items-stretch">
        <Panel className="lg:col-span-7 overflow-hidden flex flex-col">
          <div className="px-gutter-lg py-gutter-md border-b border-outline-variant flex items-center justify-between gap-gutter-sm">
            <span className="font-label text-[11px] uppercase tracking-wider text-outline">Active Playbooks</span>
            <span className="font-mono text-mono-sm text-on-surface-variant tabular-nums">
              {pb?.playbooks || snap ? playbooks.slice(0, 8).length : "—"} active
            </span>
          </div>
          <div className="overflow-auto max-h-[240px]">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="text-outline border-b border-outline-variant">
                  {["Product", "Phase", "Est. ROAS", "Confidence", "Evidence"].map((h) => (
                    <th key={h} scope="col" className="px-gutter-md py-gutter-sm font-label text-[11px] uppercase tracking-wider">
                      {h}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody className="divide-y divide-outline-variant">
                {playbooks.slice(0, 8).map((p: Record<string, unknown>, i: number) => (
                  <tr key={i} className="hover:bg-surface-container transition-colors duration-state-change">
                    <td className="px-gutter-md py-gutter-sm font-body text-body-sm text-on-surface">
                      {String(p.product ?? "—")}
                    </td>
                    <td className="px-gutter-md py-gutter-sm">
                      <span className={cn(
                        "inline-flex px-2 py-0.5 rounded-full font-mono text-[10px] uppercase",
                        PHASE_BADGE[String(p.phase ?? "")] ?? "bg-surface-container-high text-on-surface-variant",
                      )}>
                        {String(p.phase ?? "—")}
                      </span>
                    </td>
                    <td className={cn("px-gutter-md py-gutter-sm font-mono text-mono-sm tabular-nums", (p.estimated_roas as number) >= 1.5 ? "text-success" : "text-on-surface-variant")}>
                      {fmt(p.estimated_roas as number)}×
                    </td>
                    <td className="px-gutter-md py-gutter-sm">
                      <div className="flex items-center gap-2">
                        <div className="w-16 h-1.5 bg-surface-container-highest rounded-full overflow-hidden">
                          <div
                            className="h-full bg-primary-container rounded-full"
                            style={{ width: `${((p.confidence as number) ?? 0) * 100}%` }}
                          />
                        </div>
                        <span className="text-on-surface-variant font-mono text-[11px] tabular-nums">
                          {(((p.confidence as number) ?? 0) * 100).toFixed(0)}%
                        </span>
                      </div>
                    </td>
                    <td className="px-gutter-md py-gutter-sm font-mono text-mono-sm text-on-surface-variant tabular-nums">
                      {String(p.evidence_count ?? "—")}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            <ReadState query={playbookQuery} label="Playbooks" empty={playbooks.length === 0 && "No playbooks yet"} className="py-8 text-center" />
          </div>
        </Panel>

        <Panel className="lg:col-span-5 p-gutter-lg flex flex-col gap-gutter-md">
          <div className="flex items-center justify-between gap-gutter-sm">
            <span className="font-label text-[11px] uppercase tracking-wider text-outline">Top Hooks</span>
            <Link to="/creatives" className="font-mono text-mono-sm text-primary hover:underline">
              View creatives →
            </Link>
          </div>
          {hookData.length > 0 ? (
            <ResponsiveContainer width="100%" height={190}>
              <BarChart data={hookData} layout="vertical" margin={{ left: 0, right: 8 }}>
                <XAxis type="number" hide domain={[0, 1]} />
                <YAxis type="category" dataKey="hook" width={108} tick={{ fontSize: 10, fill: "#918FA1" }} />
                <Tooltip content={<CUSTOM_TOOLTIP />} />
                <Bar dataKey="score" name="score" fill="#4F46E5" radius={[0, 3, 3, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div className="h-[190px] flex items-center justify-center rounded bg-surface-container border border-outline-variant text-body-sm text-outline">
              <ReadState query={playbookQuery} label="Hook patterns" empty="No pattern data yet" />
            </div>
          )}
        </Panel>
      </section>
      </>
      )}
    </div>
  );
}
