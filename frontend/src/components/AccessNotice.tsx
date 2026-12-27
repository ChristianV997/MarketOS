import { ApiRequestError, isAccessRefusal } from "../lib/apiRequest.ts";

const MESSAGES: Record<number, string> = {
  401: "Sign in to load operator data.",
  403: "This account is not allowed to see operator data.",
  503: "Operator data is unavailable. Sign-in may not be set up on this server.",
};

/**
 * Says that operator data was refused. Pages fill missing numbers with zeros and
 * empty lists, which would otherwise read as "no alerts" or "no spend".
 */
export function AccessNotice({ error }: { error: unknown }) {
  if (!isAccessRefusal(error)) return null;
  return (
    <div role="status" className="mx-4 mt-3 rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-xs text-amber-200">
      <p className="font-semibold">{MESSAGES[(error as ApiRequestError).status]}</p>
      <p className="mt-1">Zeros and empty lists on this page mean the data was not loaded.</p>
    </div>
  );
}
