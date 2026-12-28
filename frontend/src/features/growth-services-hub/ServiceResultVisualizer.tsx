import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Download, FileJson, FileText } from "lucide-react";
import {
  formatServiceReportMarkdown,
  normalizeServiceResult,
  type GrowthServiceId,
} from "./contracts/serviceResults.ts";

function triggerDownload(filename: string, content: string, mime: string) {
  const blob = new Blob([content], { type: mime });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

export function ServiceResultVisualizer({
  serviceId,
  data,
}: {
  serviceId: GrowthServiceId;
  data: unknown;
}) {
  if (data == null) return null;
  const report = normalizeServiceResult(serviceId, data);

  return (
    <div className="space-y-4 rounded-xl border border-[#302F3E] bg-[#1F1F28] p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">
            {report.title} Report
          </span>
          <span className="rounded-full bg-[#413F82] px-2.5 py-0.5 font-mono text-[11px] text-[#E2DFFF]">
            {report.verdict}
          </span>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() =>
              triggerDownload(
                `marketos-${report.serviceId}.json`,
                JSON.stringify(report.raw, null, 2),
                "application/json",
              )
            }
            className="inline-flex items-center gap-1.5 rounded border border-[#302F3E] bg-[#2A2933] px-2.5 py-1 text-xs text-[#E4E1EE] hover:bg-[#35343E]"
          >
            <FileJson size={12} aria-hidden="true" />
            JSON
          </button>
          <button
            type="button"
            onClick={() =>
              triggerDownload(
                `marketos-${report.serviceId}.md`,
                formatServiceReportMarkdown(report),
                "text/markdown",
              )
            }
            className="inline-flex items-center gap-1.5 rounded bg-[#4F46E5] px-2.5 py-1 text-xs font-semibold text-white hover:bg-[#4D44E3]"
          >
            <FileText size={12} aria-hidden="true" />
            Markdown
          </button>
        </div>
      </div>

      {report.warnings.length > 0 && (
        <div
          role="status"
          className="rounded-lg border border-[#FBBF24]/30 bg-[#78350F]/40 p-3 text-xs text-[#FDE68A]"
        >
          <p className="font-semibold">Advisory warnings ({report.warnings.length})</p>
          <ul className="mt-1 list-disc space-y-0.5 pl-4">
            {report.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      {report.chartSeries.length > 0 && (
        <div className="rounded-lg border border-[#302F3E] bg-[#1B1B24] p-3">
          <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]">
            Server-Reported Numeric Metrics
          </p>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={report.chartSeries} layout="vertical" margin={{ left: 8, right: 16 }}>
              <XAxis type="number" tick={{ fontSize: 10, fill: "#918FA1" }} />
              <YAxis type="category" dataKey="name" width={130} tick={{ fontSize: 10, fill: "#C7C4D8" }} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "#35343E",
                  borderColor: "#302F3E",
                  color: "#E4E1EE",
                  fontSize: "11px",
                }}
              />
              <Bar dataKey="value" fill="#4F46E5" radius={[0, 3, 3, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {report.metrics.length > 0 && (
        <dl className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {report.metrics.map((m) => (
            <div
              key={m.label}
              className="flex items-center justify-between gap-2 rounded border border-[#302F3E] bg-[#1B1B24] px-3 py-2"
            >
              <dt className="truncate font-mono text-[11px] text-[#918FA1]">{m.label}</dt>
              <dd className="max-w-[200px] truncate text-right font-mono text-[11px] text-[#E4E1EE] tabular-nums">
                {m.value}
              </dd>
            </div>
          ))}
        </dl>
      )}

      <details className="rounded border border-[#302F3E] bg-[#0E0D16] p-3">
        <summary className="inline-flex cursor-pointer items-center gap-1.5 text-xs text-[#C3C0FF]">
          <Download size={12} aria-hidden="true" />
          Raw backend JSON payload
        </summary>
        <pre className="mt-2 max-h-72 overflow-auto font-mono text-[11px] text-[#C7C4D8]">
          {JSON.stringify(report.raw, null, 2)}
        </pre>
      </details>
    </div>
  );
}
