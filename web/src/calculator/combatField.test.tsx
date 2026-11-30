import { act, render } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Simulation } from "../api/types";
import { allocatePips, drawField, PIPS, SETTLE_MS, shuffled } from "./CombatField";
import { SimulationFigure } from "./ResultsPanel";

const SIMULATED: Simulation = {
  n: 1000,
  elapsed_ms: 140,
  p_tpk: { value: 0.17, low: 0.15, high: 0.19 },
  p_any_death: { value: 0.5 },
  rounds: { median: 4, p10: 2, p90: 7 },
  model_disagrees: false,
};

const pips = (outcome: string) =>
  document.querySelectorAll(`.combat-pip[data-outcome="${outcome}"]`).length;
const shownPercent = () => document.querySelector(".result-pct")?.textContent;

describe("pip allocation", () => {
  it("splits the grid by the response's proportions and always fills it", () => {
    expect(allocatePips(0.17, 0.5)).toEqual({ tpk: 17, death: 33, safe: 50 });
    expect(allocatePips(0, 0)).toEqual({ tpk: 0, death: 0, safe: 100 });
    expect(allocatePips(1, 1)).toEqual({ tpk: 100, death: 0, safe: 0 });
    for (const [tpk, death] of [
      [0.333, 0.666],
      [0.005, 0.995],
      [0.125, 0.375],
    ] as const) {
      const counts = allocatePips(tpk, death);
      expect(counts.tpk + counts.death + counts.safe).toBe(PIPS);
      expect(Math.abs(counts.tpk - tpk * PIPS)).toBeLessThan(1);
    }
  });

  it("never gives the dimmer red a negative share when a TPK leaves no one dead", () => {
    expect(allocatePips(0.4, 0.3)).toEqual({ tpk: 40, death: 0, safe: 60 });
  });

  it("shuffles the same way for the same seed and keeps every item", () => {
    const items = Array.from({ length: 20 }, (_, i) => i);
    expect(shuffled(items, 7)).toEqual(shuffled(items, 7));
    expect([...shuffled(items, 7)].sort((a, b) => a - b)).toEqual(items);
  });

  it("draws a field with the exact counts and every pip settling once", () => {
    const field = drawField(0.17, 0.5);
    expect(field.outcomes.filter((o) => o === "tpk")).toHaveLength(17);
    expect(new Set(field.order).size).toBe(PIPS);
  });
});

describe("simulation reveal", () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ["requestAnimationFrame", "cancelAnimationFrame", "performance"] });
  });
  afterEach(() => {
    vi.useRealTimers();
    vi.unstubAllGlobals();
  });

  const land = () => {
    const view = render(<SimulationFigure state={{ status: "running" }} onRetry={() => {}} />);
    expect(document.querySelectorAll(".combat-pip.animate-pip-roll")).toHaveLength(PIPS);
    view.rerender(
      <SimulationFigure state={{ status: "done", simulation: SIMULATED }} onRetry={() => {}} />,
    );
  };

  it("settles the pips and counts the number up to the real result", () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: true, media: query }));
    land();
    expect(shownPercent()).toBe("0%");
    act(() => vi.advanceTimersByTime(SETTLE_MS / 2));
    const half = pips("tpk") + pips("death") + pips("safe");
    expect(half).toBeGreaterThan(0);
    expect(half).toBeLessThan(PIPS);
    act(() => vi.advanceTimersByTime(SETTLE_MS));
    expect(shownPercent()).toBe("17%");
    expect([pips("tpk"), pips("death"), pips("safe")]).toEqual([17, 33, 50]);
  });

  it("lands the final field directly when the reader asked for less motion", () => {
    vi.stubGlobal("matchMedia", (query: string) => ({ matches: false, media: query }));
    land();
    expect(shownPercent()).toBe("17%");
    expect([pips("tpk"), pips("death"), pips("safe")]).toEqual([17, 33, 50]);
  });
});
