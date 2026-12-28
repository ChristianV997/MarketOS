/** Turning the kill switch off lets money be spent again, so it asks first. */
export function resumeSpend(run: () => void, confirm: (message: string) => boolean = (m) => window.confirm(m)): void {
  if (confirm("Turn the kill switch off? Ad spend can start again, unless another limit such as drawdown or the daily cap still blocks it.")) run();
}
