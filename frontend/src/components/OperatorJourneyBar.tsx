import { Link } from "react-router-dom";
import { cn } from "@/lib/utils";

export interface JourneyStage {
  step: number;
  to: string;
  matchPaths: readonly string[];
  label: string;
  summary: string;
}

export const OPERATOR_JOURNEY_STAGES: readonly JourneyStage[] = [
  {
    step: 1,
    to: "/operator/consulting-research",
    matchPaths: ["/operator/consulting-research"],
    label: "Consulting Research",
    summary: "Multi-source demand & competition brief",
  },
  {
    step: 2,
    to: "/operator/events",
    matchPaths: ["/operator/events"],
    label: "Events & Benchmarks",
    summary: "Canonical event spine & readiness",
  },
  {
    step: 3,
    to: "/operator/first-phase",
    matchPaths: ["/operator/first-phase"],
    label: "First-Phase Cockpit",
    summary: "Supplier CSV, landed cost & synthesis",
  },
  {
    step: 4,
    to: "/operator/research",
    matchPaths: ["/operator/research", "/research"],
    label: "Research Portfolio",
    summary: "3-candidate draft gate & comparison",
  },
  {
    step: 5,
    to: "/operator/performance",
    matchPaths: ["/operator/performance"],
    label: "Owner Performance",
    summary: "Same-currency economics & attribution guard",
  },
  {
    step: 6,
    to: "/operator/approval-ledger",
    matchPaths: ["/operator/approval-ledger"],
    label: "Approval Ledger",
    summary: "Pre-integration fail-closed policy review",
  },
  {
    step: 7,
    to: "/operator/services",
    matchPaths: ["/operator/services"],
    label: "Service Workbench",
    summary: "Client-safe engagement export",
  },
] as const;

export function isOperatorJourneyPath(pathname: string): boolean {
  return pathname.startsWith("/operator/") || pathname === "/research";
}

/**
 * Cohesive cross-surface workflow strip for the 7 operator review stages.
 * Uses `role="region"` (not `<nav>`) so existing landmark counts in Shell/Sidebar stay exact.
 */
export function OperatorJourneyBar({ pathname }: { pathname: string }) {
  if (!isOperatorJourneyPath(pathname)) return null;

  return (
    <div
      role="region"
      aria-label="Operator workflow stages"
      data-testid="operator-journey-bar"
      className="border-b border-white/[0.06] bg-[#0c0c0e] px-3 py-2 sm:px-5 overflow-x-auto"
    >
      <ol className="flex items-center gap-1.5 min-w-max">
        {OPERATOR_JOURNEY_STAGES.map((stage) => {
          const active = stage.matchPaths.includes(pathname);
          return (
            <li key={stage.to} className="flex items-center gap-1.5">
              <Link
                to={stage.to}
                aria-current={active ? "page" : undefined}
                title={stage.summary}
                className={cn(
                  "inline-flex min-h-[32px] items-center gap-1.5 rounded-md border px-2.5 py-1 text-xs transition-colors",
                  "focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400",
                  active
                    ? "border-indigo-400/50 bg-indigo-500/15 text-indigo-200 font-medium"
                    : "border-white/[0.06] bg-white/[0.02] text-zinc-400 hover:text-zinc-100 hover:bg-white/[0.05]",
                )}
              >
                <span
                  aria-hidden="true"
                  className={cn(
                    "inline-flex h-4 w-4 items-center justify-center rounded-full text-[10px] font-mono",
                    active ? "bg-indigo-400/30 text-indigo-100" : "bg-zinc-800 text-zinc-400",
                  )}
                >
                  {stage.step}
                </span>
                <span>{stage.label}</span>
              </Link>
              {stage.step < OPERATOR_JOURNEY_STAGES.length && (
                <span aria-hidden="true" className="text-zinc-700 text-xs">
                  →
                </span>
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
