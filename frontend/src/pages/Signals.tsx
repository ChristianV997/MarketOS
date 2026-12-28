import { useSnapshot } from "@/lib/api";
import { useWsStore } from "@/store/ws";
import { SignalsFeed } from "@/components/SignalsFeed";
import { QueryErrorNotice } from "@/components/OperatorUi";
import type { Signal } from "@/types";

export default function Signals() {
  // The snapshot carries the signal feed. /opportunities ranks products and has no signal score or source.
  const liveSnap = useWsStore((s) => s.snapshot);
  const snapshotQuery = useSnapshot({ enabled: liveSnap === null });
  const data = liveSnap ?? snapshotQuery.data;
  const signals: Signal[] = data?.top_signals ?? [];

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-4">
      <h1 className="text-lg font-semibold text-zinc-100">Signals</h1>
      {!liveSnap && snapshotQuery.error && (
        <QueryErrorNotice
          error={snapshotQuery.error}
          label="Signal feed"
          onRetry={() => { void snapshotQuery.refetch(); }}
        />
      )}
      {!liveSnap && snapshotQuery.isLoading ? (
        <p className="text-sm text-zinc-500">Loading…</p>
      ) : (
        <SignalsFeed signals={signals} />
      )}
    </div>
  );
}
