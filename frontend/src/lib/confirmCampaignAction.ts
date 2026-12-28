/**
 * The campaign controls that start spend, raise it or end a campaign ask first.
 * Pause and hold only slow things down, so they stay one click.
 */
const QUESTIONS: Record<string, (target: string) => string> = {
  launch: (target) => `Launch a TikTok campaign for "${target}"?`,
  scale: (target) => `Scale campaign ${target}? This raises what it may spend.`,
  kill: (target) => `Kill campaign ${target}?`,
};

/** Runs `act` unless the action needs a yes and `ask` does not get one. */
export function confirmCampaignAction(
  action: string,
  target: string,
  act: () => void,
  ask: (question: string) => boolean = (question) => window.confirm(question),
): void {
  const question = QUESTIONS[action];
  if (!question || ask(question(target))) act();
}
