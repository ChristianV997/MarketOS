export type GrowthServiceId =
  | "digital_product"
  | "sales_automation"
  | "profit_stack_advisor"
  | "customer_intelligence"
  | "ecommerce_operator"
  | "unit_economics"
  | "product_audit"
  | "creative_growth";

export interface MetricEntry {
  label: string;
  value: string;
  numeric?: number;
}

export interface NormalizedServiceReport {
  serviceId: GrowthServiceId;
  title: string;
  verdict: string;
  warnings: string[];
  metrics: MetricEntry[];
  chartSeries: { name: string; value: number }[];
  raw: unknown;
}

const SERVICE_TITLES: Record<GrowthServiceId, string> = {
  digital_product: "Digital Products",
  sales_automation: "Sales Automation",
  profit_stack_advisor: "Profit Stack Advisor",
  customer_intelligence: "Customer Intelligence",
  ecommerce_operator: "E-commerce Operator",
  unit_economics: "Unit Economics",
  product_audit: "Product Audit",
  creative_growth: "Creative Growth",
};

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function collectWarnings(obj: Record<string, unknown>): string[] {
  const seen = new Set<string>();
  const sources: unknown[] = [obj.warnings, isRecord(obj.result) ? obj.result.warnings : undefined];
  for (const src of sources) {
    if (Array.isArray(src)) {
      for (const item of src) {
        const text = String(item ?? "").trim();
        if (text) seen.add(text);
      }
    }
  }
  return [...seen];
}

function flattenPrimitives(
  obj: Record<string, unknown>,
  prefix = "",
  limit = 16,
  out: MetricEntry[] = [],
  chart: { name: string; value: number }[] = [],
): { metrics: MetricEntry[]; chartSeries: { name: string; value: number }[] } {
  for (const [key, value] of Object.entries(obj)) {
    if (out.length >= limit) break;
    if (key === "warnings" || key === "raw_payload") continue;
    const label = prefix ? `${prefix}.${key}` : key;
    if (typeof value === "number" && Number.isFinite(value)) {
      out.push({ label, value: Number.isInteger(value) ? String(value) : value.toFixed(4), numeric: value });
      if (chart.length < 8) {
        chart.push({ name: label.slice(0, 24), value });
      }
    } else if (typeof value === "string" || typeof value === "boolean") {
      out.push({ label, value: String(value).slice(0, 120) });
    } else if (isRecord(value) && prefix.split(".").length < 2) {
      flattenPrimitives(value, label, limit, out, chart);
    }
  }
  return { metrics: out, chartSeries: chart };
}

/**
 * Pure read-only normalizer for `/api/services/*` payloads.
 * Strictly surfaces server-computed values — performs zero economics or margin math.
 */
export function normalizeServiceResult(serviceId: GrowthServiceId, payload: unknown): NormalizedServiceReport {
  const title = SERVICE_TITLES[serviceId];
  if (!isRecord(payload)) {
    return {
      serviceId,
      title,
      verdict: "no_data",
      warnings: [],
      metrics: [],
      chartSeries: [],
      raw: payload,
    };
  }

  const root = isRecord(payload.result) ? payload.result : payload;
  const warnings = collectWarnings(payload);
  const explicitVerdict =
    root.verdict ?? root.status ?? root.decision ?? payload.status ?? (warnings.length > 0 ? "no_verdict" : "ok");
  const { metrics, chartSeries } = flattenPrimitives(root);

  return {
    serviceId,
    title,
    verdict: String(explicitVerdict),
    warnings,
    metrics,
    chartSeries,
    raw: payload,
  };
}

export function formatServiceReportMarkdown(report: NormalizedServiceReport): string {
  const lines: string[] = [
    `# MarketOS Service Report — ${report.title}`,
    "",
    `- **Service:** \`${report.serviceId}\``,
    `- **Verdict / Status:** \`${report.verdict}\``,
    `- **Warnings:** ${report.warnings.length}`,
    "",
  ];
  if (report.warnings.length > 0) {
    lines.push("## Warnings", "");
    for (const w of report.warnings) lines.push(`- ${w}`);
    lines.push("");
  }
  if (report.metrics.length > 0) {
    lines.push("## Server-Reported Metrics", "", "| Field | Value |", "| --- | --- |");
    for (const m of report.metrics) lines.push(`| \`${m.label}\` | ${m.value} |`);
    lines.push("");
  }
  lines.push("_Generated from offline/read-only backend advisory output. No live action authority._", "");
  return lines.join("\n");
}
