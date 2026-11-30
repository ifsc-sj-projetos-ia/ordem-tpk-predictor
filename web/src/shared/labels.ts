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
  { id: "initiative", label: "Iniciativa" },
  { id: "fortitude", label: "Fortitude" },
  { id: "reflexes", label: "Reflexos" },
  { id: "will", label: "Vontade" },
  { id: "medicine", label: "Medicina" },
  { id: "occultism", label: "Ocultismo" },
  { id: "diplomacy", label: "Diplomacia" },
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

// Short names for the model's features, three words at most and no two alike, so a chart row
// reads whole at a glance. The server's longer label stays the fallback for a feature not listed.
export const FEATURE_SHORT: Record<string, string> = {
  rounds_for_party_to_drop_threats: "Ameaças caem em",
  party_tactics: "Jogo dos agentes",
  gm_tactics: "Jogo do mestre",
  gm_mercy: "Piedade do mestre",
  rounds_for_threats_to_drop_party: "Grupo cai em",
  challenge_value_max: "Maior VD",
  challenge_value_sum: "VD total",
  challenge_to_nex_ratio: "Razão VD/NEX",
  threat_defense_max: "Maior Defesa inimiga",
  threat_damage_per_round: "Dano inimigo",
  threat_hit_points_total: "PV inimigo",
  threat_count: "Ameaças",
  party_damage_per_round_min: "Dano do grupo",
  party_defense_mean: "Defesa do grupo",
  party_hit_points_min: "Menor PV",
  party_hit_points_total: "PV do grupo",
  party_size: "Agentes",
  n_combatant: "Combatentes",
  n_specialist: "Especialistas",
  n_occultist: "Ocultistas",
  nex_sum: "NEX total",
  nex_mean: "NEX médio",
  nex_min: "Menor NEX",
};

/** A feature's short name. `featureLabel({ feature: "nex_mean", label: "NEX médio do grupo" })` */
export const featureLabel = ({ feature, label }: { feature: string; label: string }) =>
  FEATURE_SHORT[feature] ?? label;
