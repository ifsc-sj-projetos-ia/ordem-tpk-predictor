import type { AttributeId, ClassId, GradeId } from "../api/types";

// Portuguese words for the English names of CONTEXT.md. Class, weapon and threat labels come
// from the catalog; these are the ones the catalog does not carry.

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

// Short names for the model's features, three words at most, so a chart row reads at a glance.
// The server's longer label stays the fallback for a feature not listed here.
const FEATURE_SHORT: Record<string, string> = {
  rounds_for_party_to_drop_threats: "Rodadas até vencer",
  rounds_for_threats_to_drop_party: "Rodadas até cair",
  challenge_value_max: "Maior VD",
  challenge_value_sum: "Soma de VD",
  challenge_to_nex_ratio: "VD ÷ NEX",
  threat_defense_mean: "Defesa das ameaças",
  threat_damage_per_round: "Dano das ameaças",
  threat_hit_points_total: "PV das ameaças",
  threat_count: "Ameaças",
  party_damage_per_round: "Dano do grupo",
  party_defense_mean: "Defesa do grupo",
  party_hit_points_min: "Menor PV",
  party_hit_points_total: "PV do grupo",
  party_size: "Agentes",
  n_combatant: "Combatentes",
  n_specialist: "Especialistas",
  n_occultist: "Ocultistas",
  nex_sum: "Soma de NEX",
  nex_mean: "NEX médio",
  nex_min: "NEX mínimo",
};

/** A feature's short name. `featureLabel({ feature: "nex_mean", label: "NEX médio do grupo" })` */
export const featureLabel = ({ feature, label }: { feature: string; label: string }) =>
  FEATURE_SHORT[feature] ?? label;
