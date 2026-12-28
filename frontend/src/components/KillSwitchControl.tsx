interface Props {
  /** undefined until the status is known. */
  killed: boolean | undefined;
  /** Set on the server itself, which no request can clear. */
  localHalt: boolean;
  pending: boolean;
  failure: string | null;
  onStop: () => void;
  onResume: () => void;
}

/** The global kill switch. Stopping is one press; allowing spend again is confirmed by the caller. */
export function KillSwitchControl({ killed, localHalt, pending, failure, onStop, onResume }: Props) {
  return (
    <section aria-label="Kill switch" className="bg-[#111113] border border-white/[0.07] rounded-xl p-4 space-y-2">
      <p className="text-[11px] text-zinc-500 uppercase tracking-widest">Kill switch</p>
      {killed === true && localHalt ? (
        <p className="text-sm text-zinc-300">
          A local halt is set on the server (environment variable or file). It can't be turned off from here.
        </p>
      ) : killed === true ? (
        <button
          type="button"
          onClick={onResume}
          disabled={pending}
          className="px-3 py-1.5 text-xs rounded-lg border border-white/[0.12] text-zinc-200 hover:bg-white/[0.06] disabled:opacity-50"
        >
          Allow spend again
        </button>
      ) : (
        <button
          type="button"
          onClick={onStop}
          disabled={pending}
          className="px-3 py-1.5 text-xs rounded-lg bg-red-600 hover:bg-red-500 text-white disabled:opacity-50"
        >
          Stop new spend
        </button>
      )}
      <p className="text-xs text-zinc-500">
        The switch blocks new spend in this API server until it restarts. Campaigns already running keep spending, so
        pause those on the ad platform. A separately run orchestrator is not stopped.
      </p>
      {failure && (
        <p role="alert" className="text-xs text-red-300">{failure}</p>
      )}
    </section>
  );
}
