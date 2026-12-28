import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Activity,
  Bot,
  Calculator,
  CheckCircle2,
  ClipboardCopy,
  Download,
  Palette,
  Radar,
  ShieldAlert,
  TrendingUp,
} from "lucide-react";
import {
  useAgents,
  useAlerts,
  useCampaignOverride,
  useCampaigns,
  useCapitalAllocation,
  useCreativeGrowth,
  useMacro,
  useOpportunities,
  usePortfolio,
  useProductAudit,
  useRiskStatus,
  useRuntimeTasks,
  useUnitEconomics,
} from "@/lib/api";
import { describeActionFailure } from "@/lib/apiRequest";
import { confirmCampaignAction } from "@/lib/confirmCampaignAction";
import { cn, fmt, isRecord, reportedError } from "@/lib/utils";
import { QueryErrorNotice } from "@/components/OperatorUi";

export const OPS_DECK_TABS = [
  { id: "overview", label: "Command Overview" },
  { id: "intel", label: "Intel & Rankings" },
  { id: "sales", label: "Sales & Campaigns" },
  { id: "inventory", label: "Inventory & Unit Economics" },
  { id: "approvals", label: "AI Agents & Approvals" },
  { id: "brand", label: "Brand & Content (Pomelli)" },
] as const;

export type OpsDeckTab = typeof OPS_DECK_TABS[number]["id"];

export type PermissionActionType = "launch_product" | "launch_campaign" | "scale_budget";

export interface PermissionRequestDraft {
  id: string;
  action_type: PermissionActionType;
  target: string;
  rationale: string;
  requested_budget_cap: number | null;
  status: "pending_human_approval";
  execution_authorized: false;
  approval_id: null;
  approved_by: null;
  created_at: string;
}

export interface PomelliBrandPackDraft {
  brand_name: string;
  source_url: string;
  voice_summary: string;
  target_audience: string;
  palette_hex: string[];
  campaign_hooks: string[];
  status: "draft";
  execution_authorized: false;
  created_at: string;
}

export function buildPermissionRequestDraft(input: {
  action_type: PermissionActionType;
  target: string;
  rationale: string;
  requested_budget_cap?: number | null;
}): PermissionRequestDraft {
  return {
    id: `req-${Date.now()}`,
    action_type: input.action_type,
    target: input.target.trim(),
    rationale: input.rationale.trim(),
    requested_budget_cap: input.requested_budget_cap ?? null,
    status: "pending_human_approval",
    execution_authorized: false,
    approval_id: null,
    approved_by: null,
    created_at: new Date().toISOString(),
  };
}

export function buildPomelliBrandPackDraft(input: {
  brand_name: string;
  source_url: string;
  voice_summary: string;
  target_audience: string;
  palette_hex: string;
  campaign_hooks: string;
}): PomelliBrandPackDraft {
  return {
    brand_name: input.brand_name.trim(),
    source_url: input.source_url.trim(),
    voice_summary: input.voice_summary.trim(),
    target_audience: input.target_audience.trim(),
    palette_hex: input.palette_hex
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean),
    campaign_hooks: input.campaign_hooks
      .split("\n")
      .map((s) => s.trim())
      .filter(Boolean),
    status: "draft",
    execution_authorized: false,
    created_at: new Date().toISOString(),
  };
}

function DeckCard({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <article className={cn("rounded-xl bg-surface-container-low border border-outline-variant p-gutter-lg", className)}>
      {children}
    </article>
  );
}

