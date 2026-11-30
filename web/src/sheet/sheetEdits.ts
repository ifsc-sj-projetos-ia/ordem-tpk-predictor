import type { AgentSheet, Catalog, ClassId } from "../api/types";

// Moved from calculator/AgentDrawer.tsx, which this sheet editor replaces.

/** Keeps the weapon and protection legal for a new class: the first allowed ones replace them. */
export function withClass(agent: AgentSheet, cls: ClassId, catalog: Catalog): AgentSheet {
  const allowed = catalog.classes.find((c) => c.id === cls);
  if (!allowed) return { ...agent, class: cls };
  const weapon = allowed.weapons.includes(agent.weapon)
    ? agent.weapon
    : (allowed.weapons[0] ?? agent.weapon);
  const kept = agent.protection && allowed.protections.includes(agent.protection);
  return withProtection({ ...agent, class: cls, weapon }, kept ? agent.protection : undefined);
}

/** The sheet with this protection, or with no `protection` key at all (the API never sends null). */
export function withProtection(agent: AgentSheet, protection?: string): AgentSheet {
  const rest = { ...agent };
  delete rest.protection;
  return protection ? { ...rest, protection } : rest;
}
