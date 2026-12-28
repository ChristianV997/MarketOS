import { useEffect, useState } from "react";
import {
  useUnitEconomics, useEcommerceOperator, useProductAudit,
  useCreativeGrowth, useCustomerIntelligence, useDigitalProduct, useSalesAutomation,
  useProfitStackAdvisor,
} from "@/lib/api";
import { describeActionFailure } from "@/lib/apiRequest";
import { onAuthTokenProviderChange } from "@/lib/authToken";
import { Card } from "@/components/OperatorUi";
import { captureEvent } from "@/lib/posthog";
import { ServiceResultVisualizer, type GrowthServiceId } from "@/features/growth-services-hub";

function ServiceCard({ children }: { children: React.ReactNode }) {
  return <Card className="p-4">{children}</Card>;
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block space-y-1">
      <span className="text-[11px] text-zinc-500 uppercase tracking-widest">{label}</span>
      {children}
    </label>
  );
}

const inputCls = "w-full bg-[#0a0a0b] border border-white/[0.08] rounded-lg px-2.5 py-1.5 text-sm text-zinc-200 focus:outline-none focus:border-indigo-500/50";

function RawResult({ result }: { result: unknown }) {
  if (result == null) return null;
  const record = typeof result === "object" ? (result as Record<string, unknown>) : null;
  const dryRun = record?.dry_run === true || (typeof record?.result === "object" && (record.result as Record<string, unknown> | null)?.dry_run === true);
  const status = typeof record?.status === "string" ? record.status : null;
  return (
    <div className="mt-3 space-y-1.5">
      <div className="flex flex-wrap items-center gap-2 text-[10px]">
        <span className="rounded border border-sky-500/30 bg-sky-500/10 px-1.5 py-0.5 text-sky-300">
          {dryRun ? "dry-run · no external action" : "server response"}
        </span>
        {status && (
          <span className="rounded border border-white/10 bg-white/[0.04] px-1.5 py-0.5 font-mono text-zinc-300">
            status: {status}
          </span>
        )}
      </div>
      <pre className="bg-black/40 border border-white/[0.06] rounded-lg p-3 text-[11px] text-zinc-300 overflow-x-auto max-h-96">
        {JSON.stringify(result, null, 2)}
      </pre>
    </div>
  );
}

/** The report names its service in its title and exports, so each form has its own panel. */
function resultPanel(serviceId: GrowthServiceId) {
  return function ResultPanel({ result }: { result: unknown }) {
    return (
      <>
        <ServiceResultVisualizer serviceId={serviceId} data={result} />
        <RawResult result={result} />
      </>
    );
  };
}

const resultPanels = {
  product_audit: resultPanel("product_audit"),
  unit_economics: resultPanel("unit_economics"),
  ecommerce_operator: resultPanel("ecommerce_operator"),
  creative_growth: resultPanel("creative_growth"),
  customer_intelligence: resultPanel("customer_intelligence"),
  digital_product: resultPanel("digital_product"),
  sales_automation: resultPanel("sales_automation"),
  profit_stack_advisor: resultPanel("profit_stack_advisor"),
};

/** Says that an audit gave no verdict; the raw result below it is easy to misread. */
export function AuditWarnings({ response }: { response: unknown }) {
  const warnings = (response as { result?: { warnings?: unknown } } | null | undefined)?.result?.warnings;
  if (!Array.isArray(warnings) || warnings.length === 0) return null;
  return (
    <div role="status" className="mt-3 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
      <p className="font-semibold">No verdict: live data is missing</p>
      {warnings.map((warning) => <p key={String(warning)} className="mt-1">{String(warning)}</p>)}
    </div>
  );
}

function UnitEconomicsForm() {
  const [product, setProduct] = useState("Widget");
  const [cost, setCost] = useState(10);
  const [price, setPrice] = useState(40);
  const mutation = useUnitEconomics();
  const ResultPanel = resultPanels.unit_economics;

  return (
    <ServiceCard>
      <p className="text-sm font-semibold text-zinc-200 mb-3">Unit Economics</p>
      <div className="grid grid-cols-3 gap-3">
        <Field label="Product">
          <input className={inputCls} value={product} onChange={(e) => setProduct(e.target.value)} />
        </Field>
        <Field label="Cost">
          <input className={inputCls} type="number" value={cost} onChange={(e) => setCost(Number(e.target.value))} />
        </Field>
        <Field label="Price">
          <input className={inputCls} type="number" value={price} onChange={(e) => setPrice(Number(e.target.value))} />
        </Field>
      </div>
      <button
        onClick={() => { captureEvent("service_run", { module: "unit_economics" }); mutation.mutate({ product, cost, price }); }}
        disabled={mutation.isPending}
        className="mt-3 px-3 py-1.5 text-xs bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg transition-colors disabled:opacity-50"
      >
        {mutation.isPending ? "Running…" : "Run diagnostic"}
      </button>
      {mutation.isError && <p role="alert" className="text-xs text-red-400 mt-2">{describeActionFailure(mutation.error)}</p>}
      <ResultPanel result={mutation.data} />
    </ServiceCard>
  );
}

