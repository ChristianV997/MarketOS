/** Turning the kill switch off lets money be spent again, so it asks first. */
export function resumeSpend(run: () => void, confirm: (message: string) => boolean = (m) => window.confirm(m)): void {
  if (confirm("Turn the kill switch off? New ad spend will be allowed again, up to the daily limit.")) run();
}
