import { useRuntimeTasks } from "@/lib/api";
import { TaskInventoryPanel } from "@/components/TaskInventoryPanel";
import { QueryErrorNotice } from "@/components/OperatorUi";
import type { TaskInventory } from "@/types";

export default function Runtime() {
  const runtimeQuery = useRuntimeTasks();
  const { data, isLoading } = runtimeQuery;
  const inventory: TaskInventory | null = data ?? null;

  return (
    <div className="max-w-5xl mx-auto p-6 space-y-4">
      <h1 className="text-lg font-semibold text-zinc-100">Runtime</h1>
      {runtimeQuery.error && (
        <QueryErrorNotice
          error={runtimeQuery.error}
          label="Runtime task inventory"
          onRetry={() => { void runtimeQuery.refetch(); }}
        />
      )}
      {isLoading ? (
        <p className="text-sm text-zinc-500">Loading…</p>
      ) : (
        <TaskInventoryPanel inventory={inventory} />
      )}
    </div>
  );
}
