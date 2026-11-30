import type { Contribution, Encounter, ModelEstimate, ModelMetric, SweepPoint } from "../api/types";
import { featureLabel } from "../shared/labels";
import { logit } from "../shared/logOdds";

// The pure shaping behind the statistics charts: what each chart draws, without Recharts.

export interface ContributionRow {
  label: string;
  shap: number;
}

/**
 * The `top` contributions by size, the rest folded into one "Outras" row, so the chart stays
 * readable in a narrow column whatever the feature count. Largest first.
 */
export function contributionRows(contributions: Contribution[], top = 6): ContributionRow[] {
  const sorted = [...contributions].sort((a, b) => Math.abs(b.shap) - Math.abs(a.shap));
  const rows = sorted.slice(0, top).map((c) => ({ label: featureLabel(c), shap: c.shap }));
  const rest = sorted.slice(top);
  const restSum = rest.reduce((sum, c) => sum + c.shap, 0);
  if (rest.length && Math.abs(restSum) >= 0.005)
    rows.push({ label: `Outras ${rest.length}`, shap: restSum });
  return rows;
}

/** The threat a count sweep varies: the one with the most copies, the first picked on a tie. */
export function sweptThreat(encounter: Encounter): string | undefined {
  const most = encounter.threats.reduce<Encounter["threats"][number] | undefined>(
    (best, pick) => (!best || pick.count > best.count ? pick : best),
    undefined,
  );
  return most?.id;
}

/** The party's NEX when every agent shares one, else the lowest: the point marked on the NEX sweep. */
export function partyNex(encounter: Encounter): number | undefined {
  const levels = encounter.party.map((agent) => agent.nex);
  return levels.length ? Math.min(...levels) : undefined;
}

/** The sweep point at the encounter as it is now, to mark on the curve. */
export function currentPoint(points: SweepPoint[], x?: number): SweepPoint | undefined {
  return points.find((point) => point.x === x);
}

/** Histogram rows as shares of all runs, the form both simulation histograms plot. */
export function histogramShares<K extends string>(
  rows: Array<Record<K, number> & { count: number }>,
  key: K,
): Array<{ x: number; share: number }> {
  const total = rows.reduce((sum, row) => sum + row.count, 0);
  return rows.map((row) => ({ x: row[key], share: total ? row.count / total : 0 }));
}

/**
 * Round percentage ticks from 0 up past `max`, about four of them, so an axis never prints 23%
 * or 8%. `percentTicks(0.29) → [0, 0.1, 0.2, 0.3]`
 */
export function percentTicks(max: number): number[] {
  const steps = [0.05, 0.1, 0.2, 0.25, 0.5];
  const step = steps.find((s) => max / s <= 4) ?? 0.5;
  const count = Math.max(1, Math.ceil(max / step - 1e-9));
  return Array.from({ length: count + 1 }, (_, i) => Math.round(i * step * 100) / 100);
}

export type MetricKey = "roc_auc" | "brier" | "mae_vs_mc";

const HIGHER_IS_BETTER: Record<MetricKey, boolean> = {
  roc_auc: true,
  brier: false,
  mae_vs_mc: false,
};

/** The model id with the better value of one metric, so the table can mark it. */
export function bestModel(metrics: ModelMetric[], key: MetricKey): string | undefined {
  const sign = HIGHER_IS_BETTER[key] ? -1 : 1;
  const sorted = [...metrics].sort((a, b) => sign * (a[key] - b[key]));
  return sorted[0]?.model;
}

export interface WaterfallStep {
  kind: "base" | "feature" | "rest" | "calibration";
  label: string;
  /** The feature's value in this encounter, when the server sends it. */
  value?: number;
  /** Where the step starts and ends, in log-odds. */
  from: number;
  to: number;
}

/**
 * How the model reached its number: the base rate, the `top` largest contributions, the rest
 * folded into one step, then calibration up or down to the shown chance. All in log-odds, so the
 * steps add up exactly; undefined when the server sends no base rate.
 */
export function waterfallSteps(model: ModelEstimate, top = 5): WaterfallStep[] | undefined {
  const { base_log_odds: base, contributions, p_tpk } = model;
  if (base === undefined || !contributions?.length || !p_tpk) return undefined;
  const sorted = [...contributions].sort((a, b) => Math.abs(b.shap) - Math.abs(a.shap));
  // "Outros 1" would hide a feature behind a fold of one: show it instead.
  const shown = sorted.length === top + 1 ? top + 1 : top;
  const steps: WaterfallStep[] = [{ kind: "base", label: "Combate médio", from: base, to: base }];
  let at = base;
  const add = (step: Omit<WaterfallStep, "from" | "to">, shap: number) => {
    steps.push({ ...step, from: at, to: at + shap });
    at += shap;
  };
  for (const c of sorted.slice(0, shown))
    add({ kind: "feature", label: featureLabel(c), value: c.value }, c.shap);
  const rest = sorted.slice(shown);
  if (rest.length)
    add(
      { kind: "rest", label: `Outros ${rest.length}` },
      rest.reduce((sum, c) => sum + c.shap, 0),
    );
  const raw = model.raw_p_tpk === undefined ? at : logit(model.raw_p_tpk);
  steps.push({ kind: "calibration", label: "Calibração", from: raw, to: logit(p_tpk.value) });
  return steps;
}
