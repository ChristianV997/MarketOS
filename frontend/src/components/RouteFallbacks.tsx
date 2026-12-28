import { Link } from "react-router-dom";

const BOX = "m-6 max-w-lg rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 text-sm text-amber-200";

/**
 * A screen that threw while loading or drawing. The usual cause on a deployed
 * app is a tab opened before a release asking for a file the release replaced.
 */
export function RouteError() {
  return (
    <div role="alert" className={BOX}>
      <p className="font-semibold">This screen could not be shown.</p>
      <p className="mt-1">Reload the page. If the app was just updated, that is enough.</p>
      <button type="button" onClick={() => window.location.reload()} className="mt-3 rounded bg-white/10 px-3 py-1.5 text-xs">
        Reload
      </button>
    </div>
  );
}

export function NotFound() {
  return (
    <div role="status" className={BOX}>
      <p className="font-semibold">There is no screen at this address.</p>
      <Link to="/" className="mt-2 inline-block underline">Go to the dashboard</Link>
    </div>
  );
}
