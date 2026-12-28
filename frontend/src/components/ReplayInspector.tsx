import { useMemo } from "react";

import { useRuntimeStore } from "../runtimeStore";

export function ReplayInspector() {
  const events = useRuntimeStore((state) => state.events);

  const replayHashes = useMemo(() => {
    const counts = new Map<string, number>();

    events.forEach((event) => {
      const hash = String(event.replay_hash || "");

      if (!hash) {
        return;
      }

      counts.set(hash, (counts.get(hash) || 0) + 1);
    });

    return [...counts.entries()]
      .map(([hash, count]) => ({ hash, count }))
      .sort((a, b) => b.count - a.count)
      .slice(0, 8);
  }, [events]);

  return (
    <div className="rounded-xl border border-[#302F3E] bg-[#1B1B24] p-5">
      <div className="mb-5 flex items-center justify-between">
        <div>
          <div className="text-lg font-semibold text-[#E4E1EE]">
            Replay Inspector
          </div>

          <div className="mt-1 text-sm text-[#918FA1]">
            deterministic lineage diagnostics
          </div>
        </div>

        <div className="font-mono text-sm text-[#C3C0FF] tabular-nums">
          {replayHashes.length} active
        </div>
      </div>

      <div className="space-y-3">
        {replayHashes.length === 0 && (
          <div className="rounded border border-[#302F3E] bg-[#1F1F28] p-4 text-sm text-[#918FA1]">
            waiting for replay lineage
          </div>
        )}

        {replayHashes.map((item) => (
          <div
            key={item.hash}
            className="rounded-lg border border-[#302F3E] bg-[#1F1F28] p-3"
          >
            <div className="flex items-center justify-between gap-3">
              <div className="max-w-[280px] break-all font-mono text-xs text-[#E4E1EE]">
                {item.hash}
              </div>

              <div className="font-mono text-sm font-medium text-[#C3C0FF] tabular-nums">
                {item.count}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
