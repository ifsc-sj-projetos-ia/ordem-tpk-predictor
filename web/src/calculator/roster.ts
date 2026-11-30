import type { AgentSheet, CatalogThreat, ClassId, Presets } from "../api/types";

// The pure parts of the two select grids: filtering the threat roster, moving through a grid
// with the arrow keys, and the ready agents taken from the presets.

// Bands with no gap between them, splitting the catalog's 50 threats about in thirds.
export const VD_BANDS = [
  { id: "low", label: "VD ≤40", has: (vd: number) => vd <= 40 },
  { id: "mid", label: "VD 60–200", has: (vd: number) => vd > 40 && vd <= 200 },
  { id: "high", label: "VD 220+", has: (vd: number) => vd > 200 },
] as const;

/** Threats without an element (people, animals) filter under this id. */
export const NO_ELEMENT = "none";

export interface RosterFilter {
  band: string;
  element: string;
}

/** The threats a band and an element let through; an empty value lets everything through. */
export function filterThreats(threats: CatalogThreat[], filter: RosterFilter): CatalogThreat[] {
  const band = VD_BANDS.find((b) => b.id === filter.band);
  return threats.filter(
    (threat) =>
      (!band || band.has(threat.challenge_value)) &&
      (!filter.element || (threat.element || NO_ELEMENT) === filter.element),
  );
}

/**
 * The roster's order: threats with a portrait first, then by VD, so the drawn ones lead the grid.
 * The sort is stable, so equal VDs keep the catalog's order.
 */
export function rosterOrder(threats: CatalogThreat[]): CatalogThreat[] {
  return [...threats].sort(
    (a, b) => Number(!a.portrait) - Number(!b.portrait) || a.challenge_value - b.challenge_value,
  );
}

/** The element ids present in the catalog, in the book's order, then the threats without one. */
export function rosterElements(threats: CatalogThreat[]): string[] {
  const present = new Set(threats.map((threat) => threat.element || NO_ELEMENT));
  return ["blood", "death", "knowledge", "energy", "fear", NO_ELEMENT].filter((id) =>
    present.has(id),
  );
}

/**
 * Where focus goes in a grid of `total` tiles, `columns` wide, after a key; null for a key the
 * grid does not use. Arrows stop at the edges; Home and End jump to the ends.
 * `tileMove(3, "ArrowDown", 7, 28) === 10`
 */
export function tileMove(
  index: number,
  key: string,
  columns: number,
  total: number,
): number | null {
  const moves: Record<string, number> = {
    ArrowRight: index + 1,
    ArrowLeft: index - 1,
    ArrowDown: index + columns,
    ArrowUp: index - columns,
    Home: 0,
    End: total - 1,
  };
  const next = moves[key];
  if (next === undefined) return null;
  return next < 0 || next >= total ? index : next;
}

export interface ReadyAgent {
  name: string;
  cls: ClassId;
  portrait?: string;
  /** The same agent at every NEX the presets have. */
  sheets: AgentSheet[];
}

/** Every preset agent once, by name, the show's own (iconic parties) first. */
export function readyAgents(presets: Presets): ReadyAgent[] {
  const parties = [...presets.parties].sort((a, b) => Number(!!b.iconic) - Number(!!a.iconic));
  const byName = new Map<string, ReadyAgent>();
  for (const sheet of parties.flatMap((party) => party.party)) {
    const known = byName.get(sheet.name);
    if (known) known.sheets.push(sheet);
    else
      byName.set(sheet.name, {
        name: sheet.name,
        cls: sheet.class,
        portrait: sheet.portrait,
        sheets: [sheet],
      });
  }
  return [...byName.values()];
}

/** The agent's sheet closest to a NEX, so a pick joins the party at the party's level. */
export function sheetNearNex(agent: ReadyAgent, nex: number): AgentSheet {
  const distance = (sheet: AgentSheet) => Math.abs(sheet.nex - nex);
  return agent.sheets.reduce((best, sheet) => (distance(sheet) < distance(best) ? sheet : best));
}
