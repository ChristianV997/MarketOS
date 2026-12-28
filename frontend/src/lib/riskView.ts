/** What the Risk page shows, from GET /risk/status and GET /risk. */
export interface RiskView {
  /** undefined until the status is known: never shown as open. */
  blocked: boolean | undefined;
  reason: string;
  /** undefined until the status is known. */
  killed: boolean | undefined;
  /** An environment variable or file on the server, which the API cannot clear. */
  localHalt: boolean;
  drawdownPct: number | undefined;
  spentToday: number | undefined;
  dailyCeiling: number | undefined;
}

const num = (value: unknown): number | undefined =>
  typeof value === "number" && Number.isFinite(value) ? value : undefined;

export function riskView(
  status: Record<string, unknown> | undefined,
  risk: Record<string, unknown> | undefined,
): RiskView {
  const flag = status?.kill_switch_active;
  const killed = typeof flag === "boolean" ? flag : undefined;
  const reason = killed === true ? String(status?.kill_switch_reason ?? "") : "";
  // spend_blocked is the engine's own verdict, drawdown included.
  const verdict = status?.spend_blocked;
  let blocked: boolean | undefined;
  if (killed === true || verdict === true) blocked = true;
  else if (killed === false && verdict === false) blocked = false;

  // /risk reports drawdown as a fraction (0.3 means 30%).
  const fraction = num(risk?.drawdown_pct);

  return {
    blocked,
    reason,
    killed,
    localHalt: reason.startsWith("local halt:"),
    drawdownPct: fraction === undefined ? undefined : fraction * 100,
    spentToday: num(status?.today_spend),
    dailyCeiling: num(status?.max_daily_spend),
  };
}
