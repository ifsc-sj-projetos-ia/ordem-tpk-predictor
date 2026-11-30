import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useCallback } from "react";
import type { Catalog, Encounter, Presets, ThreatPick, TpkApi } from "../api/types";
import { CLASS_ORDER } from "../shared/labels";

export const DEFAULT_NEX = 10;

/**
 * The encounter on the calculator, kept in the query cache so the model screen explains the same
 * fight; on a first visit it is the starting encounter. `remember` stores the latest version.
 */
export function useRememberedEncounter(api: TpkApi, catalog: Catalog) {
  const client = useQueryClient();
  const query = useQuery({
    queryKey: ["current-encounter", api.mocked],
    queryFn: () => startingEncounter(api, catalog),
    staleTime: Infinity,
    gcTime: Infinity,
  });
  const remember = useCallback(
    (encounter: Encounter) => client.setQueryData(["current-encounter", api.mocked], encounter),
    [client, api.mocked],
  );
  return { encounter: query.data, remember };
}

/** Preset party × scenario pairs, the fairest first: summed VD closest to summed NEX. */
function fairestPairs(presets: Presets, catalog: Catalog): Encounter[] {
  const vd = (threats: ThreatPick[]) =>
    threats.reduce(
      (sum, pick) =>
        sum + (catalog.threats.find((t) => t.id === pick.id)?.challenge_value ?? 0) * pick.count,
      0,
    );
  const gap = ({ party, threats }: Encounter) =>
    Math.abs(vd(threats) - party.reduce((sum, agent) => sum + agent.nex, 0));
  return presets.parties
    .flatMap((p) => presets.scenarios.map((s) => ({ party: p.party, threats: s.threats })))
    .sort((a, b) => gap(a) - gap(b));
}

/** The fairest preset pair the model can answer for, else three suggested agents and no threats. */
export async function startingEncounter(api: TpkApi, catalog: Catalog): Promise<Encounter> {
  try {
    // shortcut: tries the 8 fairest pairs only; scan more if presets grow and all 8 fall outside.
    for (const pair of fairestPairs(await api.presets(), catalog).slice(0, 8)) {
      const answer = await api.predict(pair);
      if (answer.valid && answer.in_training_range) return pair;
    }
  } catch {
    // presets are optional (RF03); fall through to suggestions
  }
  const nex = catalog.nex_levels.includes(DEFAULT_NEX) ? DEFAULT_NEX : (catalog.nex_levels[0] ?? 5);
  const party = await Promise.all(
    CLASS_ORDER.map(async (cls, i) => ({
      ...(await api.suggestAgent(cls, nex)),
      name: `Agente ${i + 1}`,
    })),
  );
  return { party, threats: [] };
}
