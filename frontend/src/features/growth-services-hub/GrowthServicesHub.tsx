import { useState } from "react";
import {
  useCustomerIntelligence,
  useDigitalProduct,
  useEcommerceOperator,
  useProfitStackAdvisor,
  useSalesAutomation,
} from "@/lib/api";
import { describeActionFailure } from "@/lib/apiRequest";
import { cn } from "@/lib/utils";
import { ServiceResultVisualizer } from "./ServiceResultVisualizer.tsx";

export const GROWTH_SERVICE_TABS = [
  { id: "digital_product", label: "Digital Products" },
  { id: "sales_automation", label: "Sales Automation" },
  { id: "profit_stack_advisor", label: "Profit Stack Advisor" },
  { id: "customer_intelligence", label: "Customer Intelligence" },
  { id: "ecommerce_operator", label: "E-commerce Operator" },
] as const;

export type GrowthServiceTab = typeof GROWTH_SERVICE_TABS[number]["id"];

const inputCls =
  "w-full rounded border border-[#302F3E] bg-[#1F1F28] px-3 py-2 text-sm text-[#E4E1EE] focus:border-[#C3C0FF] focus:outline-none";
const labelCls = "text-[11px] font-semibold uppercase tracking-wider text-[#918FA1]";

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="flex flex-col gap-1">
      <span className={labelCls}>{label}</span>
      {children}
    </label>
  );
}

