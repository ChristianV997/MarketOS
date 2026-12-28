import "./fonts.css";
import "./index.css";
import React, { Suspense, lazy } from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import Shell from "./components/layout/Shell";
import ClientShell from "./components/layout/ClientShell";
import { NotFound, RouteError } from "./components/RouteFallbacks";
import OwnerResearchPortfolioPage from "./features/owner-research-portfolio/OwnerResearchPortfolioPage";
import ClientProfileOnboardingPage from "./features/client-crm-profile/ClientProfileOnboardingPage";
import { ApprovalLedgerReviewPage } from "./features/companyos-approval-ledger-review";
import { ConsultingResearchSurfacePage } from "./features/consulting-research-surface";
import { isAccessRefusal, isReadTimeout } from "./lib/apiRequest";
import { onAuthTokenProviderChange } from "./lib/authToken";
import { initPosthog } from "./lib/posthog";
import { useRuntimeStore } from "./runtimeStore";
import { useWsStore } from "./store/ws";

const Dashboard = lazy(() => import("./pages/Dashboard"));
const Campaigns = lazy(() => import("./pages/Campaigns"));
const Products = lazy(() => import("./pages/Products"));
const Creatives = lazy(() => import("./pages/Creatives"));
const Signals = lazy(() => import("./pages/Signals"));
const Runtime = lazy(() => import("./pages/Runtime"));
const Risk = lazy(() => import("./pages/Risk"));
const Replay = lazy(() => import("./pages/Replay"));
const Services = lazy(() => import("./pages/Services"));
const OperatorEventDashboard = lazy(() => import("./pages/OperatorEventDashboard"));
const ServiceDeliveryWorkbench = lazy(() => import("./pages/ServiceDeliveryWorkbench"));
const FirstPhaseEvidenceCockpitPage = lazy(() => import("./pages/FirstPhaseEvidenceCockpit"));
const OwnerPerformancePage = lazy(() => import("./pages/OwnerPerformance"));

function LazyPage({ children }: { children: React.ReactNode }) {
  return (
    <Suspense
      fallback={
        <div className="p-6 text-sm text-zinc-400" role="status" aria-live="polite">
          Loading workspace surface…
        </div>
      }
    >
      {children}
    </Suspense>
  );
}

initPosthog(); // no-op unless VITE_POSTHOG_KEY is set — see lib/posthog.ts

const queryClient = new QueryClient({
  defaultOptions: {
    // A refusal stays a refusal; do not ask again and again. Retrying a timed-out read
    // would hold the failure back for minutes.
    queries: { retry: (failures, error) => !isAccessRefusal(error) && !isReadTimeout(error) && failures < 3 },
    // Offline, fail and say so instead of queueing an operator action for later.
    mutations: { networkMode: "always" },
  },
});

// Signing in, switching session, or signing out drops every cached response and runtime buffer.
onAuthTokenProviderChange(() => {
  useWsStore.getState().reset();
  useRuntimeStore.getState().clear();
  void queryClient.resetQueries();
});

const router = createBrowserRouter([
  {
    element: <Shell />,
    children: [
      {
        errorElement: <RouteError />,
        children: [
          { path: "/", element: <LazyPage><Dashboard /></LazyPage> },
          { path: "/campaigns", element: <LazyPage><Campaigns /></LazyPage> },
          { path: "/products", element: <LazyPage><Products /></LazyPage> },
          { path: "/creatives", element: <LazyPage><Creatives /></LazyPage> },
          { path: "/signals", element: <LazyPage><Signals /></LazyPage> },
          { path: "/runtime", element: <LazyPage><Runtime /></LazyPage> },
          { path: "/risk", element: <LazyPage><Risk /></LazyPage> },
          { path: "/replay", element: <LazyPage><Replay /></LazyPage> },
          { path: "/services", element: <LazyPage><Services /></LazyPage> },
          { path: "/operator/events", element: <LazyPage><OperatorEventDashboard /></LazyPage> },
          { path: "/operator/services", element: <LazyPage><ServiceDeliveryWorkbench /></LazyPage> },
          { path: "/operator/first-phase", element: <LazyPage><FirstPhaseEvidenceCockpitPage /></LazyPage> },
          { path: "/operator/performance", element: <LazyPage><OwnerPerformancePage /></LazyPage> },
          { path: "/operator/research", element: <OwnerResearchPortfolioPage /> },
          { path: "/research", element: <OwnerResearchPortfolioPage /> },
          { path: "/operator/approval-ledger", element: <ApprovalLedgerReviewPage /> },
          { path: "/operator/consulting-research", element: <ConsultingResearchSurfacePage /> },
          { path: "*", element: <NotFound /> },
        ],
      },
    ],
  },
  {
    element: <ClientShell />,
    children: [
      {
        errorElement: <RouteError />,
        children: [
          { path: "/client/profile", element: <ClientProfileOnboardingPage /> },
          { path: "/client/onboarding", element: <ClientProfileOnboardingPage /> },
          { path: "/crm", element: <ClientProfileOnboardingPage /> },
        ],
      },
    ],
  },
]);

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </React.StrictMode>
);
