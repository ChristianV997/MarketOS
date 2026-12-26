/** What the Risk page shows, from GET /risk/status and GET /risk. */
export interface RiskView {
  /** undefined until the status is known: never shown as open. */
  blocked: boolean | undefined;
  reason: string;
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
  const killed = status?.kill_switch_active;
  const remaining = num(status?.daily_spend_remaining);
  let blocked: boolean | undefined;
  if (killed === true || (remaining !== undefined && remaining <= 0)) blocked = true;
  else if (killed === false && remaining !== undefined) blocked = false;

  // /risk reports drawdown as a fraction (0.3 means 30%).
  const fraction = num(risk?.drawdown_pct);

  return {
    blocked,
    reason: killed === true ? String(status?.kill_switch_reason ?? "") : "",
    drawdownPct: fraction === undefined ? undefined : fraction * 100,
    spentToday: num(status?.today_spend),
    dailyCeiling: num(status?.max_daily_spend),
  };
}