export function GrowthServicesHub() {
  const [tab, setTab] = useState<GrowthServiceTab>("digital_product");

  const digital = useDigitalProduct();
  const sales = useSalesAutomation();
  const stack = useProfitStackAdvisor();
  const customer = useCustomerIntelligence();
  const ecom = useEcommerceOperator();

  // Digital Product fields
  const [offerName, setOfferName] = useState("Product Validation Playbook");
  const [productType, setProductType] = useState("guide");
  const [targetCustomer, setTargetCustomer] = useState("solo e-commerce operators");
  const [transformation, setTransformation] = useState("validate first winning SKU offline");
  const [dpPrice, setDpPrice] = useState("197");
  const [targetBuyers, setTargetBuyers] = useState("50");
  const [hasAudience, setHasAudience] = useState(false);

  // Sales Automation fields
  const [vertical, setVertical] = useState("car_sales");

  // Profit Stack Advisor fields
  const [businessName, setBusinessName] = useState("Own Store");
  const [businessModel, setBusinessModel] = useState("own_ecommerce");
  const [targetGeo, setTargetGeo] = useState("US");
  const [monthlyRev, setMonthlyRev] = useState("5000");
  const [monthlyOrders, setMonthlyOrders] = useState("100");
  const [marginSensitivity, setMarginSensitivity] = useState("high");
  const [whiteLabeled, setWhiteLabeled] = useState(false);
  const [supplierCost, setSupplierCost] = useState("");
  const [retailPrice, setRetailPrice] = useState("");

  // Customer Intelligence fields
  const [businessType, setBusinessType] = useState("dental clinic");
  const [ciVertical, setCiVertical] = useState("clinic_wellness");
  const [ciGeo, setCiGeo] = useState("US");
  const [ciCategory, setCiCategory] = useState("");

  // E-commerce Operator fields
  const [ecomProduct, setEcomProduct] = useState("Widget");
  const [ecomCategory, setEcomCategory] = useState("general");
  const [budgetCeiling, setBudgetCeiling] = useState("250");
  const [attributionMethod, setAttributionMethod] = useState("mer_blended");
  const [proposedScale, setProposedScale] = useState("");

  return (
    <div className="mx-auto max-w-[1440px] space-y-6 bg-[#13121B] p-6 text-[#E4E1EE]">
      <header className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-[#302F3E] bg-[#1B1B24] p-5">
        <div className="space-y-1">
          <p className="font-mono text-xs uppercase tracking-wider text-[#C3C0FF]">
            MARKETOS OPS HUB / GROWTH SERVICES SUITE
          </p>
          <h1 className="text-2xl font-semibold text-[#E4E1EE]">AI Growth Services &amp; Advisory Console</h1>
          <p className="text-sm text-[#C7C4D8]">
            Consolidated advisory forms with visual server-metric charts, warnings, and Markdown/JSON report export.
          </p>
        </div>
        <span className="rounded-full bg-[#78350F] px-3 py-1 text-xs font-semibold uppercase text-[#FDE68A]">
          live_action locked off
        </span>
      </header>

      <div className="overflow-x-auto">
        <div
          role="tablist"
          aria-label="Growth service modules"
          className="inline-flex min-w-max gap-1 rounded-lg border border-[#302F3E] bg-[#0E0D16] p-1"
        >
          {GROWTH_SERVICE_TABS.map((t) => (
            <button
              key={t.id}
              type="button"
              role="tab"
              aria-selected={tab === t.id}
              tabIndex={tab === t.id ? 0 : -1}
              onClick={() => setTab(t.id)}
              className={cn(
                "rounded px-3 py-1.5 text-xs font-semibold whitespace-nowrap transition-colors",
                tab === t.id
                  ? "bg-[#413F82] text-[#E2DFFF]"
                  : "text-[#918FA1] hover:bg-[#1F1F28] hover:text-[#E4E1EE]",
              )}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {tab === "digital_product" && (
        <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <form
            className="space-y-3 rounded-xl border border-[#302F3E] bg-[#1B1B24] p-5 lg:col-span-5"
            onSubmit={(e) => {
              e.preventDefault();
              digital.mutate({
                offer_name: offerName.trim(),
                product_type: productType.trim() || undefined,
                target_customer: targetCustomer.trim() || undefined,
                transformation_promised: transformation.trim() || undefined,
                price: Number(dpPrice) || undefined,
                target_buyers: Number(targetBuyers) || undefined,
                has_existing_audience: hasAudience,
              });
            }}
          >
            <h2 className="text-base font-semibold">Digital Product Launch Plan</h2>
            <p className="font-mono text-xs text-[#918FA1]">POST /api/services/digital-product</p>
            <Field label="Offer Name">
              <input className={inputCls} value={offerName} onChange={(e) => setOfferName(e.target.value)} />
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Product Type">
                <input className={inputCls} value={productType} onChange={(e) => setProductType(e.target.value)} />
              </Field>
              <Field label="Price ($)">
                <input className={`${inputCls} font-mono`} type="number" value={dpPrice} onChange={(e) => setDpPrice(e.target.value)} />
              </Field>
            </div>
            <Field label="Target Customer">
              <input className={inputCls} value={targetCustomer} onChange={(e) => setTargetCustomer(e.target.value)} />
            </Field>
            <Field label="Transformation Promised">
              <input className={inputCls} value={transformation} onChange={(e) => setTransformation(e.target.value)} />
            </Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Target Buyers">
                <input className={`${inputCls} font-mono`} type="number" value={targetBuyers} onChange={(e) => setTargetBuyers(e.target.value)} />
              </Field>
              <label className="flex items-end gap-2 pb-2 text-xs text-[#C7C4D8]">
                <input type="checkbox" checked={hasAudience} onChange={(e) => setHasAudience(e.target.checked)} />
                Existing audience
              </label>
            </div>
            <button
              type="submit"
              disabled={digital.isPending || !offerName.trim()}
              className="rounded bg-[#4F46E5] px-4 py-2 text-xs font-semibold text-white hover:bg-[#4D44E3] disabled:opacity-40"
            >
              {digital.isPending ? "Building plan…" : "Build Digital Product Plan"}
            </button>
            {digital.isError && <p role="alert" className="text-xs text-[#FFB4AB]">{describeActionFailure(digital.error)}</p>}
          </form>
          <div className="lg:col-span-7">
            <ServiceResultVisualizer serviceId="digital_product" data={digital.data} />
          </div>
        </section>
      )}

      {tab === "sales_automation" && (
        <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <form
            className="space-y-3 rounded-xl border border-[#302F3E] bg-[#1B1B24] p-5 lg:col-span-5"
            onSubmit={(e) => {
              e.preventDefault();
              sales.mutate({ vertical: vertical.trim() });
            }}
          >
            <h2 className="text-base font-semibold">Sales Automation Simulation</h2>
            <p className="font-mono text-xs text-[#918FA1]">POST /api/services/sales-automation</p>
            <Field label="Vertical">
              <input className={inputCls} value={vertical} onChange={(e) => setVertical(e.target.value)} />
            </Field>
            <button
              type="submit"
              disabled={sales.isPending || !vertical.trim()}
              className="rounded bg-[#4F46E5] px-4 py-2 text-xs font-semibold text-white hover:bg-[#4D44E3] disabled:opacity-40"
            >
              {sales.isPending ? "Simulating…" : "Simulate Lead Conversation"}
            </button>
            {sales.isError && <p role="alert" className="text-xs text-[#FFB4AB]">{describeActionFailure(sales.error)}</p>}
          </form>
          <div className="lg:col-span-7">
            <ServiceResultVisualizer serviceId="sales_automation" data={sales.data} />
          </div>
        </section>
      )}

      {tab === "profit_stack_advisor" && (
        <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <form
            className="space-y-3 rounded-xl border border-[#302F3E] bg-[#1B1B24] p-5 lg:col-span-5"
            onSubmit={(e) => {
              e.preventDefault();
              stack.mutate({
                business_name: businessName.trim(),
                business_model: businessModel.trim() || undefined,
                target_geo: targetGeo.trim() || undefined,
                expected_monthly_revenue: Number(monthlyRev) || undefined,
                expected_monthly_orders: Number(monthlyOrders) || undefined,
                margin_sensitivity: marginSensitivity,
                is_white_labeled_client_facing: whiteLabeled,
                supplier_cost: supplierCost ? Number(supplierCost) : undefined,
                retail_price: retailPrice ? Number(retailPrice) : undefined,
              });
            }}
          >
            <h2 className="text-base font-semibold">Profit Stack Advisor</h2>
            <p className="font-mono text-xs text-[#918FA1]">POST /api/services/profit-stack-advisor</p>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Business Name">
                <input className={inputCls} value={businessName} onChange={(e) => setBusinessName(e.target.value)} />
              </Field>
              <Field label="Business Model">
                <input className={inputCls} value={businessModel} onChange={(e) => setBusinessModel(e.target.value)} />
              </Field>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <Field label="Target Geo">
                <input className={inputCls} value={targetGeo} onChange={(e) => setTargetGeo(e.target.value)} />
              </Field>
              <Field label="Monthly Rev ($)">
                <input className={`${inputCls} font-mono`} type="number" value={monthlyRev} onChange={(e) => setMonthlyRev(e.target.value)} />
              </Field>
              <Field label="Orders / mo">
                <input className={`${inputCls} font-mono`} type="number" value={monthlyOrders} onChange={(e) => setMonthlyOrders(e.target.value)} />
              </Field>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <Field label="Margin Sensitivity">
                <select className={inputCls} value={marginSensitivity} onChange={(e) => setMarginSensitivity(e.target.value)}>
                  <option value="low">low</option>
                  <option value="medium">medium</option>
                  <option value="high">high</option>
                </select>
              </Field>
              <Field label="Supplier Cost ($)">
                <input className={`${inputCls} font-mono`} type="number" value={supplierCost} onChange={(e) => setSupplierCost(e.target.value)} />
              </Field>
              <Field label="Retail Price ($)">
                <input className={`${inputCls} font-mono`} type="number" value={retailPrice} onChange={(e) => setRetailPrice(e.target.value)} />
              </Field>
            </div>
            <label className="flex items-center gap-2 text-xs text-[#C7C4D8]">
              <input type="checkbox" checked={whiteLabeled} onChange={(e) => setWhiteLabeled(e.target.checked)} />
              White-labeled client facing
            </label>
            <button
              type="submit"
              disabled={stack.isPending || !businessName.trim()}
              className="rounded bg-[#4F46E5] px-4 py-2 text-xs font-semibold text-white hover:bg-[#4D44E3] disabled:opacity-40"
            >
              {stack.isPending ? "Evaluating stack…" : "Run Profit Stack Advisor"}
            </button>
            {stack.isError && <p role="alert" className="text-xs text-[#FFB4AB]">{describeActionFailure(stack.error)}</p>}
          </form>
          <div className="lg:col-span-7">
            <ServiceResultVisualizer serviceId="profit_stack_advisor" data={stack.data} />
          </div>
        </section>
      )}

      {tab === "customer_intelligence" && (
        <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <form
            className="space-y-3 rounded-xl border border-[#302F3E] bg-[#1B1B24] p-5 lg:col-span-5"
            onSubmit={(e) => {
              e.preventDefault();
              customer.mutate({
                business_type: businessType.trim(),
                vertical: ciVertical.trim() || undefined,
                target_geo: ciGeo.trim() || undefined,
                category: ciCategory.trim() || undefined,
              });
            }}
          >
            <h2 className="text-base font-semibold">Customer Intelligence Sprint</h2>
            <p className="font-mono text-xs text-[#918FA1]">POST /api/services/customer-intelligence</p>
            <Field label="Business Type">
              <input className={inputCls} value={businessType} onChange={(e) => setBusinessType(e.target.value)} />
            </Field>
            <div className="grid grid-cols-3 gap-3">
              <Field label="Vertical">
                <input className={inputCls} value={ciVertical} onChange={(e) => setCiVertical(e.target.value)} />
              </Field>
              <Field label="Target Geo">
                <input className={inputCls} value={ciGeo} onChange={(e) => setCiGeo(e.target.value)} />
              </Field>
              <Field label="Category">
                <input className={inputCls} value={ciCategory} onChange={(e) => setCiCategory(e.target.value)} />
              </Field>
            </div>
            <button
              type="submit"
              disabled={customer.isPending || !businessType.trim()}
              className="rounded bg-[#4F46E5] px-4 py-2 text-xs font-semibold text-white hover:bg-[#4D44E3] disabled:opacity-40"
            >
              {customer.isPending ? "Building sprint…" : "Build Intelligence Sprint"}
            </button>
            {customer.isError && <p role="alert" className="text-xs text-[#FFB4AB]">{describeActionFailure(customer.error)}</p>}
          </form>
          <div className="lg:col-span-7">
            <ServiceResultVisualizer serviceId="customer_intelligence" data={customer.data} />
          </div>
        </section>
      )}

      {tab === "ecommerce_operator" && (
        <section className="grid grid-cols-1 gap-4 lg:grid-cols-12">
          <form
            className="space-y-3 rounded-xl border border-[#302F3E] bg-[#1B1B24] p-5 lg:col-span-5"
            onSubmit={(e) => {
              e.preventDefault();
              ecom.mutate({
                product: ecomProduct.trim(),
                category: ecomCategory.trim() || undefined,
                budget_ceiling: Number(budgetCeiling) || undefined,
                attribution_method: attributionMethod.trim() || undefined,
                proposed_scale_amount: proposedScale ? Number(proposedScale) : undefined,
                live_action: false,
              });
            }}
          >
            <h2 className="text-base font-semibold">E-commerce Operator Readiness</h2>
            <p className="font-mono text-xs text-[#918FA1]">POST /api/services/ecommerce-operator (live_action: false)</p>
            <div className="grid grid-cols-2 gap-3">
              <Field label="Product">
                <input className={inputCls} value={ecomProduct} onChange={(e) => setEcomProduct(e.target.value)} />
              </Field>
              <Field label="Category">
                <input className={inputCls} value={ecomCategory} onChange={(e) => setEcomCategory(e.target.value)} />
              </Field>
            </div>
            <div className="grid grid-cols-3 gap-3">
              <Field label="Budget Ceiling ($)">
                <input className={`${inputCls} font-mono`} type="number" value={budgetCeiling} onChange={(e) => setBudgetCeiling(e.target.value)} />
              </Field>
              <Field label="Attribution">
                <input className={inputCls} value={attributionMethod} onChange={(e) => setAttributionMethod(e.target.value)} />
              </Field>
              <Field label="Proposed Scale ($)">
                <input className={`${inputCls} font-mono`} type="number" value={proposedScale} onChange={(e) => setProposedScale(e.target.value)} />
              </Field>
            </div>
            <p className="rounded border border-[#FBBF24]/30 bg-[#78350F]/30 px-3 py-2 text-xs text-[#FDE68A]">
              Safety lock: <code>live_action</code> is hardcoded <code>false</code>. Real spend/scaling requires Approval Ledger sign-off.
            </p>
            <button
              type="submit"
              disabled={ecom.isPending || !ecomProduct.trim()}
              className="rounded bg-[#4F46E5] px-4 py-2 text-xs font-semibold text-white hover:bg-[#4D44E3] disabled:opacity-40"
            >
              {ecom.isPending ? "Evaluating…" : "Evaluate Readiness + Decision"}
            </button>
            {ecom.isError && <p role="alert" className="text-xs text-[#FFB4AB]">{describeActionFailure(ecom.error)}</p>}
          </form>
          <div className="lg:col-span-7">
            <ServiceResultVisualizer serviceId="ecommerce_operator" data={ecom.data} />
          </div>
        </section>
      )}
    </div>
  );
}