function EcommerceOperatorForm() {
  const [product, setProduct] = useState("Widget");
  const mutation = useEcommerceOperator();
  const ResultPanel = resultPanels.ecommerce_operator;

  return (
    <ServiceCard>
      <p className="text-sm font-semibold text-zinc-200 mb-3">E-commerce Operator</p>
      <Field label="Product">
        <input className={inputCls} value={product} onChange={(e) => setProduct(e.target.value)} />
      </Field>
      <button
        onClick={() => { captureEvent("service_run", { module: "ecommerce_operator" }); mutation.mutate({ product }); }}
        disabled={mutation.isPending}
        className="mt-3 px-3 py-1.5 text-xs bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg transition-colors disabled:opacity-50"
      >
        {mutation.isPending ? "Running…" : "Evaluate readiness + decision"}
      </button>
      {mutation.isError && <p role="alert" className="text-xs text-red-400 mt-2">{describeActionFailure(mutation.error)}</p>}
      <ResultPanel result={mutation.data} />
    </ServiceCard>
  );
}

function ProductAuditForm() {
  const [product, setProduct] = useState("Widget");
  const [category, setCategory] = useState("general");
  const mutation = useProductAudit();
  const ResultPanel = resultPanels.product_audit;

  return (
    <ServiceCard>
      <p className="text-sm font-semibold text-zinc-200 mb-3">Product Research</p>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Product">
          <input className={inputCls} value={product} onChange={(e) => setProduct(e.target.value)} />
        </Field>
        <Field label="Category">
          <input className={inputCls} value={category} onChange={(e) => setCategory(e.target.value)} />
        </Field>
      </div>
      <button
        onClick={() => { captureEvent("service_run", { module: "product_research" }); mutation.mutate({ product, category }); }}
        disabled={mutation.isPending}
        className="mt-3 px-3 py-1.5 text-xs bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg transition-colors disabled:opacity-50"
      >
        {mutation.isPending ? "Running…" : "Run audit"}
      </button>
      {mutation.isError && <p role="alert" className="text-xs text-red-400 mt-2">{describeActionFailure(mutation.error)}</p>}
      <AuditWarnings response={mutation.data} />
      <ResultPanel result={mutation.data} />
    </ServiceCard>
  );
}

function CreativeGrowthForm() {
  const [product, setProduct] = useState("Widget");
  const mutation = useCreativeGrowth();
  const ResultPanel = resultPanels.creative_growth;

  return (
    <ServiceCard>
      <p className="text-sm font-semibold text-zinc-200 mb-3">Creative Growth</p>
      <Field label="Product">
        <input className={inputCls} value={product} onChange={(e) => setProduct(e.target.value)} />
      </Field>
      <button
        onClick={() => { captureEvent("service_run", { module: "creative_growth" }); mutation.mutate({ product }); }}
        disabled={mutation.isPending}
        className="mt-3 px-3 py-1.5 text-xs bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg transition-colors disabled:opacity-50"
      >
        {mutation.isPending ? "Running…" : "Build creative plan"}
      </button>
      {mutation.isError && <p role="alert" className="text-xs text-red-400 mt-2">{describeActionFailure(mutation.error)}</p>}
      <ResultPanel result={mutation.data} />
    </ServiceCard>
  );
}

function CustomerIntelligenceForm() {
  const [businessType, setBusinessType] = useState("dental clinic");
  const [vertical, setVertical] = useState("clinic_wellness");
  const mutation = useCustomerIntelligence();
  const ResultPanel = resultPanels.customer_intelligence;

  return (
    <ServiceCard>
      <p className="text-sm font-semibold text-zinc-200 mb-3">Customer Intelligence</p>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Business type">
          <input className={inputCls} value={businessType} onChange={(e) => setBusinessType(e.target.value)} />
        </Field>
        <Field label="Vertical (optional)">
          <input className={inputCls} value={vertical} onChange={(e) => setVertical(e.target.value)} />
        </Field>
      </div>
      <button
        onClick={() => { captureEvent("service_run", { module: "customer_intelligence" }); mutation.mutate({ business_type: businessType, vertical: vertical || undefined }); }}
        disabled={mutation.isPending}
        className="mt-3 px-3 py-1.5 text-xs bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg transition-colors disabled:opacity-50"
      >
        {mutation.isPending ? "Running…" : "Build sprint"}
      </button>
      {mutation.isError && <p role="alert" className="text-xs text-red-400 mt-2">{describeActionFailure(mutation.error)}</p>}
      <ResultPanel result={mutation.data} />
    </ServiceCard>
  );
}

