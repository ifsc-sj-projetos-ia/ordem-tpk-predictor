import type { AttributeId, ClassId, GradeId } from "../api/types";

// Portuguese words for the English names of CONTEXT.md. Class, weapon and threat labels come
// from the catalog; these are the ones the catalog does not carry.

export const CLASS_LETTER: Record<ClassId, string> = {
  combatant: "C",
  specialist: "E",
  occultist: "O",
};

export const ATTRIBUTES: Array<{ id: AttributeId; short: string; label: string }> = [
  { id: "agility", short: "AGI", label: "Agilidade" },
  { id: "strength", short: "FOR", label: "Força" },
  { id: "intellect", short: "INT", label: "Intelecto" },
  { id: "presence", short: "PRE", label: "Presença" },
  { id: "vigor", short: "VIG", label: "Vigor" },
];

export const GRADES: Array<{ id: GradeId; label: string }> = [
  { id: "melee", label: "Luta" },
  { id: "ranged", label: "Pontaria" },
  { id: "fortitude", label: "Fortitude" },
  { id: "initiative", label: "Iniciativa" },
];

export const GRADE_LEVELS: Array<{ value: number; label: string }> = [
  { value: 0, label: "Leigo" },
  { value: 5, label: "Treinado" },
  { value: 10, label: "Veterano" },
  { value: 15, label: "Expert" },
];

export const ELEMENT_LABELS: Record<string, string> = {
  blood: "Sangue",
  death: "Morte",
  knowledge: "Conhecimento",
  energy: "Energia",
  fear: "Medo",
};

export const CLASS_ORDER: ClassId[] = ["combatant", "specialist", "occultist"];
