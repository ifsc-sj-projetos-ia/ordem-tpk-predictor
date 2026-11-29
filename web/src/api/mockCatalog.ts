import type { Catalog, CatalogWeapon } from "./types";

// Fixtures mirroring configs/rules.yaml (weapons, protections, classes) and
// configs/generic_threats.yaml (the generic VD tiers, ADR 0004). Labels follow
// src/ordem_tpk/demo/labels.py.

type WeaponRow = [id: string, label: string, damage: string, critical: string, kind: string];

const SIMPLE_WEAPONS: WeaponRow[] = [
  ["pistol_whip", "Coronhada", "1d4", "20/x2", "melee"],
  ["knife", "Faca", "1d4", "19/x2", "melee"],
  ["hammer", "Martelo", "1d6", "20/x2", "melee"],
  ["dagger", "Punhal", "1d4", "20/x3", "melee"],
  ["baton", "Bastão", "1d6", "20/x2", "melee"],
  ["machete", "Machete", "1d6", "19/x2", "melee"],
  ["spear", "Lança", "1d6", "20/x2", "melee"],
  ["staff", "Bordão", "1d6", "20/x2", "melee"],
  ["bow", "Arco", "1d6", "20/x3", "firing"],
  ["crossbow", "Besta", "1d8", "19/x2", "firing"],
  ["pistol", "Pistola", "1d12", "18/x2", "firing"],
  ["revolver", "Revólver", "2d6", "19/x3", "firing"],
  ["hunting_rifle", "Fuzil de caça", "2d8", "19/x3", "firing"],
];

const TACTICAL_WEAPONS: WeaponRow[] = [
  ["hatchet", "Machadinha", "1d6", "20/x3", "melee"],
  ["nunchaku", "Nunchaku", "1d8", "20/x2", "melee"],
  ["chain", "Corrente", "1d8", "20/x2", "melee"],
  ["sword", "Espada", "1d8", "19/x2", "melee"],
  ["rapier", "Florete", "1d6", "18/x2", "melee"],
  ["axe", "Machado", "1d8", "20/x3", "melee"],
  ["mace", "Maça", "2d4", "20/x2", "melee"],
  ["battleaxe", "Acha", "1d12", "20/x3", "melee"],
  ["scythe", "Gadanha", "2d4", "20/x4", "melee"],
  ["katana", "Katana", "1d10", "19/x2", "melee"],
  ["sledgehammer", "Marreta", "3d4", "20/x2", "melee"],
  ["greatsword", "Montante", "2d6", "19/x2", "melee"],
  ["chainsaw", "Motosserra", "3d6", "20/x2", "melee"],
  ["compound_bow", "Arco composto", "1d10", "20/x3", "firing"],
  ["arbalest", "Balestra", "1d12", "19/x2", "firing"],
  ["submachine_gun", "Submetralhadora", "2d6", "19/x3", "firing"],
  ["shotgun", "Espingarda", "4d6", "20/x3", "firing"],
  ["assault_rifle", "Fuzil de assalto", "2d10", "19/x3", "firing"],
  ["sniper_rifle", "Fuzil de precisão", "2d10", "19/x3", "firing"],
];

const toWeapon = ([id, label, damage, critical, kind]: WeaponRow): CatalogWeapon => ({
  id,
  label,
  damage,
  critical,
  kind,
});

const simpleIds = SIMPLE_WEAPONS.map(([id]) => id);
const tacticalIds = TACTICAL_WEAPONS.map(([id]) => id);

// The generic catalog has no elements; the mock spreads them so the element dots show up.
const GENERIC_TIERS: Array<[vd: number, element: string]> = [
  [10, "blood"],
  [20, "death"],
  [40, "knowledge"],
  [60, "energy"],
  [80, "fear"],
  [100, "blood"],
  [120, "death"],
  [140, "energy"],
];

export const MOCK_CATALOG: Catalog = {
  source: "generic",
  nex_levels: [5, 10, 15, 20, 25, 30, 35, 40, 45, 50],
  classes: [
    {
      id: "combatant",
      label: "Combatente",
      weapons: [...simpleIds, ...tacticalIds],
      protections: ["light"],
    },
    { id: "specialist", label: "Especialista", weapons: simpleIds, protections: ["light"] },
    { id: "occultist", label: "Ocultista", weapons: simpleIds, protections: [] },
  ],
  weapons: [...SIMPLE_WEAPONS, ...TACTICAL_WEAPONS].map(toWeapon),
  protections: [
    { id: "light", label: "Proteção leve", defense: 5 },
    { id: "heavy", label: "Proteção pesada", defense: 10 },
    { id: "shield", label: "Escudo", defense: 2 },
  ],
  threats: GENERIC_TIERS.map(([vd, element]) => ({
    id: `generic_vd_${vd}`,
    label: `Ameaça genérica VD ${vd}`,
    challenge_value: vd,
    category: "generic",
    element,
  })),
  limits: { max_threats: 12, party_size: [1, 5] },
  balance: { easy: 0.5, balanced: 1.0, hard: 1.5 },
};
