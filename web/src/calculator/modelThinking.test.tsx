import { act, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Prediction, TreePath } from "../api/types";
import { PATH_MS, REPLAY_MS, replayAt, revealAt } from "./ModelThinking";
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
const PATHS: TreePath[] = [
  {
    tree: 1,
    steps: [
      { feature: "rounds_for_threats_to_drop_party", label: "x", threshold: 3, went_left: false },
      { feature: "nex_mean", label: "NEX médio", threshold: 12.5, went_left: true },
    ],
    leaf_value: 0.2,
  },
  {
    tree: 150,
    steps: [{ feature: "gm_mercy", label: "y", threshold: 0.4, went_left: true }],
    leaf_value: -0.1,
  },
  {
    tree: 300,
    steps: [{ feature: "threat_count", label: "z", threshold: 2.5, went_left: false }],
    leaf_value: 0.05,
  },
];
const WALKED: Prediction = { ...LANDED, model: { ...LANDED.model!, tree_paths: PATHS } };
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

const route = () => document.querySelector(".decision-route");
const routeLabel = () => document.querySelector(".route-label")?.textContent;

/** The figure while the first answer loads, then the answer landing. */
function landPrediction(prediction = LANDED) {
  const view = render(<ModelFigure prediction={{ busy: true, failed: false }} />);
  view.rerender(<ModelFigure prediction={{ busy: false, failed: false, prediction }} />);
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

  it("keeps every tree dark and grows a sketch of one before any answer", () => {
    render(<ModelFigure prediction={{ busy: true, failed: false }} />);
    expect(litTrees()).toBe(0);
    expect(document.querySelectorAll(".tree-glyph.animate-tree-think")).toHaveLength(24);
    expect(document.querySelectorAll(".growing-tree .animate-tree-grow")).toHaveLength(7);
  });

  it("walks each sampled tree, grows it, then lights its route down to the leaf", () => {
    const slot = PATH_MS / PATHS.length;
    expect(revealAt(TRAJECTORY, PATHS, 0)).toEqual({
      tree: { path: PATHS[0], drawn: 0, lit: 0, sink: 0 },
    });
    expect(revealAt(TRAJECTORY, PATHS, slot * 0.35).tree).toMatchObject({ drawn: 1, lit: 0 });
    expect(revealAt(TRAJECTORY, PATHS, slot * 0.99).tree).toMatchObject({ drawn: 1, lit: 3 });
    expect(revealAt(TRAJECTORY, PATHS, slot * 1.5).tree?.path).toBe(PATHS[1]);
    const counting = revealAt(TRAJECTORY, PATHS, PATH_MS + REPLAY_MS * 0.1);
    expect(counting.point).toBe(TRAJECTORY[0]);
    expect(counting.tree).toMatchObject({ path: PATHS[2], lit: 2 });
    expect(revealAt(TRAJECTORY, PATHS, PATH_MS + REPLAY_MS * 0.5).tree).toBeUndefined();
  });

  it("draws the real route before the count, then lands on the prediction", () => {
    allowMotion(true);
    landPrediction(WALKED);
    expect(shownPercent()).toBeUndefined();
    expect(route()?.getAttribute("data-tree")).toBe("1");
    act(() => vi.advanceTimersByTime((PATH_MS / 3) * 0.7));
    expect(routeLabel()).toBe("Grupo cai em > 3");
    act(() => vi.advanceTimersByTime((PATH_MS / 3) * 0.25));
    expect(routeLabel()).toBe("NEX médio ≤ 12,5");
    expect(document.querySelectorAll(".decision-route path[data-lit]")).toHaveLength(2);
    act(() => vi.advanceTimersByTime(PATH_MS * 0.7));
    expect(shownPercent()).toBe("26%");
    act(() => vi.advanceTimersByTime(REPLAY_MS));
    expect(shownPercent()).toBe("47%");
    expect(route()).toBeNull();
    expect(litTrees()).toBe(24);
  });

  // A browser stamps a frame with the time it began, which can be before the effect that asked
  // for it read performance.now(): the first frame came in with a negative elapsed and threw.
  it("starts both figures cleanly when the first frame is stamped before the request", () => {
    allowMotion(true);
    const frame = requestAnimationFrame;
    vi.stubGlobal("requestAnimationFrame", (step: FrameRequestCallback) =>
      frame(() => step(performance.now() - 20)),
    );
    landPrediction(WALKED);
    const pending = render(<SimulationFigure state={{ status: "running" }} onRetry={() => {}} />);
    pending.rerender(
      <SimulationFigure state={{ status: "done", simulation: SIMULATED }} onRetry={() => {}} />,
    );
    act(() => vi.advanceTimersByTime(16));
    expect(route()?.getAttribute("data-tree")).toBe("1");
    expect(shownPercent()).toBe("0%");
  });

  it("skips the routes when the reader asked for less motion", () => {
    allowMotion(false);
    landPrediction(WALKED);
    expect(route()).toBeNull();
    expect(shownPercent()).toBe("47%");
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
