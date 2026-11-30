import { logistic } from "../shared/logOdds";
import { bookVerdict, mockAnyDeath, mockTpk, nexSum } from "./mockRisk";
import type {
  Catalog,
  Contribution,
  Encounter,
  ModelReport,
  Simulation,
  SweepRequest,
  SweepPoint,
  TreePath,
} from "./types";

// Plausible stand-ins for the model's explanation, its report and the sweep, so the statistics
// screen renders without the backend. Shapes follow docs/api.md; the numbers only look like a run.

const TRAINING_RATIO = 2.75; // the mock's edge of the training range, as in mock.ts

/**
 * Log-odds contributions that move the way the mock's risk does (mockRisk.ts): VD over NEX and
 * a small party push up, protection pushes down. Largest magnitude first, like the server.
 */
function mockContributions(encounter: Encounter, catalog: Catalog): Contribution[] {
  const { ratio } = bookVerdict(encounter, catalog);
  const size = encounter.party.length;
  const meanNex = size ? nexSum(encounter) / size : 0;
  const armored = encounter.party.filter((agent) => agent.protection !== undefined).length;
  const threats = encounter.threats.reduce((sum, pick) => sum + pick.count, 0);
  const share = size ? armored / size : 0;
  const rows: Contribution[] = [
    {
      feature: "challenge_to_nex_ratio",
      label: "Razão VD/NEX",
      shap: 4.5 * (ratio - 1),
      value: ratio,
    },
    { feature: "nex_mean", label: "NEX médio", shap: 4.5 * (meanNex / 40 - 0.4), value: meanNex },
    { feature: "party_size", label: "Tamanho do grupo", shap: 0.6 * (3 - size), value: size },
    {
      feature: "armored_share",
      label: "Agentes com proteção",
      shap: -0.9 * (size ? share - 0.5 : 0),
      value: share,
    },
    {
      feature: "threat_count",
      label: "Número de ameaças",
      shap: 0.25 * (threats - 2),
      value: threats,
    },
    {
      feature: "rounds_for_threats_to_drop_party",
      label: "Rodadas para as ameaças derrubarem o grupo",
      shap: 1.2 * (ratio - 1.1),
      value: 4 / Math.max(0.25, ratio),
    },
  ];
  return rows.sort((a, b) => Math.abs(b.shap) - Math.abs(a.shap));
}

/** The encounter at each value of `vary`, answered by the mock's risk. */
export function mockSweep(request: SweepRequest, catalog: Catalog): SweepPoint[] {
  const variants = sweepVariants(request, catalog);
  return variants.map(({ x, encounter }) => ({
    x,
    p_tpk: mockTpk(encounter, catalog),
    p_any_death: mockAnyDeath(encounter, catalog),
    in_training_range: bookVerdict(encounter, catalog).ratio <= TRAINING_RATIO,
  }));
}

function sweepVariants(
  { party, threats, vary }: SweepRequest,
  catalog: Catalog,
): Array<{ x: number; encounter: Encounter }> {
  if (vary.kind === "nex")
    return catalog.nex_levels.map((nex) => ({
      x: nex,
      encounter: { party: party.map((agent) => ({ ...agent, nex })), threats },
    }));
  const others = threats.filter((pick) => pick.id !== vary.id);
  return Array.from({ length: vary.max }, (_, i) => ({
    x: i + 1,
    encounter: { party, threats: [...others, { id: vary.id, count: i + 1 }] },
  }));
}

/** Rounds and downed-agent counts for `n` runs, consistent with how many ended in TPK. */
export function mockHistograms(
  random: () => number,
  runs: { n: number; tpk: number; deaths: number; partySize: number },
): Pick<Simulation, "rounds_histogram" | "downed_histogram"> {
  const rounds = new Map<number, number>();
  const downed = new Map<number, number>();
  const bump = (map: Map<number, number>, key: number) => map.set(key, (map.get(key) ?? 0) + 1);
  for (let i = 0; i < runs.n; i++) {
    bump(rounds, 1 + Math.floor(random() * 3 + random() * 3 + random() * 2));
    if (i < runs.tpk) bump(downed, runs.partySize);
    else if (i < runs.deaths) bump(downed, 1 + Math.floor(random() * (runs.partySize - 1)));
    else bump(downed, random() < 0.35 ? 1 : 0);
  }
  const sorted = (map: Map<number, number>) => [...map.entries()].sort(([a], [b]) => a - b);
  return {
    rounds_histogram: sorted(rounds).map(([r, count]) => ({ rounds: r, count })),
    downed_histogram: sorted(downed).map(([d, count]) => ({ downed: d, count })),
  };
}

