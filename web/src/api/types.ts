// Types of the HTTP contract in docs/api.md. Keys stay in English, exactly as the server sends
// them; only the label/message/text values are Portuguese.

export type ClassId = "combatant" | "specialist" | "occultist";
export type AttributeId = "agility" | "strength" | "intellect" | "presence" | "vigor";
export type GradeId =
  | "melee"
  | "ranged"
  | "fortitude"
  | "reflexes"
  | "will"
  | "initiative"
  | "medicine"
  | "occultism"
  | "diplomacy";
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
  /** Untrained skills (grade 0) may be left out by the server. */
  grades: Partial<Record<GradeId, number>>;
  weapon: string;
  /** Absent when the agent wears none: the API omits optional fields, never sends null. */
  protection?: string;
  /** Class trail id (configs/trails.yaml), from NEX 10; absent = no trail. */
  trail?: string;
  /** Class power ids (configs/powers.yaml); absent = none. */
  powers?: string[];
  /** Modification and curse ids on the weapon, protection or accessory; absent = none. */
  modifications?: string[];
  overrides?: Record<string, StatOverride>;
  /** Display only, from GET /api/presets: a URL path to a 512 px square image. Never sent back. */
  portrait?: string;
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
  trails: Labelled[];
  powers: Labelled[];
}

export interface Labelled {
  id: string;
  label: string;
}

/** A modification or curse and the item it goes on; `element` set = a curse. */
export interface CatalogModification {
  id: string;
  label: string;
  item: "weapon" | "protection" | "accessory";
  /** Weapon kinds (melee, firing, firearm, bullets) or protection ids; absent on accessories. */
  applies_to?: string[];
  element?: string;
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
  /** A URL path to a 512 px square image ("/art/threats/blood_zombie.webp"), when there is art. */
  portrait?: string;
}

export interface Catalog {
  source: "real" | "generic";
  nex_levels: number[];
  classes: CatalogClass[];
  weapons: CatalogWeapon[];
  protections: CatalogProtection[];
  modifications: CatalogModification[];
  threats: CatalogThreat[];
  limits: {
    max_threats: number;
    party_size: [number, number];
    trail_from_nex: number;
    curse_from_nex: number;
  };
  balance: { easy: number; balanced: number; hard: number };
}

export type Surprise = "none" | "party" | "threats";

export interface Encounter {
  party: AgentSheet[];
  threats: ThreatPick[];
  /** Which side starts surprised; the server's default is "none". Only the simulation uses it. */
  surprise?: Surprise;
  /** How tactically the agents (λ, 1 to 20) and the GM (0 to 50, 50 = ∞) play; default 5. */
  party_tactics?: number;
  gm_tactics?: number;
  /** How much the GM spares the agents when picking targets, 0 to 1; the default is 0.5. */
  gm_mercy?: number;
}

/** POST /api/encounter/random: no body draws everything; keep_party draws threats for `party`. */
export interface RandomRequest {
  seed?: number;
  keep_party?: boolean;
  party?: AgentSheet[];
  party_tactics?: number;
  gm_tactics?: number;
  gm_mercy?: number;
}

