import { KillSwitchControl } from "@/components/KillSwitchControl";
import { useActivateKillSwitch, useDeactivateKillSwitch, useRisk, useRiskStatus } from "@/lib/api";
import { describeActionFailure } from "@/lib/apiRequest";
import { resumeSpend } from "@/lib/resumeSpend";
import { riskView } from "@/lib/riskView";
import { cn, fmt } from "@/lib/utils";

function Card({ children, className }: { children: React.ReactNode; className?: string }) {
  return <div className={cn("bg-[#111113] border border-white/[0.07] rounded-xl p-4", className)}>{children}</div>;
}

function StatCard({ label, value, accent }: { label: string; value: string; accent?: string }) {
  return (
    <Card>
      <p className="text-[11px] text-zinc-500 uppercase tracking-widest mb-1">{label}</p>
      <p className={cn("text-2xl font-mono font-semibold", accent ?? "text-zinc-100")}>{value}</p>
    </Card>
  );
}

export default function Risk() {
  const { data: status, isLoading } = useRiskStatus();
  const { data: risk } = useRisk();
  const stop = useActivateKillSwitch();
  const resume = useDeactivateKillSwitch();
  const lastControl = resume.submittedAt > stop.submittedAt ? resume : stop;

  const view = riskView(status, risk);
  const drawdown = view.drawdownPct;
  const money = (value: number | undefined) => (value === undefined ? "—" : `$${fmt(value)}`);

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-4">
      <h1 className="text-lg font-semibold text-zinc-100">Risk</h1>
      {isLoading ? (
        <p className="text-sm text-zinc-500">Loading…</p>
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
          <StatCard
            label="Spend gate"
            value={view.blocked === undefined ? "—" : view.blocked ? "BLOCKED" : "OPEN"}
            accent={view.blocked === undefined ? "text-zinc-100" : view.blocked ? "text-red-400" : "text-emerald-400"}
          />
          <StatCard
            label="Drawdown"
            value={drawdown === undefined ? "—" : `${fmt(drawdown, 1)}%`}
            accent={(drawdown ?? 0) > 15 ? "text-red-400" : "text-zinc-100"}
          />
          <StatCard label="Spent today" value={money(view.spentToday)} />
          <StatCard label="Daily ceiling" value={money(view.dailyCeiling)} />
        </div>
      )}
      {view.reason && <p className="text-sm text-red-400">Kill switch: {view.reason}</p>}
      <KillSwitchControl
        killed={view.killed}
        localHalt={view.localHalt}
        pending={stop.isPending || resume.isPending}
        failure={lastControl.isError ? describeActionFailure(lastControl.error) : null}
        onStop={() => stop.mutate("stopped from the Risk page")}
        onResume={() => resumeSpend(() => resume.mutate())}
      />
    </div>
  );
}
