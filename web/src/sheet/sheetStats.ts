import type { AgentSheet, Catalog, ClassId } from "../api/types";

// Class pools from configs/rules.yaml (rulebook p. 25, 29, 33). The catalog does not carry
// them, so they are mirrored here; a change there must land here too.

interface Pool {
  initial: number;
  perLevel: number;
}

const POOLS: Record<ClassId, { hitPoints: Pool; sanity: Pool; effortPoints: Pool }> = {
  combatant: {
    hitPoints: { initial: 20, perLevel: 4 },
    effortPoints: { initial: 2, perLevel: 2 },
    sanity: { initial: 12, perLevel: 3 },
  },
  specialist: {
    hitPoints: { initial: 16, perLevel: 3 },
    effortPoints: { initial: 3, perLevel: 3 },
    sanity: { initial: 16, perLevel: 4 },
  },
  occultist: {
    hitPoints: { initial: 12, perLevel: 2 },
    effortPoints: { initial: 4, perLevel: 4 },
    sanity: { initial: 20, perLevel: 5 },
  },
};

const DEFENSE_BASE = 10; // rulebook p. 36

/** initial + bonus at the first NEX level, then perLevel + bonus for each level after it. */
function poolAt(pool: Pool, bonus: number, nex: number, nexLevels: number[]): number {
  const levelsAfterFirst = Math.max(0, nexLevels.indexOf(nex));
  return pool.initial + bonus + levelsAfterFirst * (pool.perLevel + bonus);
}

export interface SheetStats {
  hitPoints: number;
  sanity: number;
  effortPoints: number;
  defense: number;
}

/**
 * The sheet's maxima as the backend computes them (src/ordem_tpk/rules/agents.py): PV adds
 * Vigor per level, PE adds Presença, SAN adds nothing; a manual override replaces PV or Defesa.
 * `sheetStats(combatantVig2Nex10, catalog).hitPoints === 28` (rulebook p. 25).
 */
export function sheetStats(agent: AgentSheet, catalog: Catalog): SheetStats {
  const pools = POOLS[agent.class];
  const { vigor, presence, agility } = agent.attributes;
  const levels = catalog.nex_levels;
  const armor = catalog.protections.find((p) => p.id === agent.protection)?.defense ?? 0;
  return {
    hitPoints:
      agent.overrides?.max_hit_points?.value ?? poolAt(pools.hitPoints, vigor, agent.nex, levels),
    sanity: poolAt(pools.sanity, 0, agent.nex, levels),
    effortPoints: poolAt(pools.effortPoints, presence, agent.nex, levels),
    defense: agent.overrides?.defense?.value ?? DEFENSE_BASE + agility + armor,
  };
}