export interface RandomEncounter extends Encounter {
  surprise: Surprise;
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

/** One feature's SHAP contribution (log-odds) to this encounter's P(TPK). */
export interface Contribution {
  feature: string;
  label: string;
  /** Log-odds this feature adds to the base rate in this encounter. */
  shap: number;
  /** The feature's value in this encounter. */
  value?: number;
}

/** The booster's P(TPK) after its first `trees` trees. */
export interface TrajectoryPoint {
  trees: number;
  p_tpk: number;
}

export interface PathStep {
  feature: string;
  label: string;
  threshold: number;
  /** The encounter's value is at or below the threshold. */
  went_left: boolean;
}

/** The encounter's route down one of the booster's trees, ending on that tree's leaf. */
export interface TreePath {
  /** 1-based position of the tree in the booster. */
  tree: number;
  steps: PathStep[];
  /** Log-odds the leaf adds. */
  leaf_value: number;
}

export interface ModelEstimate {
  available: boolean;
  p_tpk?: Probability;
  p_any_death?: Probability;
  verdict?: { id: VerdictId; label: string };
  factors?: Factor[];
  /** Every feature, largest magnitude first; absent on a server without the explanation. */
  contributions?: Contribution[];
  /** The model's log-odds for an average training encounter, where the contributions start. */
  base_log_odds?: number;
  /** The boosting model's probability before calibration: base plus every contribution. */
  raw_p_tpk?: number;
  /** Distance from the training encounters over the detector's threshold; above 1 is outside. */
  ood_score?: number;
  /** P(TPK) as the trees are added, first to last; the last point equals `p_tpk`. */
  trajectory?: TrajectoryPoint[];
  /** The route down a few of the booster's trees: the first, one from the middle, the last. */
  tree_paths?: TreePath[];
}

export interface Notice {
  /** model_unavailable | model_failed | outside_training | simulator_approximates | book_disagrees */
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
  /** From the same runs; absent on a server that does not send them yet. */
  rounds_histogram?: Array<{ rounds: number; count: number }>;
  downed_histogram?: Array<{ downed: number; count: number }>;
  /** Per agent, in party order: how often it went down (dying or dead) and died. */
  agents?: AgentRisk[];
  /** Per threat id: its share of the damage the party took; the shares add up to 1. */
  threats?: Array<{ id: string; damage_share: number }>;
}

export interface AgentRisk {
  index: number;
  name: string;
  p_down: number;
  p_dead: number;
}

export type SweepVary = { kind: "threat_count"; id: string; max: number } | { kind: "nex" };

export interface SweepRequest extends Encounter {
  vary: SweepVary;
}

export interface SweepPoint {
  /** The threat's count or the party's NEX. */
  x: number;
  p_tpk: number;
  p_any_death: number;
  in_training_range: boolean;
}

export interface Sweep {
  points: SweepPoint[];
}

export type ModelId = "rulebook" | "boosting_calibrated";

export interface ModelMetric {
  model: ModelId | string;
  label: string;
  roc_auc: number;
  brier: number;
  mae_vs_mc: number;
}

export interface CalibrationPoint {
  predicted: number;
  observed: number;
  count: number;
}

/** GET /api/model: what the model learned and how it does. A block whose report is missing is left out. */
export interface ModelReport {
  trained_on?: { train_encounters: number; test_encounters: number };
  metrics?: ModelMetric[];
  calibration?: Partial<Record<ModelId, CalibrationPoint[]>>;
  importance?: Array<{ feature: string; label: string; value: number }>;
  learning_curve?: Array<{ rows: number; model: number; logistic: number }>;
}

export interface PartyPreset {
  id: string;
  label: string;
  nex: number;
  party: AgentSheet[];
  /** The show's own characters: listed first in the agent roster. */
  iconic?: boolean;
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

/** A 422 answer: the body is `{"valid": false, "problems": [...]}` on every endpoint. */
export interface ProblemsBody {
  valid: false;
  problems: Problem[];
}

/** Everything the screens need from the backend; the real and the mock client both implement it. */
export interface TpkApi {
  readonly mocked: boolean;
  catalog(): Promise<Catalog>;
  suggestAgent(cls: ClassId, nex: number): Promise<AgentSheet>;
  predict(encounter: Encounter, signal?: AbortSignal): Promise<Prediction>;
  simulate(request: SimulationRequest, signal?: AbortSignal): Promise<Simulation>;
  presets(): Promise<Presets>;
  model(): Promise<ModelReport>;
  sweep(request: SweepRequest, signal?: AbortSignal): Promise<Sweep>;
  randomEncounter(request?: RandomRequest): Promise<RandomEncounter>;
}
