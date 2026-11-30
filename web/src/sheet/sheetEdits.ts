import type {
  AgentSheet,
  Catalog,
  CatalogModification,
  CatalogWeapon,
  ClassId,
} from "../api/types";

// Moved from calculator/AgentDrawer.tsx, which this sheet editor replaces.

/**
 * Keeps the weapon and protection legal for a new class: the first allowed ones replace them.
 * Trails and class powers belong to one class, so they go.
 */
export function withClass(agent: AgentSheet, cls: ClassId, catalog: Catalog): AgentSheet {
  const rest = withList(withList({ ...agent }, "powers", []), "trail", undefined);
  return withAllowedGear(rest, cls, catalog);
}

function withAllowedGear(agent: AgentSheet, cls: ClassId, catalog: Catalog): AgentSheet {
  const allowed = catalog.classes.find((c) => c.id === cls);
  if (!allowed) return { ...agent, class: cls };
  const weapon = allowed.weapons.includes(agent.weapon)
    ? agent.weapon
    : (allowed.weapons[0] ?? agent.weapon);
  const kept = agent.protection && allowed.protections.includes(agent.protection);
  return withProtection({ ...agent, class: cls, weapon }, kept ? agent.protection : undefined);
}

/**
 * The sheet with this optional key set, or without the key when it is empty: the API omits
 * optional fields, never sends null. `withList(agent, "powers", [])` has no `powers`.
 */
export function withList<K extends "powers" | "modifications" | "trail">(
  agent: AgentSheet,
  key: K,
  value: AgentSheet[K],
): AgentSheet {
  const rest = { ...agent };
  delete rest[key];
  return value === undefined || value.length === 0 ? rest : { ...rest, [key]: value };
}

/**
 * Whether a modification can go on the sheet's weapon or protection (configs/powers.yaml
 * applies_to); an accessory takes any curse.
 * shortcut: every firing weapon passes "firearm" and "bullets" (the catalog weapon has no damage
 * type), so a bow shows them and the server's problem catches it; send the type if that misleads.
 */
export function modificationFits(
  mod: CatalogModification,
  weapon: CatalogWeapon | undefined,
  protection: string | undefined,
): boolean {
  const to = mod.applies_to ?? [];
  if (mod.item === "accessory") return true;
  if (mod.item === "protection") return protection !== undefined && to.includes(protection);
  if (!weapon) return false;
  const firing = weapon.kind === "firing" && (to.includes("firearm") || to.includes("bullets"));
  return to.includes(weapon.kind) || firing;
}

/** The sheet with this protection, or with no `protection` key at all (the API never sends null). */
export function withProtection(agent: AgentSheet, protection?: string): AgentSheet {
  const rest = { ...agent };
  delete rest.protection;
  return protection ? { ...rest, protection } : rest;
}
