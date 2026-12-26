import "./index.css";
import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { createBrowserRouter, RouterProvider } from "react-router-dom";
import Shell from "./components/layout/Shell";
import ClientShell from "./components/layout/ClientShell";
import Dashboard from "./pages/Dashboard";
import Campaigns from "./pages/Campaigns";
import Products from "./pages/Products";
import Creatives from "./pages/Creatives";
import Signals from "./pages/Signals";
import Runtime from "./pages/Runtime";
import Risk from "./pages/Risk";
import Replay from "./pages/Replay";
import Services from "./pages/Services";
import OperatorEventDashboard from "./pages/OperatorEventDashboard";
import ServiceDeliveryWorkbench from "./pages/ServiceDeliveryWorkbench";
import FirstPhaseEvidenceCockpitPage from "./pages/FirstPhaseEvidenceCockpit";
import OwnerResearchPortfolioPage from "./features/owner-research-portfolio/OwnerResearchPortfolioPage";
import ClientProfileOnboardingPage from "./features/client-crm-profile/ClientProfileOnboardingPage";
import { ApprovalLedgerReviewPage } from "./features/companyos-approval-ledger-review";
import { ConsultingResearchSurfacePage } from "./features/consulting-research-surface";
import { isAccessRefusal } from "./lib/apiRequest";
import { onAuthTokenProviderChange } from "./lib/authToken";
import { initPosthog } from "./lib/posthog";

initPosthog(); // no-op unless VITE_POSTHOG_KEY is set — see lib/posthog.ts

const queryClient = new QueryClient({
  defaultOptions: {
    // A refusal stays a refusal; do not ask again and again.
    queries: { retry: (failures, error) => !isAccessRefusal(error) && failures < 3 },
    // Offline, fail and say so instead of queueing an operator action for later.
    mutations: { networkMode: "always" },
  },
});
// Signing in or out drops every cached response and asks again as the new caller.
onAuthTokenProviderChange(() => { void queryClient.resetQueries(); });

const router = createBrowserRouter([
  {
    element: <Shell />,
    children: [
      { path: "/", element: <Dashboard /> },
      { path: "/campaigns", element: <Campaigns /> },
      { path: "/products", element: <Products /> },
      { path: "/creatives", element: <Creatives /> },
      { path: "/signals", element: <Signals /> },
      { path: "/runtime", element: <Runtime /> },
      { path: "/risk", element: <Risk /> },
      { path: "/replay", element: <Replay /> },
      { path: "/services", element: <Services /> },
      { path: "/operator/events", element: <OperatorEventDashboard /> },
      { path: "/operator/services", element: <ServiceDeliveryWorkbench /> },
      { path: "/operator/first-phase", element: <FirstPhaseEvidenceCockpitPage /> },
      { path: "/operator/research", element: <OwnerResearchPortfolioPage /> },
      { path: "/research", element: <OwnerResearchPortfolioPage /> },
      { path: "/operator/approval-ledger", element: <ApprovalLedgerReviewPage /> },
      { path: "/operator/consulting-research", element: <ConsultingResearchSurfacePage /> },
    ],
  },
  {
    element: <ClientShell />,
    children: [
      { path: "/client/profile", element: <ClientProfileOnboardingPage /> },
      { path: "/client/onboarding", element: <ClientProfileOnboardingPage /> },
      { path: "/crm", element: <ClientProfileOnboardingPage /> },
    ],
  },
]);
// Note: the previous tab-based App.tsx (and its exclusive-use components —
// CommandCenter, MobileCommandCenter, DesktopWorkspace, etc.) is no longer
// mounted anywhere (was reachable at /legacy during the Stratum 2
// migration, now retired). The files themselves are left in place rather
// than deleted, in case they're still wanted for reference.

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </React.StrictMode>
);
