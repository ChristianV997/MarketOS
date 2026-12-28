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

/** "other" is a number whose unit the field name does not say; it is listed, never charted. */
export type ChartUnit = "money" | "percent" | "other";

/** `verdict` when the server answered but gave no verdict. */
export const NO_VERDICT = "no_verdict";

export interface NormalizedServiceReport {
  serviceId: GrowthServiceId;
  title: string;
  verdict: string;
  warnings: string[];
  metrics: MetricEntry[];
  chartSeries: { name: string; value: number; unit: ChartUnit }[];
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

function chartUnit(field: string): ChartUnit {
  // These two do not follow their suffix: the API sends both as fractions of 1.
  if (/_fee_pct$|contribution_margin$/.test(field)) return "other";
  if (/_pct$/.test(field)) return "percent";
  return /(cost|price|fee|cac|margin|loss|profit|revenue|spend|budget)$/.test(field) ? "money" : "other";
}

function listText(items: unknown[]): string {
  if (items.length === 0) return "none";
  if (items.some((item) => typeof item === "object" && item !== null)) {
    return `${items.length} item${items.length === 1 ? "" : "s"}, listed in the raw response`;
  }
  return items.map(String).join("; ");
}

/** Lists every field the server sent, so nothing goes missing without a trace. */
function readFields(obj: Record<string, unknown>, report: NormalizedServiceReport, prefix = ""): void {
  for (const [key, value] of Object.entries(obj)) {
    const label = prefix ? `${prefix}.${key}` : key;
    if (key === "warnings" && Array.isArray(value)) {
      for (const item of value) {
        const text = String(item ?? "").trim();
        if (text && !report.warnings.includes(text)) report.warnings.push(text);
      }
    } else if (Array.isArray(value)) {
      report.metrics.push({ label, value: listText(value) });
    } else if (isRecord(value)) {
      if (Object.keys(value).length === 0) report.metrics.push({ label, value: "none" });
      readFields(value, report, label);
    } else if (typeof value === "number") {
      report.metrics.push({ label, value: String(value), numeric: value });
      if (!/_at$/.test(key)) report.chartSeries.push({ name: label, value, unit: chartUnit(key) });
    } else {
      report.metrics.push({ label, value: value === "" ? "(empty)" : String(value) });
    }
  }
}

/**
 * The verdict, wherever this service puts it. `status` is not one: it says how far
 * the service module is built ("ready_for_client_service"), not how the run went.
 */
function readVerdict(root: Record<string, unknown>): string {
  const inside = (value: unknown, key: string) => (isRecord(value) ? value[key] : value);
  const found = [
    root.verdict,
    inside(root.decision, "decision"),
    isRecord(root.validation) ? root.validation.verdict : undefined,
    inside(root.recommendation, "status"),
  ].find((value) => typeof value === "string" && value.trim() !== "");
  return typeof found === "string" ? found : NO_VERDICT;
}

/**
 * Pure read-only normalizer for `/api/services/*` payloads.
 * Strictly surfaces server-computed values — performs zero economics or margin math.
 */
export function normalizeServiceResult(serviceId: GrowthServiceId, payload: unknown): NormalizedServiceReport {
  const report: NormalizedServiceReport = {
    serviceId,
    title: SERVICE_TITLES[serviceId],
    verdict: "no_data",
    warnings: [],
    metrics: [],
    chartSeries: [],
    raw: payload,
  };
  if (!isRecord(payload)) return report;

  const { result, ...rest } = payload;
  const root = isRecord(result) ? result : payload;
  report.verdict = readVerdict(root);
  readFields(root, report);
  if (root !== payload) readFields(rest, report);
  return report;
}

const tableCell = (value: string) => value.replace(/[\\|]/g, "\\$&").replace(/\s*\n\s*/g, " ");

export function formatServiceReportMarkdown(report: NormalizedServiceReport): string {
  const lines: string[] = [
    `# MarketOS Service Report — ${report.title}`,
    "",
    `- **Service:** \`${report.serviceId}\``,
    `- **Verdict:** ${report.verdict === NO_VERDICT ? "none given by the server" : `\`${report.verdict}\``}`,
    `- **Warnings:** ${report.warnings.length}`,
    "",
  ];
  if (report.warnings.length > 0) {
    lines.push("## Warnings", "");
    for (const w of report.warnings) lines.push(`- ${w}`);
    lines.push("");
  }
  if (report.metrics.length > 0) {
    lines.push("## Server-Reported Fields", "", "| Field | Value |", "| --- | --- |");
    for (const m of report.metrics) lines.push(`| \`${m.label}\` | ${tableCell(m.value)} |`);
    lines.push("");
  }
  lines.push("_Generated from offline/read-only backend advisory output. No live action authority._", "");
  return lines.join("\n");
}
