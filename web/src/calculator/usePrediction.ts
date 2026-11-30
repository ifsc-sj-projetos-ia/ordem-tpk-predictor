import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { ProblemsError } from "../api/http";
import type { Encounter, Prediction, Simulation, TpkApi } from "../api/types";

const DEBOUNCE_MS = 220;
const EMPTY_KEY = JSON.stringify({ party: [], threats: [] });

export const SIMULATION_COUNT = 1000;
export const SIMULATION_SEED = 42; // the API's default seed

function useDebounced<T>(value: T, delay: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);
  return debounced;
}

export interface PredictionState {
  /** The last answer, kept on screen while the next one loads. */
  prediction?: Prediction;
  busy: boolean;
  failed: boolean;
}

/** The model's answer for the encounter, asked a moment after each change (TanStack Query). */
export function usePrediction(api: TpkApi, encounter: Encounter): PredictionState {
  const key = JSON.stringify(encounter);
  const settledKey = useDebounced(key, DEBOUNCE_MS);
  const query = useQuery({
    queryKey: ["predict", api.mocked, settledKey],
    queryFn: ({ signal }) => api.predict(JSON.parse(settledKey) as Encounter, signal),
    enabled: settledKey !== EMPTY_KEY,
    placeholderData: keepPreviousData,
    staleTime: Infinity,
  });
  return {
    prediction: query.data,
    busy: key !== settledKey || query.isFetching,
    failed: query.isError,
  };
}

export type SimulationState =
  | { status: "idle" }
  | { status: "running" }
  | { status: "done"; simulation: Simulation }
  | { status: "error"; message?: string };

/**
 * A live Monte Carlo run on demand, kept in the query cache by encounter: a result only shows
 * for the encounter it was run on, and the statistics screen reads the same entry.
 */
export function useSimulation(api: TpkApi, encounter: Encounter) {
  const key = JSON.stringify(encounter);
  const query = useQuery({
    queryKey: ["simulate", api.mocked, key, SIMULATION_COUNT, SIMULATION_SEED],
    // No abort signal: a run keeps going when the screen changes, and the other screen shows it.
    queryFn: () => api.simulate({ ...encounter, n: SIMULATION_COUNT, seed: SIMULATION_SEED }),
    enabled: false,
    staleTime: Infinity,
    retry: false,
  });
  return { state: simulationState(query), run: () => void query.refetch() };
}

function simulationState(query: {
  data?: Simulation;
  error: Error | null;
  fetchStatus: string;
}): SimulationState {
  if (query.fetchStatus === "fetching") return { status: "running" };
  if (query.data) return { status: "done", simulation: query.data };
  if (query.error)
    return {
      status: "error",
      message: query.error instanceof ProblemsError ? query.error.problems[0]?.message : undefined,
    };
  return { status: "idle" };
}
