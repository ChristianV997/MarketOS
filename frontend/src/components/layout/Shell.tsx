import { useCallback, useEffect, useRef, useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { Menu, X } from "lucide-react";
import Sidebar from "./Sidebar";
import {
  DRAWER_MEDIA_QUERY,
  NAV_SCRIM_ID,
  NAV_TOGGLE_ID,
  OPERATOR_MAIN_ID,
  SIDEBAR_NAV_ID,
  SKIP_TO_MAIN_ID,
  isDrawerMode,
  mainContentIsInert,
  navigationToggleLabel,
  shouldCloseDrawerOnKey,
  shouldCloseDrawerOnSkip,
} from "./sidebarDrawer";
import { LIVE_STATUS_LABEL, useWebSocket } from "@/hooks/useWebSocket";
import { OperatorJourneyBar } from "@/components/OperatorJourneyBar";
import { OperatorSessionControl } from "@/components/OperatorSessionControl";
import { useWsStore } from "@/store/ws";
import { useRuntimeStore } from "@/runtimeStore";
import { useSnapshot } from "@/lib/api";
import { AccessNotice } from "@/components/AccessNotice";
import { LoadFailureNotice } from "@/components/LoadFailureNotice";
import { isAccessRefusal } from "@/lib/apiRequest";
import { cn } from "@/lib/utils";
import { capturePageview } from "@/lib/posthog";
import { reportedError } from "@/lib/utils";
import type { WsEvent } from "@/types";

const PHASE_COLORS: Record<string, string> = {
  RESEARCH: "bg-secondary-container text-on-secondary-container border-outline-variant",
  EXPLORE:  "bg-warning-container text-on-warning-container border-warning/30",
  VALIDATE: "bg-tertiary-container text-on-tertiary-container border-tertiary/30",
  SCALE:    "bg-success-container text-on-success-container border-success/30",
};

function readDrawerMode(): boolean {
  if (typeof window === "undefined") return false;
  return isDrawerMode(window.innerWidth);
}

export default function Shell() {
  const location = useLocation();
  useEffect(() => {
    capturePageview(location.pathname); // no-op unless VITE_POSTHOG_KEY is set
  }, [location.pathname]);

  const handleMessage = useWsStore((s) => s.handleMessage);
  const appendRuntimeEvent = useRuntimeStore((s) => s.append);
  const onMessage = useCallback(
    (ev: WsEvent) => {
      handleMessage(ev);
      // ReplayInspector (the /replay page) reads from useRuntimeStore, the
      // same store the legacy tab-based app's useMetrics hook feeds — keep
      // both stores populated from this one websocket connection rather
      // than opening a second one.
      appendRuntimeEvent(ev as any);
    },
    [handleMessage, appendRuntimeEvent]
  );
  const { connected, status: liveStatus } = useWebSocket(onMessage);

  const wsSnap    = useWsStore((s) => s.snapshot);
  const { data: restSnap, error: snapError } = useSnapshot({ enabled: !(connected && wsSnap !== null) });

  const snap   = wsSnap ?? (reportedError(restSnap) ? undefined : restSnap);
  const phase  = snap?.phase ?? "—";
  const cycles = snap?.cycle;
  const roas   = snap?.avg_roas;

  const [drawerMode, setDrawerMode] = useState(readDrawerMode);
  const [navOpen, setNavOpen] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const mainRef = useRef<HTMLElement>(null);
  const firstRender = useRef(true);
  const focusMainAfterDrawerClose = useRef(false);
  const mainInert = mainContentIsInert(drawerMode, navOpen);

  useEffect(() => {
    if (typeof window === "undefined") return;
    const media = window.matchMedia(DRAWER_MEDIA_QUERY);
    const sync = () => {
      const next = media.matches;
      setDrawerMode(next);
      if (!next) setNavOpen(false);
    };
    sync();
    media.addEventListener("change", sync);
    return () => media.removeEventListener("change", sync);
  }, []);

  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      setNavOpen(false);
      return;
    }
    // Close any mobile drawer, then focus main once inert is cleared (below).
    focusMainAfterDrawerClose.current = true;
    setNavOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!navOpen || !drawerMode) return;
    const first = document.querySelector<HTMLElement>(`#${SIDEBAR_NAV_ID} a`);
    first?.focus();
  }, [navOpen, drawerMode]);

  // Skip-to-main / route change may close a drawer first; focus main after inert clears.
  // Escape / scrim restore the toggle instead and do not set focusMainAfterDrawerClose.
  // pathname is a dependency so onNavigate-close-then-route still focuses main when
  // navOpen was already false before the location update.
  useEffect(() => {
    if (!focusMainAfterDrawerClose.current) return;
    if (navOpen || mainContentIsInert(drawerMode, navOpen)) return;
    focusMainAfterDrawerClose.current = false;
    mainRef.current?.focus();
  }, [drawerMode, navOpen, location.pathname]);

  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (!shouldCloseDrawerOnKey(event.key, { open: navOpen, drawerMode })) return;
      event.preventDefault();
      setNavOpen(false);
      toggleRef.current?.focus();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [navOpen, drawerMode]);

  const toggleLabel = navigationToggleLabel(navOpen);

  const activateSkipToMain = () => {
    // Keep hash navigation for no-JS fallbacks, but move focus reliably for
    // keyboard users (matches ClientShell). Close an open mobile drawer first
    // so the landmark is not covered or inert.
    if (shouldCloseDrawerOnSkip(drawerMode, navOpen)) {
      focusMainAfterDrawerClose.current = true;
      setNavOpen(false);
      return;
    }
    mainRef.current?.focus();
  };

  return (
    <div className="relative flex h-screen bg-surface text-on-surface font-body antialiased overflow-hidden">
      {/* First in tab order on every viewport so the rail can be skipped. */}
      <a
        id={SKIP_TO_MAIN_ID}
        href={`#${OPERATOR_MAIN_ID}`}
        className="absolute left-3 top-2 z-[70] rounded bg-surface-container-high border border-outline-variant px-3 py-2 text-sm text-on-surface opacity-0 pointer-events-none focus:opacity-100 focus:pointer-events-auto focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
        onClick={activateSkipToMain}
      >
        Skip to main content
      </a>

      <Sidebar
        drawerMode={drawerMode}
        open={!drawerMode || navOpen}
        onNavigate={() => {
          if (drawerMode) setNavOpen(false);
        }}
      />

      {drawerMode && navOpen ? (
        <button
          id={NAV_SCRIM_ID}
          type="button"
          aria-label="Dismiss navigation"
          className="fixed top-12 inset-x-0 bottom-0 z-30 bg-surface-dim/80 md:hidden"
          onClick={() => {
            setNavOpen(false);
            toggleRef.current?.focus();
          }}
        />
      ) : null}

      <div className="relative flex-1 flex flex-col overflow-hidden min-w-0">
        <header className="relative z-50 h-12 md:h-14 shrink-0 flex items-center justify-between gap-2 px-3 md:px-gutter-xl border-b border-outline-variant bg-surface-container-lowest overflow-x-auto">
          <div className="flex items-center gap-2 md:gap-gutter-md min-w-0">
            <button
              ref={toggleRef}
              id={NAV_TOGGLE_ID}
              type="button"
              className="md:hidden inline-flex h-8 w-8 shrink-0 items-center justify-center rounded border border-outline-variant bg-surface-container-high text-on-surface-variant hover:text-on-surface hover:bg-surface-container-highest transition-colors duration-state-change focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
              aria-controls={SIDEBAR_NAV_ID}
              aria-expanded={drawerMode ? navOpen : undefined}
              aria-label={toggleLabel}
              onClick={() => setNavOpen((value) => !value)}
            >
              {navOpen ? <X size={16} aria-hidden="true" /> : <Menu size={16} aria-hidden="true" />}
            </button>
            <span className="hidden min-[380px]:inline font-headline text-sm font-semibold tracking-tight text-on-surface md:hidden">
              Market<span className="text-primary">OS</span>
            </span>
            <div className="hidden lg:flex flex-col min-w-0">
              <span className="font-mono text-[10px] uppercase tracking-wider text-outline leading-none">
                MARKETOS OPS HUB / SUPERVISED v2.0
              </span>
              <span className="font-headline text-title-sm text-on-surface leading-tight truncate">
                Command Center
              </span>
            </div>
          </div>

          <div className="flex items-center gap-gutter-sm shrink-0">
            <div className="hidden sm:flex items-center gap-gutter-sm px-gutter-sm py-1 rounded bg-surface-container border border-outline-variant tabular-nums">
              <span className="font-mono text-mono-sm text-outline">
                cycle <span className="text-on-surface font-semibold">{cycles?.toLocaleString() ?? "—"}</span>
              </span>
              <span className="text-outline-variant" aria-hidden="true">|</span>
              <span className="font-mono text-mono-sm text-outline">
                ROAS {roas == null
                  ? <span className="text-outline">—</span>
                  : <span className={roas >= 1.2 ? "text-success font-semibold" : "text-error font-semibold"}>{roas.toFixed(2)}×</span>}
              </span>
              <span className="text-outline-variant" aria-hidden="true">|</span>
              <span
                className={cn(
                  "text-[11px] font-label font-semibold px-2 py-0.5 rounded-full border shrink-0",
                  PHASE_COLORS[phase] ?? "bg-surface-container-high text-on-surface-variant border-outline-variant"
                )}
              >
                {phase}
              </span>
            </div>

            <OperatorSessionControl />

            <div
              className={cn(
                "inline-flex items-center gap-1.5 px-gutter-sm py-1 rounded-full shrink-0",
                connected
                  ? "bg-success-container text-on-success-container"
                  : "bg-error-container text-on-error-container"
              )}
              role="status"
              aria-live="polite"
            >
              <span
                aria-hidden="true"
                className={cn(
                  "inline-block w-2 h-2 rounded-full shrink-0",
                  connected ? "bg-success animate-pulse-slow" : "bg-error"
                )}
              />
              <span className="font-label text-[11px] font-semibold uppercase tracking-wide">
                {LIVE_STATUS_LABEL[liveStatus]}
              </span>
            </div>
          </div>
        </header>

        <main
          ref={mainRef}
          id={OPERATOR_MAIN_ID}
          tabIndex={-1}
          aria-label="Operator workspace"
          aria-hidden={mainInert || undefined}
          {...(mainInert ? { inert: "" } : {})}
          className="min-w-0 flex-1 overflow-auto outline-none focus-visible:ring-2 focus-visible:ring-primary"
        >
          <OperatorJourneyBar pathname={location.pathname} />
          {!snap && isAccessRefusal(snapError) ? <AccessNotice error={snapError} /> : <LoadFailureNotice />}
          <Outlet />
        </main>
      </div>
    </div>
  );
}
