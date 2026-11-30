// The presentation as a flat list of steps. Each scripted encounter reveals its parts one per step,
// in this order, so the audience sees the rulebook's answer before the model's, then the live
// simulation, then what weighed in the model's number.

export const PHASES = [
  "lineup",
  "book",
  "model",
  "simulator",
  "chart",
  "why",
  "limitation",
] as const;
export type Phase = (typeof PHASES)[number];

export type Step =
  { kind: "intro" } | { kind: "encounter"; encounter: number; phase: number } | { kind: "metrics" };

export function buildSteps(encounterCount: number): Step[] {
  const steps: Step[] = [{ kind: "intro" }];
  for (let encounter = 0; encounter < encounterCount; encounter++)
    PHASES.forEach((_, phase) => steps.push({ kind: "encounter", encounter, phase }));
  steps.push({ kind: "metrics" });
  return steps;
}

/** Index after a move, kept inside the list. */
export function moveStep(index: number, delta: number, total: number): number {
  return Math.min(total - 1, Math.max(0, index + delta));
}

/** Whether a part of an encounter is visible at this phase (parts stay once revealed). */
export function isRevealed(step: Step, phase: Phase): boolean {
  return step.kind === "encounter" && step.phase >= PHASES.indexOf(phase);
}

const NEXT_KEYS = new Set(["ArrowRight", "PageDown", " ", "Enter"]);
const PREVIOUS_KEYS = new Set(["ArrowLeft", "PageUp", "Backspace"]);

/**
 * The step delta for a key, or null. Presentation clickers send PageDown/PageUp, keyboards the
 * arrows; Home and End jump to the ends.
 */
export function keyDelta(key: string, index: number, total: number): number | null {
  if (NEXT_KEYS.has(key)) return 1;
  if (PREVIOUS_KEYS.has(key)) return -1;
  if (key === "Home") return -index;
  if (key === "End") return total - 1 - index;
  return null;
}

/** Step index from an address hash like "#passo-5" (1-based on screen), 0 when absent. */
export function stepFromHash(hash: string): number {
  const match = /^#passo-(\d+)$/.exec(hash);
  return match ? Math.max(0, Number(match[1]) - 1) : 0;
}

export function stepHash(index: number): string {
  return `#passo-${index + 1}`;
}
