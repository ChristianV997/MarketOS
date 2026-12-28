import { usePlaybook, useSnapshot } from "@/lib/api";
import { useWsStore } from "@/store/ws";
import { PlaybookPanel } from "@/components/PlaybookPanel";
import { QueryErrorNotice } from "@/components/OperatorUi";
import type { Patterns } from "@/types";

const EMPTY_PATTERNS: Patterns = {
  hook_scores: {},
  angle_scores: {},
  regime_scores: {},
  top_hooks: [],
  top_angles: [],
};

export default function Products() {
  const liveSnap = useWsStore((s) => s.snapshot);
  const playbookQuery = usePlaybook();
  const snapshotQuery = useSnapshot({ enabled: liveSnap === null });
  const { data: playbookData, isLoading } = playbookQuery;
  const snapshot = liveSnap ?? snapshotQuery.data;
  const queryError = playbookQuery.error ?? (!liveSnap ? snapshotQuery.error : null);

  const playbooks = Array.isArray(playbookData) ? playbookData : playbookData?.playbooks ?? [];
  const patterns: Patterns = snapshot?.patterns ?? EMPTY_PATTERNS;

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-4">
      <h1 className="text-lg font-semibold text-zinc-100">Products</h1>
      {queryError && (
        <QueryErrorNotice
          error={queryError}
          label="Playbooks"
          onRetry={() => {
            void playbookQuery.refetch();
            if (!liveSnap) void snapshotQuery.refetch();
          }}
        />
      )}
      {isLoading ? (
        <p className="text-sm text-zinc-500">Loading…</p>
      ) : (
        <PlaybookPanel playbooks={playbooks} patterns={patterns} />
      )}
    </div>
  );
}
