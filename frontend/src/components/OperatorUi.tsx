import React from "react";
import { ApiRequestError, describeStatus, isAccessRefusal } from "@/lib/apiRequest";
import { cn } from "@/lib/utils";

export function Card({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <div className={cn("bg-[#111113] border border-white/[0.07] rounded-xl", className)}>
      {children}
    </div>
  );
}

export function SectionHeader({ title, count }: { title: string; count?: number }) {
  return (
    <div className="px-4 py-3 border-b border-white/[0.06] flex items-center justify-between">
      <p className="text-[11px] text-zinc-500 uppercase tracking-widest">{title}</p>
      {count != null && <span className="text-xs text-zinc-600 font-mono">{count}</span>}
    </div>
  );
}

export function describeQueryFailure(error: unknown): string {
  if (error instanceof ApiRequestError) {
    if (error.status === 401) {
      return "Not signed in (401, not signed in). Sign in with an operator session token to load workspace data.";
    }
    if (error.status === 403) {
      return "Access denied (403, not permitted). Your current workspace role cannot view this surface.";
    }
    if (error.status === 503) {
      return "Service unavailable (503, service unavailable). The backend cannot verify this request right now.";
    }
    return `Backend request failed (HTTP ${describeStatus(error.status)}). Showing no fabricated fallback data.`;
  }
  return "No response from the backend. Showing no fabricated fallback data.";
}

export function QueryErrorNotice({
  error,
  label,
  onRetry,
}: {
  error: unknown;
  label?: string;
  onRetry?: () => void;
}) {
  if (!error) return null;
  const refusal = isAccessRefusal(error);
  return (
    <div
      role="alert"
      className={cn(
        "flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs",
        refusal
          ? "border-amber-500/30 bg-amber-500/10 text-amber-200"
          : "border-red-500/30 bg-red-500/10 text-red-200",
      )}
    >
      <p>
        {label ? <span className="font-medium">{label}: </span> : null}
        {describeQueryFailure(error)}
      </p>
      {onRetry ? (
        <button
          type="button"
          onClick={onRetry}
          className="rounded border border-white/15 bg-white/[0.06] px-2.5 py-1 text-[11px] text-zinc-100 hover:bg-white/[0.12] transition-colors"
        >
          Retry
        </button>
      ) : null}
    </div>
  );
}
