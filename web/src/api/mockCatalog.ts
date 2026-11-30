import type { Catalog, CatalogModification, CatalogWeapon, Labelled } from "./types";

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

const labelled = (rows: Array<[id: string, label: string]>): Labelled[] =>
  rows.map(([id, label]) => ({ id, label }));

// configs/trails.yaml and the class powers of configs/powers.yaml.
const TRAILS = {
  combatant: labelled([
    ["annihilator", "Aniquilador"],
    ["field_commander", "Comandante de Campo"],
    ["warrior", "Guerreiro"],
    ["special_operations", "Operações Especiais"],
    ["shock_trooper", "Tropa de Choque"],
  ]),
  specialist: labelled([
    ["sniper", "Atirador de Elite"],
    ["infiltrator", "Infiltrador"],
    ["field_medic", "Médico de Campo"],
    ["negotiator", "Negociador"],
    ["technician", "Técnico"],
  ]),
  occultist: labelled([
    ["conduit", "Conduíte"],
    ["flagellant", "Flagelador"],
    ["graduate", "Graduado"],
    ["intuitive", "Intuitivo"],
    ["paranormal_blade", "Lâmina Paranormal"],
  ]),
};

const POWERS = {
  combatant: labelled([
    ["heavy_blow", "Golpe Pesado"],
    ["sure_shot", "Tiro Certeiro"],
    ["hold_the_trigger", "Segurar o Gatilho"],
    ["heavy_protection", "Proteção Pesada"],
    ["defensive_reflexes", "Reflexos Defensivos"],
    ["war_tank", "Tanque de Guerra"],
    ["heavy_weapons", "Armamento Pesado"],
  ]),
  specialist: labelled([
    ["advanced_ballistics", "Balística Avançada"],
    ["urban_ninja", "Ninja Urbano"],
  ]),
  occultist: labelled([
    ["potent_ritual", "Ritual Potente"],
    ["element_specialist", "Especialista em Elemento"],
  ]),
};

const MODIFICATIONS: CatalogModification[] = [
  { id: "accurate", label: "Certeira", item: "weapon", applies_to: ["firing", "melee"] },
  { id: "cruel", label: "Cruel", item: "weapon", applies_to: ["firing", "melee"] },
  { id: "dangerous", label: "Perigosa", item: "weapon", applies_to: ["firing", "melee"] },
  { id: "laser_sight", label: "Mira Laser", item: "weapon", applies_to: ["firearm"] },
  { id: "hollow_point", label: "Dum Dum", item: "weapon", applies_to: ["bullets"] },
  {
    id: "energetic",
    label: "Energética",
    item: "weapon",
    applies_to: ["firing", "melee"],
    element: "energy",
  },
  {
    id: "predatory",
    label: "Predadora",
    item: "weapon",
    applies_to: ["firing", "melee"],
    element: "blood",
  },
  { id: "reinforced", label: "Reforçada", item: "protection", applies_to: ["heavy", "light"] },
  { id: "armored", label: "Blindada", item: "protection", applies_to: ["heavy"] },
  {
    id: "kinetic",
    label: "Cinética",
    item: "protection",
    applies_to: ["heavy", "light", "shield"],
    element: "energy",
  },
  { id: "defense", label: "Defesa", item: "accessory", element: "energy" },
  { id: "vitality", label: "Vitalidade", item: "accessory", element: "blood" },
  { id: "additional_effort", label: "Esforço Adicional", item: "accessory", element: "death" },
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
      trails: TRAILS.combatant,
      powers: POWERS.combatant,
    },
    {
      id: "specialist",
      label: "Especialista",
      weapons: simpleIds,
      protections: ["light"],
      trails: TRAILS.specialist,
      powers: POWERS.specialist,
    },
    {
      id: "occultist",
      label: "Ocultista",
      weapons: simpleIds,
      protections: [],
      trails: TRAILS.occultist,
      powers: POWERS.occultist,
    },
  ],
  weapons: [...SIMPLE_WEAPONS, ...TACTICAL_WEAPONS].map(toWeapon),
  protections: [
    { id: "light", label: "Proteção leve", defense: 5 },
    { id: "heavy", label: "Proteção pesada", defense: 10 },
    { id: "shield", label: "Escudo", defense: 2 },
  ],
  modifications: MODIFICATIONS,
  threats: GENERIC_TIERS.map(([vd, element]) => ({
    id: `generic_vd_${vd}`,
    label: `Ameaça genérica VD ${vd}`,
    challenge_value: vd,
    category: "generic",
    element,
  })),
  limits: { max_threats: 12, party_size: [1, 5], trail_from_nex: 10, curse_from_nex: 30 },
  balance: { easy: 0.5, balanced: 1.0, hard: 1.5 },
};
