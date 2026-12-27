import { useEffect, useState } from "react";
import { OwnerPerformanceDashboardView } from "@/features/owner-performance/components/OwnerPerformanceDashboard";
import { useOwnerPerformance } from "@/features/owner-performance/hooks/useOwnerPerformance";
import { onAuthTokenProviderChange } from "@/lib/authToken";

/**
 * Operator route wrapper for `/operator/performance`.
 *
 * - Keeps live route probing opt-in by default (`probeServer = false`) so an
 *   unmounted `GET /api/owner/performance` is never polled automatically, while
 *   letting signed-in operators explicitly verify the server contract (401/403
 *   auth refusal, 404/503 unavailable, or `owner-performance-report-v1` data).
 * - Resets local state and remounts the view on sign-out or identity switch so
 *   no cached or demo view carries across workspace changes.
 */
export default function OwnerPerformancePage() {
  const [probeServer, setProbeServer] = useState(false);
  const [sessionEpoch, setSessionEpoch] = useState(0);
  const query = useOwnerPerformance({ enabled: probeServer });

  useEffect(() => {
    return onAuthTokenProviderChange(() => {
      setProbeServer(false);
      setSessionEpoch((value) => value + 1);
    });
  }, []);

  return (
    <div className="mx-auto max-w-7xl space-y-4 p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-zinc-800 bg-zinc-900/40 px-3 py-2.5 text-xs text-zinc-300">
        <span>
          Server contract: <code className="text-zinc-200">GET /api/owner/performance</code>{" "}
          (<code className="text-zinc-200">owner-performance-report-v1</code>, bearer-scoped, no client math).
        </span>
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            aria-pressed={probeServer}
            onClick={() => {
              if (probeServer) {
                void query.refetch();
              } else {
                setProbeServer(true);
              }
            }}
            className="min-h-[32px] rounded border border-indigo-400/40 bg-indigo-500/15 px-3 py-1 text-xs font-medium text-indigo-200 hover:bg-indigo-500/25 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400"
          >
            {probeServer ? "Refresh server report" : "Check server report"}
          </button>
          {probeServer && (
            <button
              type="button"
              onClick={() => setProbeServer(false)}
              className="min-h-[32px] rounded border border-zinc-700 px-2.5 py-1 text-xs text-zinc-300 hover:bg-zinc-800 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-indigo-400"
            >
              Stop probing
            </button>
          )}
        </div>
      </div>

      <OwnerPerformanceDashboardView
        key={sessionEpoch}
        allowDemo
        phase={query.phase}
        report={query.report}
        errorMessage={query.errorMessage}
        unavailableReason={query.unavailableReason}
        authMessage={query.authMessage}
        isStale={query.isStale}
        staleMessage={query.staleMessage}
      />
    </div>
  );
}