function downloadJson(filename: string, payload: unknown) {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

const cell = (value: unknown) => (value == null || value === "" ? "—" : String(value));

function valueRows(record: object, prefix = ""): [string, string][] {
  const plain: [string, string][] = [];
  const nested: [string, string][] = [];
  for (const [key, value] of Object.entries(record)) {
    const path = prefix + (Array.isArray(record) ? Number(key) + 1 : key);
    if (Array.isArray(value) && !value.some((item) => typeof item === "object" && item !== null)) {
      plain.push([path, value.map(cell).join(", ") || "none"]);
    } else if (typeof value === "object" && value !== null) {
      const rows = valueRows(value, `${path}.`);
      nested.push(...(rows.length ? rows : [[path, "none"] as [string, string]]));
    } else {
      plain.push([path, cell(value)]);
    }
  }
  return [...plain, ...nested];
}

/** Every value the server sent, one per row and uncut. The services API wraps its answer in `result`. */
function KeyValues({ data, className, rowClassName }: { data: unknown; className?: string; rowClassName?: string }) {
  if (!isRecord(data) || reportedError(data)) return null;
  const { result, ...rest } = data;
  return (
    <dl className={cn("space-y-1 text-body-sm max-h-[320px] overflow-auto", className)}>
      {valueRows(isRecord(result) ? { ...result, ...rest } : data).map(([k, v]) => (
        <div key={k} className={cn("flex justify-between gap-3", rowClassName)}>
          <dt className="text-outline font-mono text-[11px] wrap-anywhere">{k}</dt>
          <dd className="text-on-surface font-mono text-[11px] text-right wrap-anywhere">{v}</dd>
        </div>
      ))}
    </dl>
  );
}

interface ReadQuery {
  data: unknown;
  error: unknown;
  failureReason: unknown;
  refetch: () => unknown;
}

/**
 * The failure to show for a read. Each poll clears the query's own error while it asks
 * again, so the last failure is kept until an answer arrives.
 */
export function useReadFailure(query: ReadQuery): unknown {
  const last = useRef<unknown>(null);
  const unanswered = query.data === undefined;
  last.current = query.error ?? (unanswered ? query.failureReason ?? last.current : null);
  return last.current;
}

/** What a panel says besides its rows: the read failed, is still running, or returned nothing. */
export function ReadState({
  query,
  label,
  empty,
  className,
}: {
  query: ReadQuery;
  label: string;
  /** Said only once an answer has arrived. */
  empty?: React.ReactNode;
  className?: string;
}) {
  const failure = useReadFailure(query);
  if (failure) return <QueryErrorNotice error={failure} label={label} onRetry={() => void query.refetch()} />;
  const reported = reportedError(query.data);
  if (reported) {
    return <p role="alert" className="text-body-sm text-error">{label}: the server could not load this ({reported}).</p>;
  }
  if (query.data === undefined) return <p className={cn("text-outline text-body-sm", className)}>{label}: loading…</p>;
  return empty ? <p className={cn("text-outline text-body-sm", className)}>{empty}</p> : null;
}

export function OpsDeckTabBar({
  activeTab,
  onChange,
}: {
  activeTab: OpsDeckTab;
  onChange: (tab: OpsDeckTab) => void;
}) {
  return (
    <nav aria-label="Consolidated command views" className="overflow-x-auto">
      <div
        role="tablist"
        aria-label="MarketOS command modules"
        className="inline-flex min-w-max items-center gap-gutter-xs p-gutter-xs rounded-md bg-surface-container-lowest border border-outline-variant"
      >
        {OPS_DECK_TABS.map((t) => {
          const selected = activeTab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={selected}
              tabIndex={selected ? 0 : -1}
              onClick={() => onChange(t.id)}
              className={cn(
                "px-gutter-md py-gutter-xs rounded text-label-sm whitespace-nowrap transition-colors duration-state-change ease-state-change focus-visible:outline focus-visible:outline-2 focus-visible:outline-primary",
                selected
                  ? "bg-secondary-container text-on-secondary-container font-semibold"
                  : "text-on-surface-variant hover:text-on-surface hover:bg-surface-container",
              )}
            >
              {t.label}
            </button>
          );
        })}
      </div>
    </nav>
  );
}

