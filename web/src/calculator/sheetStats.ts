import type { AgentSheet, Catalog, ClassId } from "../api/types";

// The derived numbers the sheet shows, mirrored from configs/rules.yaml (classes, p. 25, 29, 33;
// defense, p. 36) and src/ordem_tpk/rules/agents.py. Only hit points and defense reach the
// simulator; sanity and effort are shown for a familiar sheet and are not simulated.

interface Pool {
  initial: number;
  perLevel: number;
}

const CLASS_POOLS: Record<ClassId, { hp: Pool; effort: Pool; sanity: Pool }> = {
  combatant: {
    hp: { initial: 20, perLevel: 4 },
    effort: { initial: 2, perLevel: 2 },
    sanity: { initial: 12, perLevel: 3 },
  },
  specialist: {
    hp: { initial: 16, perLevel: 3 },
    effort: { initial: 3, perLevel: 3 },
    sanity: { initial: 16, perLevel: 4 },
  },
  occultist: {
    hp: { initial: 12, perLevel: 2 },
    effort: { initial: 4, perLevel: 4 },
    sanity: { initial: 20, perLevel: 5 },
  },
};

const DEFENSE_BASE = 10;

export interface SheetStats {
  hitPoints: number;
  sanity: number;
  effort: number;
  defense: number;
  /** The protection's part of the defense, for the formula under the shield. */
  armor: number;
}

/** Initial + bonus, then per-level + bonus for every NEX level after the first. */
function pool({ initial, perLevel }: Pool, bonus: number, levelsAfterFirst: number): number {
  return initial + bonus + levelsAfterFirst * (perLevel + bonus);
}

/**
 * The sheet's derived numbers; a GM's override replaces the rulebook value, as on the server.
 * `sheetStats(combatantVigor2Nex10, catalog).hitPoints === 28` (20 + 2, then 4 + 2 once).
 */
export function sheetStats(agent: AgentSheet, catalog: Catalog): SheetStats {
  const pools = CLASS_POOLS[agent.class];
  const levels = Math.max(0, catalog.nex_levels.indexOf(agent.nex));
  const { vigor, presence, agility } = agent.attributes;
  const armor = catalog.protections.find((p) => p.id === agent.protection)?.defense ?? 0;
  return {
    hitPoints: agent.overrides?.max_hit_points?.value ?? pool(pools.hp, vigor, levels),
    sanity: pool(pools.sanity, 0, levels),
    effort: pool(pools.effort, presence, levels),
    defense: agent.overrides?.defense?.value ?? DEFENSE_BASE + agility + armor,
    armor,
  };
}
