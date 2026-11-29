import type { VerdictId } from "../api/types";

export interface Verdict {
  id: VerdictId;
  label: string;
}

// Upper bounds of each verdict, as fractions: Tranquilo < 5%, Tenso 5-15%, Perigoso 15-35%,
// Mortal above. The same cut points as the backend's verdict, so a Monte Carlo value and a
// model value read the same way.
const VERDICT_BOUNDS: Array<[upper: number, verdict: Verdict]> = [
  [0.05, { id: "calm", label: "Tranquilo" }],
  [0.15, { id: "tense", label: "Tenso" }],
  [0.35, { id: "dangerous", label: "Perigoso" }],
];

const DEADLY: Verdict = { id: "deadly", label: "Mortal" };

/** Verdict word for a TPK probability. `verdictFor(0.18).label === "Perigoso"` */
export function verdictFor(probability: number): Verdict {
  const match = VERDICT_BOUNDS.find(([upper]) => probability < upper);
  return match ? match[1] : DEADLY;
}

/** Tick positions for the risk bar, in percent of its width. */
export const VERDICT_TICKS = VERDICT_BOUNDS.map(([upper]) => upper * 100);