export function IntelRankingsPanel() {
  const opportunities = useOpportunities();
  const oppData = opportunities.data;
  const macro = useMacro();
  const audit = useProductAudit();
  const [product, setProduct] = useState("");
  const [category, setCategory] = useState("general");
  const [price, setPrice] = useState("49");

  const rows: Record<string, unknown>[] = Array.isArray(oppData)
    ? oppData
    : Array.isArray(oppData?.opportunities)
      ? oppData.opportunities
      : [];

  return (
    <section aria-label="Intel and product rankings" className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md">
      <DeckCard className="lg:col-span-8 flex flex-col gap-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <div className="flex items-center gap-gutter-sm">
            <Radar size={16} className="text-primary" aria-hidden="true" />
            <h2 className="font-title text-title-md text-on-surface">Ranked Opportunities &amp; Markets</h2>
          </div>
          <div className="flex items-center gap-gutter-sm text-mono-sm font-mono">
            <Link to="/operator/research" className="text-primary hover:underline">Research Portfolio →</Link>
            <Link to="/operator/first-phase" className="text-primary hover:underline">First-Phase Cockpit →</Link>
          </div>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-outline-variant text-outline">
                {["Product / Niche", "Est. ROAS", "Score", "Confidence", "Calibration"].map((h) => (
                  <th key={h} scope="col" className="px-gutter-sm py-gutter-sm font-label text-[11px] uppercase tracking-wider">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {rows.slice(0, 15).map((r, i) => (
                <tr key={i} className="hover:bg-surface-container transition-colors duration-state-change">
                  <td className="px-gutter-sm py-gutter-sm font-body text-body-sm text-on-surface">
                    {String(r.product ?? r.name ?? r.title ?? "—")}
                  </td>
                  <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm text-outline">
                    {typeof r.corrected_roas === "number" ? `${fmt(r.corrected_roas)}×` : "—"}
                  </td>
                  <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm text-primary tabular-nums">
                    {typeof r.rank_score === "number" ? fmt(r.rank_score) : "—"}
                  </td>
                  <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm text-on-surface-variant tabular-nums">
                    {typeof r.confidence === "number" ? `${(r.confidence * 100).toFixed(0)}%` : String(r.confidence ?? "—")}
                  </td>
                  <td className="px-gutter-sm py-gutter-sm">
                    {typeof r.calibrated === "boolean" ? (
                      <span
                        className={cn(
                          "inline-flex px-2 py-0.5 rounded-full font-label text-[10px] uppercase",
                          r.calibrated
                            ? "bg-success-container text-on-success-container"
                            : "bg-warning-container text-on-warning-container",
                        )}
                      >
                        {r.calibrated ? "Calibrated" : "Not calibrated"}
                        {typeof r.calibration_records === "number" ? ` · ${r.calibration_records} records` : ""}
                      </span>
                    ) : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <ReadState
            query={opportunities}
            label="Opportunities"
            empty={rows.length === 0 && <>No ranked opportunities returned yet by <code>GET /opportunities</code>.</>}
            className="py-8 text-center"
          />
        </div>
      </DeckCard>

      <aside className="lg:col-span-4 flex flex-col gap-gutter-md">
        <DeckCard className="flex flex-col gap-gutter-md">
          <div>
            <h3 className="font-title text-title-md text-on-surface">AI Product Audit</h3>
            <p className="font-body text-body-sm text-on-surface-variant">
              Calls <code>POST /api/services/product-audit</code> (read-only assessment).
            </p>
          </div>
          <form
            className="flex flex-col gap-gutter-sm"
            onSubmit={(e) => {
              e.preventDefault();
              if (!product.trim()) return;
              audit.mutate({ product: product.trim(), category: category.trim() || "general", price: Number(price) || undefined });
            }}
          >
            <label className="flex flex-col gap-1">
              <span className="font-label text-[11px] uppercase text-outline">Product</span>
              <input
                value={product}
                onChange={(e) => setProduct(e.target.value)}
                placeholder="e.g. Solar camping lantern"
                className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm text-on-surface"
              />
            </label>
            <div className="grid grid-cols-2 gap-gutter-sm">
              <label className="flex flex-col gap-1">
                <span className="font-label text-[11px] uppercase text-outline">Category</span>
                <input
                  value={category}
                  onChange={(e) => setCategory(e.target.value)}
                  className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm text-on-surface"
                />
              </label>
              <label className="flex flex-col gap-1">
                <span className="font-label text-[11px] uppercase text-outline">Price ($)</span>
                <input
                  type="number"
                  step="0.01"
                  value={price}
                  onChange={(e) => setPrice(e.target.value)}
                  className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm font-mono text-on-surface"
                />
              </label>
            </div>
            <button
              type="submit"
              disabled={audit.isPending || !product.trim()}
              className="px-gutter-md py-gutter-sm rounded bg-primary-container text-on-primary-container font-label text-label-lg disabled:opacity-40"
            >
              {audit.isPending ? "Auditing…" : "Run Product Audit"}
            </button>
          </form>
          {audit.isError && <p role="alert" className="text-body-sm text-error">{describeActionFailure(audit.error)}</p>}
          {audit.data && (
            <KeyValues data={audit.data} className="rounded bg-surface-container border border-outline-variant p-gutter-sm" />
          )}
        </DeckCard>

        <DeckCard className="flex flex-col gap-gutter-xs">
          <span className="font-label text-[11px] uppercase text-outline">Macro Context</span>
          <KeyValues data={macro.data} />
          <ReadState query={macro} label="Macro context" />
        </DeckCard>
      </aside>
    </section>
  );
}

export function SalesCampaignsPanel() {
  const campaignsQuery = useCampaigns();
  const campaignsData = campaignsQuery.data;
  const portfolio = usePortfolio();
  const alloc = useCapitalAllocation();
  const override = useCampaignOverride();

  const campaigns: Record<string, unknown>[] = Array.isArray(campaignsData)
    ? campaignsData
    : Array.isArray(campaignsData?.campaigns)
      ? campaignsData.campaigns
      : [];
  const hasSamples = campaigns.some((c) => Boolean(c.sample));

  return (
    <section aria-label="Sales and campaigns" className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md">
      <DeckCard className="lg:col-span-8 flex flex-col gap-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <div className="flex items-center gap-gutter-sm">
            <TrendingUp size={16} className="text-success" aria-hidden="true" />
            <h2 className="font-title text-title-md text-on-surface">
              {hasSamples ? "Sample Campaigns" : "Sales & Campaign Results"}
            </h2>
            {hasSamples && (
              <span className="px-2 py-0.5 rounded-full bg-warning-container text-on-warning-container font-label text-[10px] uppercase">
                Sample data
              </span>
            )}
          </div>
          <div className="flex items-center gap-gutter-sm text-mono-sm font-mono">
            <Link to="/campaigns" className="text-primary hover:underline">Full Campaigns →</Link>
            <Link to="/operator/performance" className="text-primary hover:underline">Owner Performance →</Link>
          </div>
        </div>
        {override.isError && <p role="alert" className="text-body-sm text-error">{describeActionFailure(override.error)}</p>}
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-outline-variant text-outline">
                {["Campaign", "ROAS", "Spend", "Revenue", "Status", "Controls"].map((h) => (
                  <th key={h} scope="col" className="px-gutter-sm py-gutter-sm font-label text-[11px] uppercase tracking-wider">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-outline-variant">
              {campaigns.slice(0, 12).map((c, i) => {
                const id = String(c.campaign_id ?? c.id ?? `row-${i}`);
                return (
                  <tr key={id} className="hover:bg-surface-container transition-colors duration-state-change">
                    <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm text-on-surface">
                      {id}
                      {Boolean(c.sample) && <span className="ml-2 text-[10px] text-warning">(sample)</span>}
                    </td>
                    <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm text-success tabular-nums">
                      {typeof c.roas === "number" ? `${fmt(c.roas)}×` : "—"}
                    </td>
                    <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm text-on-surface-variant tabular-nums">
                      {typeof c.spend === "number" ? `$${c.spend.toFixed(2)}` : "—"}
                    </td>
                    <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm text-on-surface tabular-nums">
                      {typeof c.revenue === "number" ? `$${c.revenue.toFixed(2)}` : "—"}
                    </td>
                    <td className="px-gutter-sm py-gutter-sm font-mono text-mono-sm text-primary">
                      {String(c.status ?? "—")}
                    </td>
                    <td className="px-gutter-sm py-gutter-sm flex gap-1">
                      <button
                        type="button"
                        disabled={override.isPending}
                        onClick={() => override.mutate({ id, action: "hold" })}
                        className="px-2 py-1 rounded bg-surface-container-high border border-outline-variant text-[11px] text-on-surface"
                      >
                        Hold
                      </button>
                      <button
                        type="button"
                        disabled={override.isPending}
                        onClick={() => confirmCampaignAction("kill", id, () => override.mutate({ id, action: "kill" }))}
                        className="px-2 py-1 rounded bg-error-container text-on-error-container text-[11px]"
                      >
                        Stop
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
          <ReadState
            query={campaignsQuery}
            label="Campaigns"
            empty={campaigns.length === 0 && <>No campaign rows returned yet by <code>GET /campaigns</code>.</>}
            className="py-8 text-center"
          />
        </div>
      </DeckCard>

      <aside className="lg:col-span-4 flex flex-col gap-gutter-md">
        <DeckCard className="flex flex-col gap-gutter-sm">
          <h3 className="font-title text-title-md text-on-surface">Portfolio Snapshot</h3>
          <KeyValues data={portfolio.data} />
          <ReadState query={portfolio} label="Portfolio" />
        </DeckCard>
        <DeckCard className="flex flex-col gap-gutter-sm">
          <h3 className="font-title text-title-md text-on-surface">Capital Allocation</h3>
          <KeyValues data={alloc.data} />
          <ReadState query={alloc} label="Capital allocation" />
        </DeckCard>
      </aside>
    </section>
  );
}

export function InventoryEconomicsPanel() {
  const unitEcon = useUnitEconomics();
  const riskStatus = useRiskStatus();
  const alertsQuery = useAlerts();
  const alertsData = alertsQuery.data;

  const [product, setProduct] = useState("");
  const [cost, setCost] = useState("14.5");
  const [price, setPrice] = useState("49");
  const [shipping, setShipping] = useState("4.5");
  const [geo, setGeo] = useState("US");

  const alerts: Record<string, unknown>[] = Array.isArray(alertsData)
    ? alertsData
    : Array.isArray(alertsData?.alerts)
      ? alertsData.alerts
      : [];

  return (
    <section aria-label="Inventory and unit economics" className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md">
      <DeckCard className="lg:col-span-7 flex flex-col gap-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <div className="flex items-center gap-gutter-sm">
            <Calculator size={16} className="text-primary" aria-hidden="true" />
            <h2 className="font-title text-title-md text-on-surface">Canonical Unit Economics (Server-Computed)</h2>
          </div>
          <span className="px-2 py-0.5 rounded-full bg-success-container text-on-success-container font-label text-[10px] uppercase">
            backend.economics.kernel
          </span>
        </div>
        <p className="font-body text-body-sm text-on-surface-variant">
          All margin, break-even, and contribution calculations execute strictly on the backend kernel via{" "}
          <code>POST /api/services/unit-economics</code>. No economics formulas run in the browser.
        </p>

        <form
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-gutter-sm"
          onSubmit={(e) => {
            e.preventDefault();
            if (!product.trim()) return;
            unitEcon.mutate({
              product: product.trim(),
              cost: Number(cost),
              price: Number(price),
              shipping: Number(shipping) || 0,
              geo: geo.trim() || "US",
            });
          }}
        >
          <label className="sm:col-span-2 lg:col-span-3 flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase text-outline">Product / SKU</span>
            <input
              value={product}
              onChange={(e) => setProduct(e.target.value)}
              placeholder="e.g. Ergonomic desk cable tray"
              className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase text-outline">Unit Cost ($)</span>
            <input
              type="number"
              step="0.01"
              value={cost}
              onChange={(e) => setCost(e.target.value)}
              className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm font-mono text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase text-outline">Retail Price ($)</span>
            <input
              type="number"
              step="0.01"
              value={price}
              onChange={(e) => setPrice(e.target.value)}
              className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm font-mono text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase text-outline">Shipping ($)</span>
            <input
              type="number"
              step="0.01"
              value={shipping}
              onChange={(e) => setShipping(e.target.value)}
              className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm font-mono text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase text-outline">Geo</span>
            <input
              value={geo}
              onChange={(e) => setGeo(e.target.value)}
              className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm font-mono text-on-surface"
            />
          </label>
          <div className="sm:col-span-2 flex items-end">
            <button
              type="submit"
              disabled={unitEcon.isPending || !product.trim()}
              className="px-gutter-md py-gutter-sm rounded bg-primary-container text-on-primary-container font-label text-label-lg disabled:opacity-40"
            >
              {unitEcon.isPending ? "Calculating…" : "Compute Unit Economics"}
            </button>
          </div>
        </form>

        {unitEcon.isError && <p role="alert" className="text-body-sm text-error">{describeActionFailure(unitEcon.error)}</p>}
        {unitEcon.data && (
          <KeyValues
            data={unitEcon.data}
            className="rounded bg-surface-container border border-outline-variant p-gutter-md grid grid-cols-1 sm:grid-cols-2 gap-2 space-y-0"
            rowClassName="border-b border-outline-variant/50 pb-1"
          />
        )}
      </DeckCard>

      <aside className="lg:col-span-5 flex flex-col gap-gutter-md">
        <DeckCard className="flex flex-col gap-gutter-sm">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-gutter-sm">
              <ShieldAlert size={16} className="text-warning" aria-hidden="true" />
              <h3 className="font-title text-title-md text-on-surface">Risk &amp; Inventory Guardrails</h3>
            </div>
            <Link to="/risk" className="font-mono text-mono-sm text-primary hover:underline">Open Risk →</Link>
          </div>
          <KeyValues data={riskStatus.data} />
          <ReadState query={riskStatus} label="Risk status" />
        </DeckCard>

        <DeckCard className="flex flex-col gap-gutter-sm">
          <div className="flex items-center gap-gutter-sm">
            <Activity size={16} className="text-error" aria-hidden="true" />
            <h3 className="font-title text-title-md text-on-surface">Active Alerts</h3>
          </div>
          <div className="space-y-2 max-h-[200px] overflow-auto">
            {alerts.slice(0, 8).map((a, i) => (
              <div key={i} className="rounded bg-surface-container border border-outline-variant p-2 text-body-sm text-on-surface">
                {String(a.message ?? a.type ?? JSON.stringify(a)).slice(0, 140)}
              </div>
            ))}
            <ReadState query={alertsQuery} label="Alerts" empty={alerts.length === 0 && "No active alerts."} />
          </div>
        </DeckCard>
      </aside>
    </section>
  );
}

export function AgentsApprovalsPanel() {
  const agents = useAgents();
  const agentsData = agents.data;
  const tasksQuery = useRuntimeTasks();
  const tasksData = tasksQuery.data;

  const [actionType, setActionType] = useState<PermissionActionType>("launch_product");
  const [target, setTarget] = useState("");
  const [rationale, setRationale] = useState("");
  const [budgetCap, setBudgetCap] = useState("");
  const [requests, setRequests] = useState<PermissionRequestDraft[]>([]);
  const [copy, setCopy] = useState<{ id: string; ok: boolean } | null>(null);

  const tasks: Record<string, unknown>[] = Array.isArray(tasksData)
    ? tasksData
    : Array.isArray(tasksData?.tasks)
      ? tasksData.tasks
      : [];

  return (
    <section aria-label="AI agents and approval requests" className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md">
      <DeckCard className="lg:col-span-6 flex flex-col gap-gutter-md">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-gutter-sm">
            <Bot size={16} className="text-primary" aria-hidden="true" />
            <h2 className="font-title text-title-md text-on-surface">AI Agent Hierarchy &amp; Tasks</h2>
          </div>
          <Link to="/runtime" className="font-mono text-mono-sm text-primary hover:underline">Runtime →</Link>
        </div>
        <div className="rounded bg-surface-container border border-outline-variant p-gutter-sm space-y-1">
          <KeyValues data={agentsData?.risk_status ?? agentsData} />
          <ReadState query={agents} label="Agents" />
        </div>
        <div className="space-y-1">
          <span className="font-label text-[11px] uppercase text-outline">Runtime Tasks{tasksData && !reportedError(tasksData) ? ` (${tasks.length})` : ""}</span>
          <div className="space-y-1 max-h-[180px] overflow-auto">
            {tasks.slice(0, 8).map((t, i) => (
              <div key={i} className="rounded bg-surface-container border border-outline-variant px-3 py-2 flex justify-between gap-2 text-body-sm">
                <span className="text-on-surface truncate">{String(t.name ?? t.task ?? t.id ?? `task-${i}`)}</span>
                <span className="font-mono text-mono-sm text-primary shrink-0">{String(t.last_status ?? "—")}</span>
              </div>
            ))}
            <ReadState query={tasksQuery} label="Runtime tasks" empty={tasks.length === 0 && "No runtime tasks registered."} />
          </div>
        </div>
      </DeckCard>

      <DeckCard className="lg:col-span-6 flex flex-col gap-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <div>
            <h2 className="font-title text-title-md text-on-surface">Permission Request Queue (Offline Draft)</h2>
            <p className="font-body text-body-sm text-on-surface-variant">
              Prepares structured requests for launching products, campaigns, or budget scaling. Execution stays blocked (
              <code>execution_authorized: false</code>) until human approval.
            </p>
          </div>
          <Link to="/operator/approval-ledger" className="font-mono text-mono-sm text-primary hover:underline">
            Approval Ledger →
          </Link>
        </div>

        <form
          className="flex flex-col gap-gutter-sm"
          onSubmit={(e) => {
            e.preventDefault();
            if (!target.trim()) return;
            const draft = buildPermissionRequestDraft({
              action_type: actionType,
              target,
              rationale,
              requested_budget_cap: budgetCap ? Number(budgetCap) : null,
            });
            setRequests((prev) => [draft, ...prev]);
            setTarget("");
            setRationale("");
            setBudgetCap("");
          }}
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-sm">
            <label className="flex flex-col gap-1">
              <span className="font-label text-[11px] uppercase text-outline">Action Type</span>
              <select
                value={actionType}
                onChange={(e) => setActionType(e.target.value as PermissionActionType)}
                className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm text-on-surface"
              >
                <option value="launch_product">Launch new product</option>
                <option value="launch_campaign">Launch ad campaign</option>
                <option value="scale_budget">Scale campaign budget</option>
              </select>
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-[11px] uppercase text-outline">Budget Cap ($)</span>
              <input
                type="number"
                step="1"
                value={budgetCap}
                onChange={(e) => setBudgetCap(e.target.value)}
                placeholder="Optional cap"
                className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm font-mono text-on-surface"
              />
            </label>
          </div>
          <label className="flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase text-outline">Target Product / Campaign</span>
            <input
              value={target}
              onChange={(e) => setTarget(e.target.value)}
              placeholder="e.g. Solar Camping Lantern Pro — US test"
              className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase text-outline">Evidence &amp; Rationale</span>
            <textarea
              rows={2}
              value={rationale}
              onChange={(e) => setRationale(e.target.value)}
              placeholder="Link backend unit-economics check, supplier feasibility, and test plan"
              className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm text-on-surface"
            />
          </label>
          <button
            type="submit"
            disabled={!target.trim()}
            className="self-start px-gutter-md py-gutter-sm rounded bg-primary-container text-on-primary-container font-label text-label-lg disabled:opacity-40"
          >
            Queue Permission Request Draft
          </button>
        </form>

        <div className="space-y-2 max-h-[220px] overflow-auto">
          {requests.map((r) => (
            <div key={r.id} className="rounded bg-surface-container border border-outline-variant p-gutter-sm flex flex-col gap-1">
              <div className="flex items-center justify-between gap-2">
                <span className="font-title text-title-sm text-on-surface">
                  {r.action_type} · {r.target}
                </span>
                <span className="px-2 py-0.5 rounded-full bg-warning-container text-on-warning-container font-label text-[10px] uppercase">
                  pending_human_approval
                </span>
              </div>
              <p className="font-mono text-[11px] text-outline">
                execution_authorized: false
                {r.requested_budget_cap != null ? ` · cap $${r.requested_budget_cap}` : ""}
              </p>
              <div className="flex gap-2 pt-1">
                <button
                  type="button"
                  onClick={async () => {
                    try {
                      await navigator.clipboard.writeText(JSON.stringify(r, null, 2));
                      setCopy({ id: r.id, ok: true });
                    } catch {
                      setCopy({ id: r.id, ok: false }); // blocked, or no clipboard on this page
                    }
                  }}
                  className="inline-flex items-center gap-1 px-2 py-1 rounded bg-surface-container-high border border-outline-variant text-[11px] text-on-surface"
                >
                  {copy?.id === r.id && copy.ok ? <CheckCircle2 size={12} /> : <ClipboardCopy size={12} />}
                  {copy?.id !== r.id ? "Copy JSON" : copy.ok ? "Copied" : "Copy failed"}
                </button>
                <button
                  type="button"
                  onClick={() => downloadJson(`${r.id}.json`, r)}
                  className="inline-flex items-center gap-1 px-2 py-1 rounded bg-surface-container-high border border-outline-variant text-[11px] text-on-surface"
                >
                  <Download size={12} />
                  Export Draft
                </button>
              </div>
            </div>
          ))}
          {requests.length === 0 && (
            <p className="text-outline text-body-sm">No permission request drafts queued in this session.</p>
          )}
        </div>
      </DeckCard>
    </section>
  );
}

export function BrandPomelliPanel() {
  const creativeGrowth = useCreativeGrowth();
  const [brandName, setBrandName] = useState("MarketOS");
  const [sourceUrl, setSourceUrl] = useState("");
  const [voiceSummary, setVoiceSummary] = useState("");
  const [targetAudience, setTargetAudience] = useState("");
  const [paletteHex, setPaletteHex] = useState("#13121B, #4F46E5, #34D399");
  const [campaignHooks, setCampaignHooks] = useState("");
  const [product, setProduct] = useState("");
  const [draft, setDraft] = useState<PomelliBrandPackDraft | null>(null);

  return (
    <section aria-label="Brand and content Pomelli hub" className="grid grid-cols-1 lg:grid-cols-12 gap-gutter-md">
      <DeckCard className="lg:col-span-7 flex flex-col gap-gutter-md">
        <div className="flex flex-wrap items-center justify-between gap-gutter-sm">
          <div className="flex items-center gap-gutter-sm">
            <Palette size={16} className="text-primary" aria-hidden="true" />
            <h2 className="font-title text-title-md text-on-surface">Pomelli Brand &amp; Campaign Pack (Offline Draft)</h2>
          </div>
          <span className="px-2 py-0.5 rounded-full bg-secondary-container text-on-secondary-container font-label text-[10px] uppercase">
            status: draft
          </span>
        </div>
        <p className="font-body text-body-sm text-on-surface-variant">
          Import brand identity, color tokens, audience positioning, and ad hooks generated in Google Labs Pomelli as
          reusable planning drafts (<code>execution_authorized: false</code>).
        </p>

        <form
          className="flex flex-col gap-gutter-sm"
          onSubmit={(e) => {
            e.preventDefault();
            setDraft(
              buildPomelliBrandPackDraft({
                brand_name: brandName,
                source_url: sourceUrl,
                voice_summary: voiceSummary,
                target_audience: targetAudience,
                palette_hex: paletteHex,
                campaign_hooks: campaignHooks,
              }),
            );
          }}
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-gutter-sm">
            <label className="flex flex-col gap-1">
              <span className="font-label text-[11px] uppercase text-outline">Brand Name</span>
              <input
                value={brandName}
                onChange={(e) => setBrandName(e.target.value)}
                className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm text-on-surface"
              />
            </label>
            <label className="flex flex-col gap-1">
              <span className="font-label text-[11px] uppercase text-outline">Palette Hex Codes</span>
              <input
                value={paletteHex}
                onChange={(e) => setPaletteHex(e.target.value)}
                className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm font-mono text-on-surface"
              />
            </label>
          </div>
          <label className="flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase text-outline">Pomelli Source URL</span>
            <input
              value={sourceUrl}
              onChange={(e) => setSourceUrl(e.target.value)}
              placeholder="Link to your Pomelli brand page"
              className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm font-mono text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase text-outline">Brand Voice &amp; Positioning</span>
            <input
              value={voiceSummary}
              onChange={(e) => setVoiceSummary(e.target.value)}
              placeholder="e.g. Direct, telemetry-backed, calm operational tone"
              className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase text-outline">Target Audience</span>
            <input
              value={targetAudience}
              onChange={(e) => setTargetAudience(e.target.value)}
              placeholder="e.g. Growth engineers and e-commerce operators"
              className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm text-on-surface"
            />
          </label>
          <label className="flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase text-outline">Campaign Hooks (one per line)</span>
            <textarea
              rows={3}
              value={campaignHooks}
              onChange={(e) => setCampaignHooks(e.target.value)}
              placeholder="Paste campaign angles or headlines from Pomelli"
              className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm text-on-surface"
            />
          </label>
          <div className="flex flex-wrap gap-2">
            <button
              type="submit"
              className="px-gutter-md py-gutter-sm rounded bg-primary-container text-on-primary-container font-label text-label-lg"
            >
              Build Brand Pack Draft
            </button>
            {draft && (
              <button
                type="button"
                onClick={() => downloadJson("pomelli-brand-pack-draft.json", draft)}
                className="inline-flex items-center gap-1 px-gutter-md py-gutter-sm rounded bg-surface-container-high border border-outline-variant text-label-lg text-on-surface"
              >
                <Download size={14} />
                Export Draft JSON
              </button>
            )}
          </div>
        </form>
        {draft && (
          <div className="rounded bg-surface-container border border-outline-variant p-gutter-sm space-y-2">
            <div className="flex flex-wrap gap-2">
              {draft.palette_hex.map((hex) => (
                <span key={hex} className="inline-flex items-center gap-1.5 px-2 py-1 rounded bg-surface-container-high text-mono-sm font-mono text-on-surface">
                  <span className="w-3 h-3 rounded-full border border-outline-variant" style={{ backgroundColor: hex }} />
                  {hex}
                </span>
              ))}
            </div>
            <p className="font-mono text-[11px] text-outline">
              status: {draft.status} · execution_authorized: {String(draft.execution_authorized)} · {draft.campaign_hooks.length} hooks
            </p>
          </div>
        )}
      </DeckCard>

      <DeckCard className="lg:col-span-5 flex flex-col gap-gutter-md">
        <div>
          <h3 className="font-title text-title-md text-on-surface">AI Creative Growth Generator</h3>
          <p className="font-body text-body-sm text-on-surface-variant">
            Calls <code>POST /api/services/creative-growth</code> for angles, hooks, and draft creatives.
          </p>
        </div>
        <form
          className="flex flex-col gap-gutter-sm"
          onSubmit={(e) => {
            e.preventDefault();
            if (!product.trim()) return;
            creativeGrowth.mutate({ product: product.trim() });
          }}
        >
          <label className="flex flex-col gap-1">
            <span className="font-label text-[11px] uppercase text-outline">Product</span>
            <input
              value={product}
              onChange={(e) => setProduct(e.target.value)}
              placeholder="e.g. Solar camping lantern"
              className="rounded bg-surface-container border border-outline-variant px-3 py-2 text-body-sm text-on-surface"
            />
          </label>
          <button
            type="submit"
            disabled={creativeGrowth.isPending || !product.trim()}
            className="self-start px-gutter-md py-gutter-sm rounded bg-primary-container text-on-primary-container font-label text-label-lg disabled:opacity-40"
          >
            {creativeGrowth.isPending ? "Generating…" : "Generate Creative Brief"}
          </button>
        </form>
        {creativeGrowth.isError && (
          <p role="alert" className="text-body-sm text-error">{describeActionFailure(creativeGrowth.error)}</p>
        )}
        {creativeGrowth.data && (
          <KeyValues data={creativeGrowth.data} className="rounded bg-surface-container border border-outline-variant p-gutter-sm" />
        )}
        <div className="pt-2 border-t border-outline-variant flex gap-3 text-mono-sm font-mono">
          <Link to="/creatives" className="text-primary hover:underline">Creatives →</Link>
          <Link to="/operator/consulting-research" className="text-primary hover:underline">Consulting Research →</Link>
        </div>
      </DeckCard>
    </section>
  );
}
