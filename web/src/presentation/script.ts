import type { PresentationRole, TrainingReport } from "../api/types";

// What the speaker's slides say for each scripted encounter. No ML vocabulary on screen.

export const ROLE_TITLES: Record<PresentationRole, string> = {
  book_says_balanced_but_deadly: "Equilibrado pelo livro",
  easy: "Um combate fácil",
  near_certain_tpk: "Um TPK quase certo",
};

export const ROLE_LIMITATIONS: Record<PresentationRole, string> = {
  book_says_balanced_but_deadly:
    "Sem rituais e poderes de classe, agentes de NEX alto rendem menos aqui do que na mesa.",
  easy: "Posicionamento e cobertura não entram: na mesa o mestre ainda pode virar o jogo.",
  near_certain_tpk: "Fuga, negociação e reações não entram: na mesa o grupo ainda pode recuar.",
};

const MAIN_MODEL = "boosting_calibrated";
const RULEBOOK = "rulebook";

export interface MetricRow {
  label: string;
  rulebook: string;
  model: string;
}

/** The model to show against the rulebook: the shipped one, else the best other candidate. */
export function mainModelName(
  models: string[],
  rocAuc: (name: string) => number,
): string | undefined {
  if (models.includes(MAIN_MODEL)) return MAIN_MODEL;
  return models.filter((name) => name !== RULEBOOK).sort((a, b) => rocAuc(b) - rocAuc(a))[0];
}

const percent = (value: number) => `${Math.round(value * 100)}%`;
const points = (value: number) => `${(value * 100).toFixed(1).replace(".", ",")} p.p.`;
const decimal = (value: number) => value.toFixed(2).replace(".", ",");

/** Plain-language rows comparing the rulebook rule with the model on the TPK label. */
export function metricRows(report: TrainingReport): MetricRow[] {
  const tpk = report.labels.tpk;
  if (!tpk) return [];
  const metrics = tpk.test_metrics;
  const book = metrics[RULEBOOK];
  const name = mainModelName(Object.keys(metrics), (n) => metrics[n]?.roc_auc ?? 0);
  const model = name ? metrics[name] : undefined;
  if (!book || !model || !name) return [];
  const rows: MetricRow[] = [
    {
      label: "Acerta qual de dois combates é o mais perigoso",
      rulebook: percent(book.roc_auc),
      model: percent(model.roc_auc),
    },
  ];
  const bookError = tpk.reference_error[RULEBOOK];
  const modelError = tpk.reference_error[name];
  if (bookError !== undefined && modelError !== undefined)
    rows.push({
      label: "Distância média da simulação",
      rulebook: points(bookError),
      model: points(modelError),
    });
  rows.push({
    label: "Erro da probabilidade (menor é melhor)",
    rulebook: decimal(book.brier),
    model: decimal(model.brier),
  });
  return rows;
}
