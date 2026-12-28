import { useCreatives } from "@/lib/api";
import { Card, QueryErrorNotice, SectionHeader } from "@/components/OperatorUi";
import { fmt } from "@/lib/utils";

export default function Creatives() {
  const creativesQuery = useCreatives();
  const { data, isLoading } = creativesQuery;
  // Only the leaderboard comes from the event log; the route's hook and clip lists are static samples.
  const creatives: Record<string, unknown>[] = data?.variant_leaderboard ?? [];

  return (
    <div className="p-5 space-y-4">
      <div>
        <h1 className="text-sm font-semibold text-zinc-200">Creatives</h1>
        <p className="text-xs text-zinc-600 mt-0.5">{creatives.length} tracked · variants from recent cycles</p>
      </div>

      {creativesQuery.error && (
        <QueryErrorNotice
          error={creativesQuery.error}
          label="Creatives"
          onRetry={() => { void creativesQuery.refetch(); }}
        />
      )}

      <Card>
        <SectionHeader title="Active Creatives" count={creatives.length} />
        {isLoading ? (
          <p className="text-xs text-zinc-500 p-4">Loading…</p>
        ) : creatives.length === 0 ? (
          <p className="text-xs text-zinc-600 italic p-4">
            {creativesQuery.isError ? "Creatives data unavailable." : "No creatives tracked yet."}
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="text-zinc-600 border-b border-white/[0.06] uppercase text-[10px]">
                  <th className="px-4 py-2">Variant</th>
                  <th className="px-4 py-2">Avg ROAS</th>
                  <th className="px-4 py-2">Results</th>
                </tr>
              </thead>
              <tbody>
                {creatives.map((c, i) => (
                  <tr key={i} className="border-b border-white/[0.04] hover:bg-white/[0.02]">
                    <td className="px-4 py-2.5 text-zinc-200">{String(c.variant ?? "—")}</td>
                    <td className="px-4 py-2.5 font-mono text-emerald-400">{fmt(Number(c.avg_roas ?? 0))}×</td>
                    <td className="px-4 py-2.5 font-mono text-zinc-400">{String(c.count ?? "—")}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}
