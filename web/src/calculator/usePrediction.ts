import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { ProblemsError } from "../api/http";
import type { Encounter, Prediction, Simulation, TpkApi } from "../api/types";

const DEBOUNCE_MS = 220;
// Longer than the model's: the server cannot stop a run it started, so fewer runs start.
const SIMULATION_DEBOUNCE_MS = 350;

/** Whether a settled encounter key has anything to ask about (the play level alone does not). */
function hasFighters(key: string): boolean {
  const encounter = JSON.parse(key) as Encounter;
  return encounter.party.length > 0 || encounter.threats.length > 0;
}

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
    enabled: hasFighters(settledKey),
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
  /** `busy`: the shown run is the last encounter's while the current one simulates. */
  | { status: "done"; simulation: Simulation; busy?: boolean }
  | { status: "error"; message?: string };

/**
 * A live Monte Carlo run a moment after each change, kept in the query cache by encounter so the
 * statistics read the same entry. A change aborts the run in flight; the last result stays on
 * screen, marked busy, until the new one lands. `run` retries after an error.
 */
export function useSimulation(api: TpkApi, encounter: Encounter, enabled: boolean) {
  const key = JSON.stringify(encounter);
  const settledKey = useDebounced(key, SIMULATION_DEBOUNCE_MS);
  const query = useQuery({
    queryKey: ["simulate", api.mocked, settledKey, SIMULATION_COUNT, SIMULATION_SEED],
    queryFn: ({ signal }) =>
      api.simulate(
        { ...(JSON.parse(settledKey) as Encounter), n: SIMULATION_COUNT, seed: SIMULATION_SEED },
        signal,
      ),
    enabled: enabled && hasFighters(settledKey),
    placeholderData: keepPreviousData,
    staleTime: Infinity,
    retry: false,
  });
  const state = simulationState(query, key !== settledKey);
  return { state: enabled ? state : { status: "idle" as const }, run: () => void query.refetch() };
}

function simulationState(
  query: { data?: Simulation; error: Error | null; fetchStatus: string },
  settling: boolean,
): SimulationState {
  const fetching = query.fetchStatus === "fetching";
  if (query.data)
    return { status: "done", simulation: query.data, busy: fetching || settling || undefined };
  if (fetching || settling) return { status: "running" };
  if (query.error)
    return {
      status: "error",
      message: query.error instanceof ProblemsError ? query.error.problems[0]?.message : undefined,
    };
  return { status: "idle" };
}