function DigitalProductForm() {
  const [offerName, setOfferName] = useState("Product Validation Playbook");
  const [price, setPrice] = useState(497);
  const mutation = useDigitalProduct();
  const ResultPanel = resultPanels.digital_product;

  return (
    <ServiceCard>
      <p className="text-sm font-semibold text-zinc-200 mb-3">Digital Products</p>
      <div className="grid grid-cols-2 gap-3">
        <Field label="Offer name">
          <input className={inputCls} value={offerName} onChange={(e) => setOfferName(e.target.value)} />
        </Field>
        <Field label="Price">
          <input className={inputCls} type="number" value={price} onChange={(e) => setPrice(Number(e.target.value))} />
        </Field>
      </div>
      <button
        onClick={() => { captureEvent("service_run", { module: "digital_products" }); mutation.mutate({ offer_name: offerName, price }); }}
        disabled={mutation.isPending}
        className="mt-3 px-3 py-1.5 text-xs bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg transition-colors disabled:opacity-50"
      >
        {mutation.isPending ? "Running…" : "Build plan"}
      </button>
      {mutation.isError && <p role="alert" className="text-xs text-red-400 mt-2">{describeActionFailure(mutation.error)}</p>}
      <ResultPanel result={mutation.data} />
    </ServiceCard>
  );
}

function SalesAutomationForm() {
  const [vertical, setVertical] = useState("car_sales");
  const mutation = useSalesAutomation();
  const ResultPanel = resultPanels.sales_automation;

  return (
    <ServiceCard>
      <p className="text-sm font-semibold text-zinc-200 mb-3">Sales Automation</p>
      <Field label="Vertical">
        <input className={inputCls} value={vertical} onChange={(e) => setVertical(e.target.value)} />
      </Field>
      <button
        onClick={() => { captureEvent("service_run", { module: "sales_automation" }); mutation.mutate({ vertical }); }}
        disabled={mutation.isPending}
        className="mt-3 px-3 py-1.5 text-xs bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg transition-colors disabled:opacity-50"
      >
        {mutation.isPending ? "Running…" : "Simulate lead conversation"}
      </button>
      {mutation.isError && <p role="alert" className="text-xs text-red-400 mt-2">{describeActionFailure(mutation.error)}</p>}
      <ResultPanel result={mutation.data} />
    </ServiceCard>
  );
}

function ProfitStackAdvisorForm() {
  const [businessName, setBusinessName] = useState("Own Store");
  const [businessModel, setBusinessModel] = useState("own_ecommerce");
  const [expectedMonthlyRevenue, setExpectedMonthlyRevenue] = useState(5000);
  const [marginSensitivity, setMarginSensitivity] = useState("standard");
  const mutation = useProfitStackAdvisor();
  const ResultPanel = resultPanels.profit_stack_advisor;

  return (
    <ServiceCard>
      <p className="text-sm font-semibold text-zinc-200 mb-3">Profit Stack Advisor</p>
      <div className="grid grid-cols-3 gap-3">
        <Field label="Business name">
          <input className={inputCls} value={businessName} onChange={(e) => setBusinessName(e.target.value)} />
        </Field>
        <Field label="Business model">
          <input className={inputCls} value={businessModel} onChange={(e) => setBusinessModel(e.target.value)} />
        </Field>
        <Field label="Expected monthly revenue">
          <input className={inputCls} type="number" value={expectedMonthlyRevenue} onChange={(e) => setExpectedMonthlyRevenue(Number(e.target.value))} />
        </Field>
        <Field label="Margin sensitivity">
          <select className={inputCls} value={marginSensitivity} onChange={(e) => setMarginSensitivity(e.target.value)}>
            <option value="low_cost_validation">Low-cost validation</option>
            <option value="standard">Standard</option>
            <option value="premium_brand">Premium brand</option>
          </select>
        </Field>
      </div>
      <button
        onClick={() => {
          captureEvent("service_run", { module: "profit_stack_advisor" });
          mutation.mutate({ business_name: businessName, business_model: businessModel, expected_monthly_revenue: expectedMonthlyRevenue, margin_sensitivity: marginSensitivity });
        }}
        disabled={mutation.isPending}
        className="mt-3 px-3 py-1.5 text-xs bg-indigo-600 hover:bg-indigo-500 text-white rounded-lg transition-colors disabled:opacity-50"
      >
        {mutation.isPending ? "Running…" : "Recommend stack"}
      </button>
      {mutation.isError && <p role="alert" className="text-xs text-red-400 mt-2">{describeActionFailure(mutation.error)}</p>}
      <ResultPanel result={mutation.data} />
    </ServiceCard>
  );
}

export default function Services() {
  const [sessionEpoch, setSessionEpoch] = useState(0);
  useEffect(() => onAuthTokenProviderChange(() => setSessionEpoch((epoch) => epoch + 1)), []);

  return (
    <div className="max-w-3xl mx-auto p-6 space-y-4 break-words">
      <div>
        <h1 className="text-lg font-semibold text-zinc-100">Services</h1>
        <p className="text-xs text-zinc-500 mt-0.5">
          Run a MarketOS service module directly against api/routes/services.py.
        </p>
      </div>
      <div key={sessionEpoch} className="space-y-4">
        <ProductAuditForm />
        <UnitEconomicsForm />
        <EcommerceOperatorForm />
        <CreativeGrowthForm />
        <CustomerIntelligenceForm />
        <DigitalProductForm />
        <SalesAutomationForm />
        <ProfitStackAdvisorForm />
      </div>
    </div>
  );
}