const BINS = [0.05, 0.15, 0.25, 0.35, 0.45, 0.55, 0.65, 0.75, 0.85, 0.95];
const clamp = (p: number) => Math.min(1, Math.max(0, p));

export const MOCK_MODEL_REPORT: ModelReport = {
  trained_on: { train_encounters: 39700, test_encounters: 9927 },
  metrics: [
    { model: "rulebook", label: "Regra do livro", roc_auc: 0.78, brier: 0.2, mae_vs_mc: 0.34 },
    {
      model: "boosting_calibrated",
      label: "Gradient Boosting",
      roc_auc: 0.97,
      brier: 0.07,
      mae_vs_mc: 0.05,
    },
  ],
  calibration: {
    // The rulebook's ratio read as a probability says too little at the low end and too much at
    // the high end; the calibrated model stays near the diagonal.
    rulebook: BINS.map((p, i) => ({
      predicted: p,
      observed: clamp(p * p * 1.1 + (i % 2 ? 0.03 : -0.02)),
      count: 600 + i * 40,
    })),
    boosting_calibrated: BINS.map((p, i) => ({
      predicted: p,
      observed: clamp(p + (i % 2 ? 0.02 : -0.015)),
      count: 840 - i * 30,
    })),
  },
  importance: [
    { feature: "rounds_to_drop", label: "Rodadas até o grupo cair", value: 1.93 },
    { feature: "vd_over_nex", label: "VD somado ÷ NEX somado", value: 1.41 },
    { feature: "threat_damage", label: "Dano por rodada das ameaças", value: 0.88 },
    { feature: "party_hit_points", label: "PV somados do grupo", value: 0.74 },
    { feature: "mean_nex", label: "NEX médio do grupo", value: 0.52 },
    { feature: "party_size", label: "Agentes no grupo", value: 0.37 },
    { feature: "armored_share", label: "Agentes com proteção", value: 0.21 },
    { feature: "threat_count", label: "Ameaças no combate", value: 0.16 },
  ],
  learning_curve: [
    { rows: 500, model: 0.86, logistic: 0.89 },
    { rows: 1000, model: 0.9, logistic: 0.91 },
    { rows: 2500, model: 0.93, logistic: 0.92 },
    { rows: 5000, model: 0.95, logistic: 0.925 },
    { rows: 10000, model: 0.96, logistic: 0.93 },
    { rows: 20000, model: 0.965, logistic: 0.93 },
    { rows: 39700, model: 0.97, logistic: 0.93 },
  ],
};

// The mock's base rate in log-odds: an average training encounter ends in TPK about 12% of the time.
const MOCK_BASE_LOG_ODDS = -2;

/**
 * A made-up path from the base rate to `tpk` over 300 trees, ending exactly on `tpk`, shaped
 * like the real booster's: fast at first, then settling with a little overshoot.
 */
export function mockTrajectory(tpk: number) {
  const target = Math.log(tpk / (1 - tpk));
  return Array.from({ length: 32 }, (_, i) => {
    const trees = Math.round(1 + (299 * i) / 31);
    const done = 1 - Math.exp(-trees / 60) * Math.cos(trees / 50);
    const p_tpk =
      i === 31 ? tpk : logistic(MOCK_BASE_LOG_ODDS + (target - MOCK_BASE_LOG_ODDS) * done);
    return { trees, p_tpk };
  });
}

/** The explanation fields of /predict: contributions, the base rate and the uncalibrated chance. */
export function mockExplanation(encounter: Encounter, catalog: Catalog) {
  const contributions = mockContributions(encounter, catalog);
  const sum = contributions.reduce((total, c) => total + c.shap, 0);
  return {
    contributions,
    base_log_odds: MOCK_BASE_LOG_ODDS,
    raw_p_tpk: logistic(MOCK_BASE_LOG_ODDS + sum),
  };
}

/**
 * Routes down three made-up trees (first, middle, last), asking the mock's own features about
 * this encounter, so the reveal draws a real-looking path. `went_left` follows the values.
 */
export function mockTreePaths(encounter: Encounter, catalog: Catalog): TreePath[] {
  const asked = mockContributions(encounter, catalog).filter((c) => c.value !== undefined);
  return [1, 150, 300].map((tree, t) => {
    const steps = Array.from({ length: 3 + ((tree + t) % 3) }, (_, i) => {
      const c = asked[(i + t) % asked.length] as Contribution;
      const value = c.value as number;
      // A cut a little to one side of the value, the side changing step by step.
      const threshold = Math.round((value + (i % 2 ? -0.5 : 0.5) * (1 + value / 4)) * 10) / 10;
      return { feature: c.feature, label: c.label, threshold, went_left: value <= threshold };
    });
    const leaf_value = 0.02 * (asked[t]?.shap ?? 0);
    return { tree, steps, leaf_value };
  });
}
