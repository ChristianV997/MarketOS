import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  BarChart3,
  Package,
  Layers,
  Activity,
  Server,
  ShieldAlert,
  History,
  Wrench,
  ListChecks,
  ClipboardList,
  ListOrdered,
  Telescope,
  FileSearch,
  TrendingUp,
  ShieldCheck,
  UserCheck,
  Network,
  type LucideIcon,
} from "lucide-react";
import { useRiskStatus } from "@/lib/api";
import { riskView } from "@/lib/riskView";
import { cn } from "@/lib/utils";
import { SIDEBAR_NAV_ID, sidebarIsInert } from "./sidebarDrawer";

interface NavItem {
  to: string;
  icon: LucideIcon;
  label: string;
}

const NAV_GROUPS: { label: string; items: NavItem[] }[] = [
  {
    label: "Core",
    items: [
      { to: "/",          icon: LayoutDashboard, label: "Dashboard"  },
      { to: "/campaigns", icon: BarChart3,        label: "Campaigns"  },
      { to: "/products",  icon: Package,          label: "Products"   },
      { to: "/creatives", icon: Layers,           label: "Creatives"  },
    ],
  },
  {
    label: "Telemetry",
    items: [
      { to: "/signals",   icon: Activity,         label: "Signals"    },
      { to: "/runtime",   icon: Server,           label: "Runtime"    },
      { to: "/risk",      icon: ShieldAlert,      label: "Risk"       },
      { to: "/replay",    icon: History,          label: "Replay"     },
    ],
  },
  {
    label: "Operations",
    items: [
      { to: "/services",  icon: Wrench,           label: "Services"   },
      { to: "/operator/consulting-research", icon: FileSearch, label: "Consulting Research" },
      { to: "/operator/events", icon: ListChecks, label: "Operator Events" },
      { to: "/operator/first-phase", icon: Telescope, label: "First-phase cockpit" },
      { to: "/operator/research", icon: ListOrdered, label: "Research Portfolio" },
      { to: "/operator/performance", icon: TrendingUp, label: "Owner Performance" },
      { to: "/operator/approval-ledger", icon: ShieldCheck, label: "Approval Ledger" },
      { to: "/operator/services", icon: ClipboardList, label: "Service Workbench" },
      { to: "/client/profile", icon: UserCheck, label: "Client CRM" },
    ],
  },
];

export default function Sidebar({
  drawerMode = false,
  open = false,
  onNavigate,
}: {
  drawerMode?: boolean;
  open?: boolean;
  onNavigate?: () => void;
}) {
  const inert = sidebarIsInert(drawerMode, open);
  const { data: riskStatus, error: riskError } = useRiskStatus();
  // A failed read says nothing about now, so an older answer is not shown as current.
  const { blocked } = riskView(riskError ? undefined : riskStatus, undefined);

  return (
    <aside
      id="operator-sidebar"
      aria-hidden={inert || undefined}
      {...(inert ? { inert: "" } : {})}
      className={cn(
        "w-60 shrink-0 bg-surface-container-lowest border-r border-outline-variant flex flex-col justify-between",
        "max-md:fixed max-md:top-12 max-md:bottom-0 max-md:left-0 max-md:z-40",
        "max-md:transition-transform max-md:duration-200",
        open ? "max-md:translate-x-0" : "max-md:-translate-x-full",
        "md:static md:z-auto md:translate-x-0",
      )}
    >
      <div className="flex flex-col min-h-0 flex-1">
        <div className="px-gutter-lg py-gutter-md border-b border-outline-variant flex flex-col gap-gutter-xs max-md:hidden">
          <span className="font-mono text-[10px] uppercase tracking-wider text-primary">
            SUPERVISED OPS
          </span>
          <div className="flex items-center gap-gutter-sm">
            <span className="w-7 h-7 rounded bg-primary-container flex items-center justify-center text-on-primary-container shrink-0">
              <Network size={16} strokeWidth={1.75} aria-hidden="true" />
            </span>
            <span className="font-headline text-headline-md text-on-surface tracking-tight">
              Market<span className="text-primary">OS</span>
            </span>
          </div>
          <p className="font-body text-body-sm text-outline">
            Front-end operations layer for supervised capital allocation.
          </p>
        </div>

        <nav
          id={SIDEBAR_NAV_ID}
          className="flex-1 p-gutter-md flex flex-col gap-gutter-lg overflow-y-auto"
          aria-label="Operator"
        >
          {NAV_GROUPS.map((group) => (
            <div key={group.label} className="flex flex-col gap-gutter-xs">
              <span className="px-gutter-sm font-label text-[11px] uppercase tracking-wider text-outline">
                {group.label}
              </span>
              {group.items.map(({ to, icon: Icon, label }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === "/"}
                  tabIndex={inert ? -1 : undefined}
                  onClick={() => onNavigate?.()}
                  className={({ isActive }) =>
                    cn(
                      "flex items-center gap-gutter-sm px-gutter-sm py-1.5 rounded text-body-sm transition-colors duration-state-change ease-state-change",
                      "focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary",
                      isActive
                        ? "bg-secondary-container text-on-secondary-container font-semibold"
                        : "text-on-surface-variant hover:text-on-surface hover:bg-surface-container",
                    )
                  }
                >
                  <Icon size={15} strokeWidth={1.75} aria-hidden="true" />
                  {label}
                </NavLink>
              ))}
            </div>
          ))}
        </nav>
      </div>

      <div className="p-gutter-md border-t border-outline-variant flex flex-col gap-gutter-xs">
        <div className="flex items-center justify-between">
          <span className="font-mono text-mono-sm text-on-surface-variant">v2.0 — supervised · dry-run</span>
          <span
            className={cn(
              "w-2 h-2 rounded-full shrink-0",
              blocked === undefined ? "bg-outline" : blocked ? "bg-error" : "bg-success",
            )}
            aria-hidden="true"
          />
        </div>
        <span className="font-body text-body-sm text-outline">
          {blocked === undefined
            ? "Risk status unavailable"
            : blocked ? "Spending blocked by the risk engine" : "Spending allowed by the risk engine"}
        </span>
      </div>
    </aside>
  );
}
