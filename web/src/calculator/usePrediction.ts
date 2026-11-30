import { keepPreviousData, useMutation, useQuery } from "@tanstack/react-query";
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

/** A live Monte Carlo run on demand; a result only shows for the encounter it was run on. */
export function useSimulation(api: TpkApi, encounter: Encounter) {
  const key = JSON.stringify(encounter);
  const mutation = useMutation({
    mutationFn: (request: { key: string; encounter: Encounter }) =>
      api.simulate({ ...request.encounter, n: SIMULATION_COUNT, seed: SIMULATION_SEED }),
  });
  const current = mutation.variables?.key === key;
  let state: SimulationState = { status: "idle" };
  if (current && mutation.isPending) state = { status: "running" };
  if (current && mutation.isError)
    state = {
      status: "error",
      message:
        mutation.error instanceof ProblemsError ? mutation.error.problems[0]?.message : undefined,
    };
  if (current && mutation.isSuccess) state = { status: "done", simulation: mutation.data };
  return { state, run: () => mutation.mutate({ key, encounter }) };
}
