import { useEffect, useRef } from "react";
import { Outlet, Link, useLocation } from "react-router-dom";
import { ArrowLeft, Building2 } from "lucide-react";

const CLIENT_TITLE = "Client workspace · MarketOS";

/**
 * Dedicated layout for the client CRM workspace.
 * Kept strictly separate from the operator Shell and Sidebar:
 * - Does not subscribe to operator WebSocket or runtime metrics
 * - Supplies its own landmark container
 * - Labels the view as the client view; it makes no claim about data isolation,
 *   because isolation is enforced by the server, not by this layout.
 *
 * Route changes inside the client area move focus to the <main> landmark and
 * keep a client-specific document title, so a keyboard or screen-reader user
 * is told that the page changed.
 */
export default function ClientShell() {
  const { pathname } = useLocation();
  const main = useRef<HTMLElement>(null);
  const firstRender = useRef(true);

  useEffect(() => {
    const previous = document.title;
    document.title = CLIENT_TITLE;
    return () => {
      document.title = previous;
    };
  }, []);

  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    main.current?.focus();
  }, [pathname]);

  return (
    <div className="min-h-screen bg-[#13121B] text-[#E4E1EE] flex flex-col">
      <a
        href="#client-main"
        onClick={() => {
          main.current?.focus();
        }}
        className="sr-only focus:not-sr-only focus:absolute focus:left-3 sm:focus:left-5 focus:top-2 focus:z-50 focus:rounded focus:border focus:border-[#302F3E] focus:bg-[#1F1F28] focus:px-3 focus:py-2 focus:text-xs sm:focus:text-sm focus:font-medium focus:text-[#E4E1EE] focus:shadow-lg focus:outline-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF]"
      >
        Skip to main content
      </a>
      <header className="shrink-0 flex flex-wrap items-center justify-between gap-x-4 gap-y-1 px-3 sm:px-5 py-1 min-h-12 border-b border-[#302F3E] bg-[#0E0D16]">
        <div className="flex min-w-0 items-center gap-2 sm:gap-3">
          <nav aria-label="Switch view">
            <Link
              to="/"
              className="flex min-h-[44px] min-w-[44px] items-center gap-1.5 rounded px-2 text-xs text-[#C7C4D8] hover:text-[#E4E1EE] transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF]"
              aria-label="Return to operator dashboard"
            >
              <ArrowLeft size={14} aria-hidden="true" />
              <span>Operator</span>
            </Link>
          </nav>
          <span aria-hidden="true" className="text-[#302F3E]">|</span>
          <div className="flex min-w-0 items-center gap-2">
            <Building2 size={15} aria-hidden="true" className="shrink-0 text-[#C3C0FF]" />
            <span className="truncate text-sm font-semibold tracking-tight text-[#E4E1EE]">
              Client <span className="text-[#C3C0FF]">Workspace</span>
            </span>
          </div>
        </div>
      </header>

      <main
        ref={main}
        id="client-main"
        tabIndex={-1}
        aria-label="Client workspace"
        className="flex-1 overflow-auto focus:outline-none focus-visible:outline focus-visible:outline-2 focus-visible:outline-[#C3C0FF]"
      >
        <Outlet />
      </main>
    </div>
  );
}
