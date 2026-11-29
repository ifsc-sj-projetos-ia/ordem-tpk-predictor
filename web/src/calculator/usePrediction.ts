import { useEffect, useState } from "react";
import type { Encounter, Prediction, Simulation, TpkApi } from "../api/types";

const DEBOUNCE_MS = 220;
const EMPTY_KEY = JSON.stringify({ party: [], threats: [] });

export type PredictionState =
  | { status: "idle" }
  | { status: "loading"; previous?: Prediction }
  | { status: "ready"; prediction: Prediction }
  | { status: "error" };

/** The model's answer for the encounter, refreshed a moment after each change; stale answers are dropped. */
export function usePrediction(api: TpkApi, encounter: Encounter): PredictionState {
  const [state, setState] = useState<PredictionState>({ status: "idle" });
  const key = JSON.stringify(encounter);

  useEffect(() => {
    const controller = new AbortController();
    // Nothing picked yet (the first render, before the starting encounter loads).
    if (key === EMPTY_KEY) {
      setState({ status: "idle" });
      return;
    }
    setState((current) => ({
      status: "loading",
      previous: current.status === "ready" ? current.prediction : undefined,
    }));
    const timer = setTimeout(() => {
      api
        .predict(JSON.parse(key) as Encounter, controller.signal)
        .then((prediction) => setState({ status: "ready", prediction }))
        .catch((error: unknown) => {
          if (!controller.signal.aborted) setState({ status: "error" });
          return error;
        });
    }, DEBOUNCE_MS);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [api, key]);

  return state;
}

export type SimulationState =
  | { status: "idle" }
  | { status: "running" }
  | { status: "done"; simulation: Simulation }
  | { status: "error" };

export const SIMULATION_COUNT = 1000;
export const SIMULATION_SEED = 0;

/** A live Monte Carlo run on demand; any change to the encounter clears the old result. */
export function useSimulation(api: TpkApi, encounter: Encounter) {
  // The result is stored with the encounter it belongs to, so a late answer for an older
  // encounter is never shown as the current one.
  const [run, setRun] = useState<{ key: string; state: SimulationState } | null>(null);
  const key = JSON.stringify(encounter);
  const state: SimulationState = run && run.key === key ? run.state : { status: "idle" };

  const start = () => {
    const settle = (next: SimulationState) =>
      setRun((current) => (current?.key === key ? { key, state: next } : current));
    setRun({ key, state: { status: "running" } });
    api
      .simulate({ ...encounter, n: SIMULATION_COUNT, seed: SIMULATION_SEED })
      .then((simulation) => settle({ status: "done", simulation }))
      .catch(() => settle({ status: "error" }));
  };

  return { state, run: start };
}
