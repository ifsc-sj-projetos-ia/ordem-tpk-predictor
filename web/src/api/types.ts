// Types of the HTTP contract in docs/api.md. Keys stay in English, exactly as the server sends
// them; only the label/message/text values are Portuguese.

export type ClassId = "combatant" | "specialist" | "occultist";
export type AttributeId = "agility" | "strength" | "intellect" | "presence" | "vigor";
export type GradeId = "melee" | "ranged" | "fortitude" | "initiative";
export type ElementId = "blood" | "death" | "knowledge" | "energy" | "fear";
export type BalanceBand = "very_easy" | "easy" | "balanced" | "hard" | "very_hard";
export type VerdictId = "calm" | "tense" | "dangerous" | "deadly";

export interface StatOverride {
  value: number;
  note: string;
}

export interface AgentSheet {
  name: string;
  class: ClassId;
  nex: number;
  attributes: Record<AttributeId, number>;
  grades: Record<GradeId, number>;
  weapon: string;
  protection: string | null;
  overrides?: Record<string, StatOverride>;
}

export interface ThreatPick {
  id: string;
  count: number;
}

export interface Problem {
  field: string;
  message: string;
}

export interface Probability {
  value: number;
  low?: number;
  high?: number;
}

export interface CatalogClass {
  id: ClassId;
  label: string;
  weapons: string[];
  protections: string[];
}

export interface CatalogWeapon {
  id: string;
  label: string;
  damage: string;
  critical: string;
  kind: string;
}

export interface CatalogProtection {
  id: string;
  label: string;
  defense: number;
}

export interface CatalogThreat {
  id: string;
  label: string;
  challenge_value: number;
  category: string;
  element?: ElementId | string | null;
}

export interface Catalog {
  source: "real" | "generic";
  nex_levels: number[];
  classes: CatalogClass[];
  weapons: CatalogWeapon[];
  protections: CatalogProtection[];
  threats: CatalogThreat[];
  limits: { max_threats: number; party_size: [number, number] };
  balance: { easy: number; balanced: number; hard: number };
}

export interface Encounter {
  party: AgentSheet[];
  threats: ThreatPick[];
}

export interface BookVerdict {
  vd_sum: number;
  nex_sum: number;
  ratio: number;
  band: BalanceBand;
  label: string;
}

export interface Factor {
  text: string;
  direction: "up" | "down";
}

export interface ModelEstimate {
  available: boolean;
  p_tpk?: Probability;
  p_any_death?: Probability;
  verdict?: { id: VerdictId; label: string };
  factors?: Factor[];
}

export interface Notice {
  id: string;
  text: string;
}

export interface Prediction {
  valid: boolean;
  problems: Problem[];
  book?: BookVerdict;
  model?: ModelEstimate;
  in_training_range?: boolean;
  notices?: Notice[];
}

export interface SimulationRequest extends Encounter {
  n: number;
  seed: number;
}

export interface Simulation {
  n: number;
  elapsed_ms: number;
  p_tpk: Probability;
  p_any_death: Probability;
  rounds: { median: number; p10: number; p90: number };
  model_disagrees: boolean;
}

export interface PartyPreset {
  id: string;
  label: string;
  nex: number;
  party: AgentSheet[];
}

export interface ScenarioPreset {
  id: string;
  label: string;
  threats: ThreatPick[];
}

export interface Presets {
  parties: PartyPreset[];
  scenarios: ScenarioPreset[];
}

export type PresentationRole = "book_says_balanced_but_deadly" | "easy" | "near_certain_tpk";

// docs/api.md describes GET /api/presentation in words only; this is the shape the UI reads:
// one entry per scripted encounter, and `metrics` as reports/metrics.json writes it (a
// TrainingReport serialised with dataclasses.asdict), or null before training.
export interface PresentationEncounter extends Encounter {
  id: string;
  role: PresentationRole;
  label?: string;
}

export interface ClassificationMetrics {
  roc_auc: number;
  pr_auc: number;
  brier: number;
  log_loss: number;
}

export interface LabelReport {
  test_metrics: Record<string, ClassificationMetrics>;
  reference_error: Record<string, number>;
}

export interface TrainingReport {
  train_encounters: number;
  test_encounters: number;
  labels: Record<string, LabelReport>;
}

export interface PresentationScript {
  encounters: PresentationEncounter[];
  metrics: TrainingReport | null;
}

/** Everything the screens need from the backend; the real and the mock client both implement it. */
export interface TpkApi {
  readonly mocked: boolean;
  catalog(): Promise<Catalog>;
  suggestAgent(cls: ClassId, nex: number): Promise<AgentSheet>;
  predict(encounter: Encounter, signal?: AbortSignal): Promise<Prediction>;
  simulate(request: SimulationRequest, signal?: AbortSignal): Promise<Simulation>;
  presentation(): Promise<PresentationScript>;
  presets(): Promise<Presets>;
}
