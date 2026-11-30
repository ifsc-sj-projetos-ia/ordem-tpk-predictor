// The model explains itself in log-odds; people read percentages. These two convert.

const EDGE = 1e-6;

/** Log-odds to probability. `logistic(0) === 0.5` */
export const logistic = (logOdds: number) => 1 / (1 + Math.exp(-logOdds));

/** Probability to log-odds, kept finite at 0 and 1. `logit(0.5) === 0` */
export function logit(probability: number): number {
  const p = Math.min(1 - EDGE, Math.max(EDGE, probability));
  return Math.log(p / (1 - p));
}
