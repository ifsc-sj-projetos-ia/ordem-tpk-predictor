import type { AgentSheet, AttributeId, Catalog, ClassId, Encounter, Problem } from "./types";

// A simplified copy of the backend's legality checks (configs/rules.yaml), so the mock can show
// problems next to the fields the way the real API does.

export const ATTRIBUTE_IDS: AttributeId[] = [
  "agility",
  "strength",
  "intellect",
  "presence",
  "vigor",
];

const ATTRIBUTE_NAMES: Record<AttributeId, string> = {
  agility: "Agilidade",
  strength: "Força",
  intellect: "Intelecto",
  presence: "Presença",
  vigor: "Vigor",
};

const CREATION_MAX = 3;
const ABSOLUTE_MAX = 5;
const BASE_POINTS = 9; // five attributes at 1 plus 4 to distribute, rulebook p. 13
const INCREASE_AT_NEX = [20, 50];
const GRADE_VALUES = [0, 5, 10, 15];

export function attributeIncreases(nex: number): number {
  return INCREASE_AT_NEX.filter((step) => nex >= step).length;
}

type Build = Pick<AgentSheet, "attributes" | "grades" | "weapon" | "protection">;

const BUILDS: Record<ClassId, Build & { focus: AttributeId }> = {
  combatant: {
    focus: "strength",
    attributes: { agility: 2, strength: 3, intellect: 1, presence: 1, vigor: 2 },
    grades: { melee: 5, ranged: 0, fortitude: 5, initiative: 0 },
    weapon: "sword",
    protection: "light",
  },
  specialist: {
    focus: "agility",
    attributes: { agility: 3, strength: 1, intellect: 2, presence: 1, vigor: 2 },
    grades: { melee: 0, ranged: 5, fortitude: 0, initiative: 5 },
    weapon: "pistol",
    protection: "light",
  },
  occultist: {
    focus: "intellect",
    attributes: { agility: 2, strength: 0, intellect: 3, presence: 3, vigor: 2 },
    grades: { melee: 0, ranged: 5, fortitude: 0, initiative: 0 },
    weapon: "revolver",
  },
};

/** A legal starting sheet for a class at a NEX, with NEX increases on the class's main attribute. */
export function suggestedSheet(cls: ClassId, nex: number, name = "Agente"): AgentSheet {
  const { focus, ...build } = BUILDS[cls];
  const attributes = { ...build.attributes };
  attributes[focus] = Math.min(ABSOLUTE_MAX, attributes[focus] + attributeIncreases(nex));
  const grades = { ...build.grades };
  if (nex >= 35) grades.melee = cls === "combatant" ? 10 : grades.melee;
  return {
    name,
    class: cls,
    nex,
    attributes,
    grades,
    weapon: build.weapon,
    ...(build.protection ? { protection: build.protection } : {}),
  };
}

function agentProblems(agent: AgentSheet, index: number, catalog: Catalog): Problem[] {
  const at = `party[${index}]`;
  const problems: Problem[] = [];
  const increases = attributeIncreases(agent.nex);
  const ceiling = Math.min(ABSOLUTE_MAX, CREATION_MAX + increases);
  for (const id of ATTRIBUTE_IDS) {
    const value = agent.attributes[id];
    if (value > ceiling)
      problems.push({
        field: `${at}.attributes.${id}`,
        message: `${ATTRIBUTE_NAMES[id]} acima de ${ceiling} só com aumento de NEX.`,
      });
    if (value < 0)
      problems.push({ field: `${at}.attributes.${id}`, message: "Atributo não fica abaixo de 0." });
  }
  const zeros = ATTRIBUTE_IDS.filter((id) => agent.attributes[id] === 0).length;
  if (zeros > 1)
    problems.push({ field: `${at}.attributes`, message: "Só um atributo pode ficar em 0." });
  const allowed = BASE_POINTS + Math.min(zeros, 1) + increases;
  const spent = ATTRIBUTE_IDS.reduce((sum, id) => sum + agent.attributes[id], 0);
  if (spent > allowed)
    problems.push({
      field: `${at}.attributes`,
      message: `Pontos de atributo demais: ${spent} de ${allowed}.`,
    });
  return [...problems, ...equipmentProblems(agent, at, catalog)];
}

function equipmentProblems(agent: AgentSheet, at: string, catalog: Catalog): Problem[] {
  const problems: Problem[] = [];
  const cls = catalog.classes.find((c) => c.id === agent.class);
  if (cls && !cls.weapons.includes(agent.weapon))
    problems.push({ field: `${at}.weapon`, message: `${cls.label} não usa essa arma.` });
  if (cls && agent.protection !== undefined && !cls.protections.includes(agent.protection))
    problems.push({ field: `${at}.protection`, message: `${cls.label} não usa essa proteção.` });
  for (const [grade, value] of Object.entries(agent.grades))
    if (!GRADE_VALUES.includes(value))
      problems.push({ field: `${at}.grades.${grade}`, message: "Grau deve ser 0, 5, 10 ou 15." });
  if (!catalog.nex_levels.includes(agent.nex))
    problems.push({ field: `${at}.nex`, message: `NEX ${agent.nex} fora da tabela.` });
  return problems;
}

/** Every problem of an encounter, in the API's Problem shape. */
export function encounterProblems(encounter: Encounter, catalog: Catalog): Problem[] {
  const [minParty, maxParty] = catalog.limits.party_size;
  const problems: Problem[] = [];
  if (encounter.party.length < minParty || encounter.party.length > maxParty)
    problems.push({
      field: "party",
      message: `O grupo precisa de ${minParty} a ${maxParty} agentes.`,
    });
  const threatCount = encounter.threats.reduce((sum, pick) => sum + pick.count, 0);
  if (threatCount === 0)
    problems.push({ field: "threats", message: "Escolha pelo menos uma ameaça." });
  if (threatCount > catalog.limits.max_threats)
    problems.push({
      field: "threats",
      message: `No máximo ${catalog.limits.max_threats} ameaças por combate.`,
    });
  encounter.party.forEach((agent, index) => problems.push(...agentProblems(agent, index, catalog)));
  return problems;
}
