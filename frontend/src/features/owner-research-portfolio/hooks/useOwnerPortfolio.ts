import { useCallback, useEffect, useMemo, useState } from "react";
import type { PortfolioReviewModel } from "../contracts/ownerResearch";
import { onAuthTokenProviderChange, readAuthToken } from "../../../lib/authToken";
import { resultToPortfolioModel } from "../lib/adaptPortfolioReadModel";
import { fetchOwnerPortfolioPayload, type PortfolioFetchResult } from "../lib/portfolioApi";

interface KeyedResult {
  /** The request (workspace + load counter) this outcome belongs to. */
  key: string;
  result: PortfolioFetchResult;
}

/**
 * Reads the portfolio read model with a single GET per load.
 * Never writes; a missing endpoint is `unavailable`, a failure is `error`, and
 * neither is ever presented as an empty (0/3) portfolio.
 *
 * The raw fetch outcome is kept, keyed to the request that produced it, and the
 * model is derived with `nowMs` so freshness keeps advancing between fetches. An
 * outcome for any other workspace or load is ignored (treated as loading), so a
 * slow response can never be shown for a workspace that did not ask for it.
 */
export function useOwnerPortfolio(
  workspaceId: string | null,
  options: { fetchImpl?: typeof fetch; nowMs?: number } = {},
): { portfolio: PortfolioReviewModel; refresh: () => void } {
  const selected = workspaceId?.trim() ? workspaceId.trim() : null;
  const [nonce, setNonce] = useState(0);
  const [hasSessionToken, setHasSessionToken] = useState(false);
  const [outcome, setOutcome] = useState<KeyedResult | null>(null);
  const { fetchImpl } = options;
  const nowMs = options.nowMs ?? Date.now();
  const currentKey = `${selected ?? ""}#${hasSessionToken ? "auth" : "anon"}#${nonce}`;

  // Clear previous workspace data immediately and re-evaluate bearer availability on session change.
  useEffect(() => {
    let active = true;
    let tokenGen = 0;
    const syncToken = () => {
      const gen = ++tokenGen;
      void readAuthToken().then((token) => {
        if (active && gen === tokenGen) setHasSessionToken(Boolean(token));
      }).catch(() => {
        if (active && gen === tokenGen) setHasSessionToken(false);
      });
    };
    syncToken();
    const unsubscribe = onAuthTokenProviderChange(() => {
      tokenGen += 1;
      setHasSessionToken(false);
      setOutcome(null);
      setNonce((value) => value + 1);
      syncToken();
    });
    return () => {
      active = false;
      unsubscribe();
    };
  }, []);

  useEffect(() => {
    if (!selected && !hasSessionToken) return undefined;
    const controller = new AbortController();
    void fetchOwnerPortfolioPayload({ workspaceId: selected, fetchImpl, signal: controller.signal }).then((result) => {
      if (!controller.signal.aborted) setOutcome({ key: currentKey, result });
    });
    return () => controller.abort();
  }, [selected, hasSessionToken, fetchImpl, currentKey]);

  const result = outcome !== null && outcome.key === currentKey ? outcome.result : null;
  // Explicit workspaceId callers keep strict expectedWorkspaceId mismatch checking in adaptPortfolioReadModel.
  // Only when selected === null and a bearer token is active do we accept the server-resolved owner workspace_id.
  const effectiveWorkspaceId =
    selected ?? (hasSessionToken && result?.kind === "ok" && result.payload && typeof result.payload === "object"
      ? String((result.payload as { workspace_id?: unknown }).workspace_id ?? "").trim() || null
      : null);
  const portfolio = useMemo(
    () => resultToPortfolioModel(result, { workspaceId: effectiveWorkspaceId, nowMs }),
    [result, effectiveWorkspaceId, nowMs],
  );
  const refresh = useCallback(() => setNonce((value) => value + 1), []);
  return { portfolio, refresh };
}
