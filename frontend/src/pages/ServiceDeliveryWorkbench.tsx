import { useEffect, useRef } from "react";
import { PipelineTable } from "../features/service-delivery-workbench/components/PipelineTable";
import { EngagementWorkflow } from "../features/service-delivery-workbench/components/EngagementWorkflow";
import { FilterBar, WorkbenchStatusBanner } from "../features/service-delivery-workbench/components/WorkbenchChrome";
import { useServiceDeliveryWorkbench } from "../features/service-delivery-workbench/hooks/useServiceDeliveryWorkbench";
import { moveSelection } from "../features/service-delivery-workbench/lib/composeWorkbenchViewModel";

export default function ServiceDeliveryWorkbench() {
  const {
    view,
    filters,
    setFilters,
    setSelectedId,
    recovery,
    demoMode,
    isFetching,
    loadDemoFixtures,
    clearDemoFixtures,
    retryLive,
  } = useServiceDeliveryWorkbench();
  const tableRef = useRef<HTMLDivElement>(null);
  const skipInitialFocus = useRef(true);

  useEffect(() => {
    if (skipInitialFocus.current) {
      skipInitialFocus.current = false;
      return;
    }
    const selected = tableRef.current?.querySelector<HTMLElement>("[aria-selected='true']");
    selected?.focus();
  }, [view.selected?.engagement_id]);

  return (
    <div className="mx-auto flex max-w-7xl flex-col gap-4 overflow-x-hidden p-3 md:p-5">
      <a
        href="#pipeline-heading"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-zinc-900 focus:px-3 focus:py-2 focus:text-sm"
      >
        Skip to service pipeline
      </a>
      <header className="space-y-2">
        <h1 className="text-xl font-semibold text-zinc-50">Service delivery workbench</h1>
        <p className="text-sm text-zinc-400">
          Operator review for Product Validation Sprint, Unit Economics + CAC/ROAS Diagnostic,
          Launch Draft Pack, and Managed Acquisition and CRO. Read-only: the canonical GET is
          unavailable, fixtures/manual/simulated rows are not live client evidence, and
          draft-ready is not commercially validated.
        </p>
      </header>

      <WorkbenchStatusBanner surface={view.surface} message={view.statusMessage} />

      <div className="flex flex-wrap items-center gap-2 text-xs">
        <button
          type="button"
          onClick={retryLive}
          disabled={isFetching}
          className="rounded-md border border-white/[0.10] bg-white/[0.04] px-3 py-1.5 text-zinc-200 hover:bg-white/[0.08] disabled:opacity-50"
        >
          {isFetching ? "Checking live endpoint…" : "Retry live fetch"}
        </button>
        {demoMode ? (
          <button
            type="button"
            onClick={clearDemoFixtures}
            className="rounded-md border border-amber-500/30 bg-amber-500/10 px-3 py-1.5 text-amber-200 hover:bg-amber-500/20"
          >
            Exit demo fixtures
          </button>
        ) : view.filtered.length === 0 ? (
          <button
            type="button"
            onClick={loadDemoFixtures}
            className="rounded-md border border-indigo-500/30 bg-indigo-500/10 px-3 py-1.5 text-indigo-200 hover:bg-indigo-500/20"
          >
            Load demo fixtures
          </button>
        ) : null}
      </div>

      {view.surface !== "unavailable" ? (
        <>
          <FilterBar filters={filters} onChange={setFilters} count={view.filtered.length} />

          <div ref={tableRef}>
            <PipelineTable
              rows={view.filtered}
              selectedId={view.selected?.engagement_id ?? null}
              onSelect={setSelectedId}
              onMove={(delta) => {
                const next = moveSelection(view.filtered, view.selected?.engagement_id ?? null, delta);
                if (next) setSelectedId(next);
              }}
            />
          </div>
        </>
      ) : null}

      {view.selected ? (
        <EngagementWorkflow engagement={view.selected} exportPreview={view.exportPreview} />
      ) : (
        <section className="rounded-lg border border-dashed border-white/[0.08] p-6 text-sm text-zinc-400">
          <p>Nothing selected.</p>
          <p className="mt-2 text-xs">{recovery}</p>
        </section>
      )}
    </div>
  );
}
