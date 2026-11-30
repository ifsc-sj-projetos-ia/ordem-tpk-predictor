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

/** The first preset party (the first iconic one) with every scenario, each with its gap:
 * how far the summed VD is from the summed NEX. */
function scenarioPairs(presets: Presets, catalog: Catalog): { pair: Encounter; gap: number }[] {
  const first = presets.parties[0];
  if (!first) return [];
  const nex = first.party.reduce((sum, agent) => sum + agent.nex, 0);
  const vd = (threats: ThreatPick[]) =>
    threats.reduce(
      (sum, pick) =>
        sum + (catalog.threats.find((t) => t.id === pick.id)?.challenge_value ?? 0) * pick.count,
      0,
    );
  return presets.scenarios.map((s) => ({
    pair: { party: first.party, threats: s.threats },
    gap: Math.abs(vd(s.threats) - nex),
  }));
}

/**
 * The first preset party against its fairest valid scenario; between equally fair ones, the one
 * inside the model's training. With no presets, three suggested agents and no threats.
 */
export async function startingEncounter(api: TpkApi, catalog: Catalog): Promise<Encounter> {
  try {
    const scored = await Promise.all(
      scenarioPairs(await api.presets(), catalog).map(async ({ pair, gap }) => {
        const answer = await api.predict(pair);
        return { pair, gap, valid: answer.valid, outside: answer.in_training_range === false };
      }),
    );
    const best = scored
      .filter((entry) => entry.valid)
      .sort((x, y) => x.gap - y.gap || Number(x.outside) - Number(y.outside))[0];
    if (best) return best.pair;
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
