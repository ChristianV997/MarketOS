import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// The font sizes added in tailwind.config.js. Without this list they are taken for
// text colours, and the real colour beside them drops them.
const twMerge = extendTailwindMerge({
  extend: {
    classGroups: {
      "font-size": [{
        text: [
          "display-lg", "display-lg-mobile", "headline-lg", "headline-md", "title-md", "title-sm",
          "body-md", "body-sm", "label-lg", "label-sm", "mono-lg", "mono-md", "mono-sm",
        ],
      }],
    },
  },
});

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function fmt(n: number | undefined | null, decimals = 2): string {
  if (n == null || isNaN(n)) return "—";
  return n.toFixed(decimals);
}

export function fmtPct(n: number | undefined | null): string {
  if (n == null || isNaN(n)) return "—";
  return `${(n * 100).toFixed(1)}%`;
}

export function fmtK(n: number | undefined | null): string {
  if (n == null || isNaN(n)) return "—";
  if (Math.abs(n) >= 1000) return `$${(n / 1000).toFixed(1)}k`;
  return `$${n.toFixed(0)}`;
}

export function fmtTs(ts: number): string {
  return new Date(ts).toLocaleTimeString("en-US", { hour12: false });
}

export function roasColor(roas: number): string {
  if (roas >= 2.0) return "text-emerald-400";
  if (roas >= 1.2) return "text-amber-400";
  return "text-red-400";
}

export function deltaColor(v: number): string {
  if (v > 0) return "text-emerald-400";
  if (v < 0) return "text-red-400";
  return "text-zinc-400";
}

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

/** Some reads answer 200 with `{error: "..."}` when the server could not build the answer. */
export function reportedError(data: unknown): string | null {
  return isRecord(data) && data.error ? String(data.error) : null;
}
