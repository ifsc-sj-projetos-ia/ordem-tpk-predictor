import { fireEvent, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { MockTpkApi } from "../api/mock";
import { MOCK_CATALOG } from "../api/mockCatalog";
import { suggestedSheet } from "../api/mockRules";
import { renderScreen } from "../test-render";
import {
  bestModel,
  contributionRows,
  currentPoint,
  histogramShares,
  partyNex,
  percentTicks,
  sweptThreat,
  waterfallSteps,
} from "./chartData";
import { logistic, logit } from "../shared/logOdds";
import { Calculator } from "../calculator/Calculator";
import { EncounterStats } from "./EncounterStats";
import { ModelReportView } from "./ModelReport";

const contribution = (label: string, shap: number) => ({ feature: label, label, shap });

describe("chart data", () => {
  it("keeps the largest contributions and folds the rest into one row", () => {
    const rows = contributionRows(
      [
        contribution("a", 0.1),
        contribution("b", -2),
        contribution("c", 0.5),
        contribution("d", 0.2),
        contribution("e", 0.3),
      ],
      3,
    );
    expect(rows).toEqual([
      { label: "b", shap: -2 },
      { label: "c", shap: 0.5 },
      { label: "e", shap: 0.3 },
      { label: "Outras 2", shap: expect.closeTo(0.3) },
    ]);
    expect(contributionRows([contribution("a", 1)], 3)).toHaveLength(1);
  });

  it("builds the waterfall from the base rate to the calibrated number", () => {
    const contributions = [1, -0.5, 0.25, 0.1].map((shap, i) => ({
      feature: `f${i}`,
      label: `F${i}`,
      shap,
      value: i,
    }));
    const steps = waterfallSteps(
      {
        available: true,
        base_log_odds: -2,
        raw_p_tpk: logistic(-1.15),
        p_tpk: { value: 0.2 },
        contributions,
      },
      2,
    )!;
    expect(steps.map((s) => s.kind)).toEqual(["base", "feature", "feature", "rest", "calibration"]);
    expect(steps[1]).toMatchObject({ label: "F0", value: 0, from: -2, to: -1 });
    expect(steps[3]).toMatchObject({ label: "Outros 2", to: expect.closeTo(-1.15) });
    expect(steps[4]!.from).toBeCloseTo(-1.15);
    expect(logistic(steps[4]!.to)).toBeCloseTo(0.2);
    expect(
      waterfallSteps({ available: true, p_tpk: { value: 0.2 }, contributions }),
    ).toBeUndefined();
    expect(logit(logistic(1.3))).toBeCloseTo(1.3);
    expect(Number.isFinite(logit(0))).toBe(true);
  });

  it("varies the most numerous threat and marks the encounter as it is", () => {
    const encounter = {
      party: [suggestedSheet("combatant", 15), suggestedSheet("occultist", 15)],
      threats: [
        { id: "x", count: 1 },
        { id: "y", count: 3 },
        { id: "z", count: 3 },
      ],
    };
    expect(sweptThreat(encounter)).toBe("y");
    expect(sweptThreat({ party: [], threats: [] })).toBeUndefined();
    expect(partyNex(encounter)).toBe(15);
    const points = [1, 2, 3].map((x) => ({
      x,
      p_tpk: x / 10,
      p_any_death: x / 5,
      in_training_range: true,
    }));
    expect(currentPoint(points, 2)?.p_tpk).toBe(0.2);
    expect(currentPoint(points, 9)).toBeUndefined();
  });

  it("turns histogram counts into shares and picks round ticks", () => {
    expect(
      histogramShares(
        [
          { rounds: 2, count: 1 },
          { rounds: 3, count: 3 },
        ],
        "rounds",
      ),
    ).toEqual([
      { x: 2, share: 0.25 },
      { x: 3, share: 0.75 },
    ]);
    expect(percentTicks(0.29)).toEqual([0, 0.1, 0.2, 0.3]);
    expect(percentTicks(0.12)).toEqual([0, 0.05, 0.1, 0.15]);
  });

  it("knows which side of each metric is better", () => {
    const metrics = [
      { model: "rulebook", label: "", roc_auc: 0.78, brier: 0.2, mae_vs_mc: 0.34 },
      { model: "boosting_calibrated", label: "", roc_auc: 0.97, brier: 0.07, mae_vs_mc: 0.05 },
    ];
    expect(bestModel(metrics, "roc_auc")).toBe("boosting_calibrated");
    expect(bestModel(metrics, "brier")).toBe("boosting_calibrated");
    expect(bestModel([{ ...metrics[0]!, brier: 0.01 }, metrics[1]!], "brier")).toBe("rulebook");
  });
});

const api = () => new MockTpkApi(undefined, async () => undefined);

describe("EncounterStats", () => {
  const renderCalculator = () => renderScreen(<Calculator api={api()} catalog={MOCK_CATALOG} />);

  it("explains the encounter with contributions and both what-if curves", async () => {
    renderCalculator();
    const waterfall = await screen.findByRole("figure", {
      name: "Como o modelo chegou nesse número",
    });
    const steps = within(waterfall).getAllByRole("listitem");
    expect(steps[0]).toHaveTextContent(/^Combate médio/);
    expect(steps.at(-2)).toHaveTextContent(/^Calibração/);
    expect(steps.at(-1)).toHaveTextContent(/^Modelo/);
    const byCount = await screen.findByRole("table", { name: /^Risco com mais .*chance de TPK/ });
    expect(within(byCount).getAllByRole("row")).toHaveLength(1 + 8);
    expect(within(byCount).getByText(/^8× /)).toBeInTheDocument();
    const byNex = await screen.findByRole("table", { name: /^Risco por NEX/ });
    expect(within(byNex).getByText("NEX 50")).toBeInTheDocument();
  });

  it("adds the simulation's charts once it runs", async () => {
    renderCalculator();
    await screen.findByText(/^alguma morte/);
    expect(screen.getByText("Sem simulação ainda.")).toBeInTheDocument();
    fireEvent.click(await screen.findByRole("button", { name: "Simular 1.000 combates" }));
    expect(await screen.findByRole("table", { name: "Rodadas por combate" })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: "Agentes caídos por combate" })).toBeInTheDocument();
    const comparison = screen.getByRole("table", { name: "Modelo contra simulação" });
    expect(within(comparison).getByText("Alguma morte")).toBeInTheDocument();
  });

  it("asks for a threat before it explains anything", () => {
    const party = [suggestedSheet("combatant", 10)];
    renderScreen(
      <EncounterStats
        api={api()}
        catalog={MOCK_CATALOG}
        encounter={{ party, threats: [] }}
        simulation={{ status: "idle" }}
      />,
    );
    expect(screen.getByText("Escolha uma ameaça.")).toBeInTheDocument();
  });
});

describe("ModelReportView", () => {
  it("shows the model against the rulebook and the training charts", async () => {
    renderScreen(<ModelReportView api={api()} />);
    const metrics = await screen.findByRole("table", { name: "Modelo contra a regra do livro" });
    expect(within(metrics).getByRole("rowheader", { name: /ROC-AUC/ })).toBeInTheDocument();
    expect(within(metrics).getByText("0,97")).toBeInTheDocument();
    expect(screen.getByText(/39\.700 combates de treino/)).toBeInTheDocument();
    expect(screen.getByRole("table", { name: /Calibração/ })).toBeInTheDocument();
    expect(screen.getByRole("table", { name: /ROC-AUC no teste/ })).toBeInTheDocument();
  });

  it("says so when the server has no report yet", async () => {
    const bare = api();
    bare.model = () => Promise.reject(new Error("404"));
    renderScreen(<ModelReportView api={bare} />);
    expect(await screen.findByText(/ainda não publica/)).toBeInTheDocument();
  });
});
