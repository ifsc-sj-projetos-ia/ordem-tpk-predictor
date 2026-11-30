import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Prediction } from "../api/types";
import { REPLAY_MS, replayAt } from "./ModelThinking";
import { ModelFigure, SimulationFigure } from "./ResultsPanel";

const TRAJECTORY = [
  { trees: 1, p_tpk: 0.26 },
  { trees: 100, p_tpk: 0.6 },
  { trees: 200, p_tpk: 0.31 },
  { trees: 300, p_tpk: 0.47 },
];
const LANDED: Prediction = {
  valid: true,
  problems: [],
  model: {
    available: true,
    p_tpk: { value: 0.47 },
    p_any_death: { value: 0.8 },
    trajectory: TRAJECTORY,
  },
  notices: [],
};
const SIMULATED = {
  n: 1000,
  elapsed_ms: 140,
  p_tpk: { value: 0.17, low: 0.15, high: 0.19 },
  p_any_death: { value: 0.5 },
  rounds: { median: 4, p10: 2, p90: 7 },
  model_disagrees: false,
};

function allowMotion(allowed: boolean) {
  vi.stubGlobal("matchMedia", (query: string) => ({ matches: allowed, media: query }));
}

const shownPercent = () => document.querySelector(".result-pct")?.textContent;
const litTrees = () => document.querySelectorAll(".tree-glyph[data-lit]").length;

/** The figure while the first answer loads, then the answer landing. */
function landPrediction() {
  const view = render(<ModelFigure prediction={{ busy: true, failed: false }} />);
  view.rerender(<ModelFigure prediction={{ busy: false, failed: false, prediction: LANDED }} />);
}

describe("model replay", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["requestAnimationFrame", "cancelAnimationFrame", "performance"] });
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  it("walks the real trajectory at a steady pace and ends on the last tree", () => {
    expect(replayAt(TRAJECTORY, 0)).toBe(TRAJECTORY[0]);
    expect(replayAt(TRAJECTORY, 0.5)).toBe(TRAJECTORY[2]);
    expect(replayAt(TRAJECTORY, 1)).toBe(TRAJECTORY[3]);
  });

  it("adds the trees one sweep at a time, then lands on the prediction", () => {
    allowMotion(true);
    landPrediction();
    expect(shownPercent()).toBe("26%");
    expect(litTrees()).toBe(0);
    act(() => vi.advanceTimersByTime(REPLAY_MS * 0.3));
    expect(shownPercent()).toBe("60%");
    expect(litTrees()).toBe(8);
    act(() => vi.advanceTimersByTime(REPLAY_MS));
    expect(shownPercent()).toBe("47%");
    expect(litTrees()).toBe(24);
  });

  it("shows the answer directly when the reader asked for less motion", () => {
    allowMotion(false);
    landPrediction();
    expect(shownPercent()).toBe("47%");
    expect(litTrees()).toBe(24);
  });

  it("keeps every tree dark before any answer", () => {
    render(<ModelFigure prediction={{ busy: true, failed: false }} />);
    expect(litTrees()).toBe(0);
    expect(document.querySelectorAll(".tree-glyph.animate-tree-think")).toHaveLength(24);
  });
});

describe("simulation die", () => {
  const figure = (state: Parameters<typeof SimulationFigure>[0]["state"]) =>
    render(<SimulationFigure state={state} onRetry={() => {}} />);

  it("rolls while the first run is on its way", () => {
    figure({ status: "running" });
    expect(screen.getByTestId("rolling-die")).toBeInTheDocument();
  });

  it("rolls beside the last result while the next one runs, and stops when it lands", () => {
    const view = figure({ status: "done", simulation: SIMULATED, busy: true });
    expect(screen.getByTestId("rolling-die")).toBeInTheDocument();
    view.rerender(
      <SimulationFigure state={{ status: "done", simulation: SIMULATED }} onRetry={() => {}} />,
    );
    expect(screen.queryByTestId("rolling-die")).not.toBeInTheDocument();
    expect(screen.getByText("17%")).toBeInTheDocument();
  });
});
