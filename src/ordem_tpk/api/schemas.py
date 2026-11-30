"""Request and response bodies of docs/api.md as Pydantic models.

Requests check only the shape (types, required keys, counts >= 1); the rules check stays in
``sheets.legality`` so every rule has one Portuguese message. Keys are English, as in the
contract; ``class`` is a Python keyword, so its field is ``class_name`` with an alias.
"""

from collections.abc import Mapping
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from ordem_tpk.demo.simulation import DEFAULT_SEED, DEFAULT_SIMULATIONS

# A live run above this takes more than the 3 s budget of docs/api.md on a CPU.
MAX_SIMULATIONS = 10_000
# How tactically each side plays (λ, docs/adr/0013): "atenta" by default, within the range the
# sampler draws from (configs/encounters.yaml tactics_sampling).
DEFAULT_TACTICS = 5.0
Tactics = Annotated[float, Field(ge=1.0, le=20.0)]
# The GM's λ also takes 0, threats choosing at random, and 50, the argmax of focus fire
# (λ = ∞, recorded as 50 like the feature); docs/adr/0019.
GmTactics = Annotated[float, Field(ge=0.0, le=50.0)]
# The GM's mercy (rules.gm_style): the interface's "equilibrado", the middle of the draw.
DEFAULT_GM_MERCY = 0.5
GmMercy = Annotated[float, Field(ge=0.0, le=1.0)]


class Body(BaseModel):
    """Unknown keys are refused, so a typo in a field name is a problem, not a silent default."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Adjustment(Body):
    value: int
    note: str = ""


class ResistancesAdjustment(Body):
    value: dict[str, int]
    note: str = ""


class Overrides(Body):
    max_hit_points: Adjustment | None = None
    defense: Adjustment | None = None
    attack_bonus: Adjustment | None = None
    damage_bonus: Adjustment | None = None
    resistances: ResistancesAdjustment | None = None


class AgentSheet(Body):
    name: str = Field(min_length=1)
    class_name: str = Field(alias="class")
    nex: int
    attributes: dict[str, int]
    # Skill -> grade bonus (0, 5, 10, 15); the bonuses come from configs/rules.yaml.
    grades: dict[str, int] = Field(default_factory=dict)
    weapon: str
    protection: str | None = None
    overrides: Overrides | None = None
    # The class trail id (configs/trails.yaml), from NEX 10; None = no trail.
    trail: str | None = None
    # Class powers (simulated when configs/powers.yaml has them, the rest only declared) and
    # weapon/protection modifications, curses and accessory curses, by config id.
    # None (left out of responses) when empty, like the other optional fields.
    powers: list[str] | None = None
    modifications: list[str] | None = None
    # Display only: the agent's portrait under /art/, sent on iconic presets; never simulated.
    portrait: str | None = None


class ThreatPick(Body):
    id: str
    count: int = Field(ge=1)


class Encounter(Body):
    party: list[AgentSheet] = Field(min_length=1)
    threats: list[ThreatPick] = Field(min_length=1)
    # The side that starts surprised (rulebook p. 83); the model reads it too.
    surprise: Literal["none", "party", "threats"] = "none"
    party_tactics: Tactics = DEFAULT_TACTICS
    gm_tactics: GmTactics = DEFAULT_TACTICS
    gm_mercy: GmMercy = DEFAULT_GM_MERCY


class SimulationRequest(Encounter):
    n: int = Field(default=DEFAULT_SIMULATIONS, ge=1, le=MAX_SIMULATIONS)
    seed: int = DEFAULT_SEED


class RandomRequest(Body):
    seed: int | None = None
    # Redraw only the threats for ``party``; without it the party is drawn too.
    keep_party: bool = False
    party: list[AgentSheet] | None = Field(default=None, min_length=1)
    # Not drawn: the table's play level is the GM's to set, so the draw echoes it back.
    party_tactics: Tactics = DEFAULT_TACTICS
    gm_tactics: GmTactics = DEFAULT_TACTICS
    gm_mercy: GmMercy = DEFAULT_GM_MERCY


class RandomEncounter(BaseModel):
    party: list[AgentSheet]
    threats: list[ThreatPick]
    surprise: Literal["none", "party", "threats"]
    party_tactics: float
    gm_tactics: float
    gm_mercy: float


class Vary(Body):
    # threat_count needs id and max (checked with the rules, for a Portuguese problem each).
    kind: Literal["threat_count", "nex"]
    id: str | None = None
    max: int | None = Field(default=None, ge=1)


class SweepRequest(Encounter):
    vary: Vary


class SuggestRequest(Body):
    class_name: str = Field(alias="class")
    nex: int


class Problem(BaseModel):
    field: str
    message: str


class Probability(BaseModel):
    value: float
    low: float | None = None
    high: float | None = None


class Labelled(BaseModel):
    id: str
    label: str


class Factor(BaseModel):
    text: str
    direction: Literal["up", "down"]


class Book(BaseModel):
    vd_sum: float
    nex_sum: float
    ratio: float
    band: str
    label: str


class Contribution(BaseModel):
    feature: str
    label: str
    # SHAP value in the booster's log-odds (model.explanation).
    shap: float
    # The feature's value in this encounter.
    value: float


class TrajectoryPoint(BaseModel):
    trees: int
    p_tpk: float


class PathStep(BaseModel):
    feature: str
    label: str
    threshold: float
    # The encounter's value is at or below the threshold.
    went_left: bool


class TreePath(BaseModel):
    # 1-based position of the tree in the booster.
    tree: int
    steps: list[PathStep]
    # Log-odds this tree adds for the encounter.
    leaf_value: float


class ModelAnswer(BaseModel):
    available: bool
    p_tpk: Probability | None = None
    p_any_death: Probability | None = None
    verdict: Labelled | None = None
    factors: list[Factor] | None = None
    contributions: list[Contribution] | None = None
    # Start of the SHAP waterfall, and the booster's probability before calibration.
    base_log_odds: float | None = None
    raw_p_tpk: float | None = None
    # Distance from the training encounters over the flagging threshold (model.ood); > 1 is out.
    ood_score: float | None = None
    # p_tpk as the booster's trees are added, first tree to last; the last point is p_tpk.
    trajectory: list[TrajectoryPoint] | None = None
    # The encounter's route down a few of the booster's own trees: first, middle, last.
    tree_paths: list[TreePath] | None = None


class Notice(BaseModel):
    id: str
    text: str


class Prediction(BaseModel):
    valid: bool
    problems: list[Problem] = Field(default_factory=list)
    book: Book | None = None
    model: ModelAnswer | None = None
    in_training_range: bool | None = None
    notices: list[Notice] = Field(default_factory=list)


class SweepPoint(BaseModel):
    x: int
    # Absent when the model is missing or failed; see the sweep's notices.
    p_tpk: float | None = None
    p_any_death: float | None = None
    in_training_range: bool


class Sweep(BaseModel):
    points: list[SweepPoint]
    notices: list[Notice] = Field(default_factory=list)


class Rounds(BaseModel):
    median: float
    p10: float
    p90: float


class RoundsCount(BaseModel):
    rounds: int
    count: int


class DownedCount(BaseModel):
    downed: int
    count: int


class AgentRisk(BaseModel):
    index: int
    name: str
    p_down: float
    p_dead: float


class ThreatShare(BaseModel):
    id: str
    damage_share: float


class Simulation(BaseModel):
    n: int
    elapsed_ms: int
    p_tpk: Probability
    p_any_death: Probability
    rounds: Rounds
    model_disagrees: bool
    rounds_histogram: list[RoundsCount]
    downed_histogram: list[DownedCount]
    agents: list[AgentRisk]
    threats: list[ThreatShare]


class ClassOption(BaseModel):
    id: str
    label: str
    weapons: list[str]
    protections: list[str]
    # configs/trails.yaml and the class powers of configs/powers.yaml; empty without them.
    trails: list[Labelled]
    powers: list[Labelled]


class ModificationOption(BaseModel):
    """A modification or curse and the item it goes on; ``element`` set = a curse."""

    id: str
    label: str
    item: Literal["weapon", "protection", "accessory"]
    # Weapon kinds (melee, firing, firearm, bullets) or protection ids; None on accessories.
    applies_to: list[str] | None = None
    element: str | None = None


class WeaponOption(BaseModel):
    id: str
    label: str
    damage: str
    critical: str
    kind: str


class ProtectionOption(BaseModel):
    id: str
    label: str
    defense: int


class ThreatOption(BaseModel):
    id: str
    label: str
    challenge_value: int
    category: str | None = None
    element: str | None = None
    portrait: str | None = None


class Limits(BaseModel):
    max_threats: int
    party_size: tuple[int, int]
    trail_from_nex: int
    curse_from_nex: int


class CatalogView(BaseModel):
    # "real" or "generic" (docs/adr/0001, 0004).
    source: str
    nex_levels: list[int]
    classes: list[ClassOption]
    weapons: list[WeaponOption]
    protections: list[ProtectionOption]
    modifications: list[ModificationOption]
    threats: list[ThreatOption]
    limits: Limits
    balance: Mapping[str, float]


class TrainedOn(BaseModel):
    train_encounters: int
    test_encounters: int


class ModelMetrics(BaseModel):
    model: str
    label: str
    roc_auc: float
    brier: float
    # Mean |model - Monte Carlo| on the reference set; absent when it was not measured.
    mae_vs_mc: float | None = None


class CalibrationBin(BaseModel):
    predicted: float
    observed: float
    count: int


class Importance(BaseModel):
    feature: str
    label: str
    value: float


class LearningPoint(BaseModel):
    rows: int
    model: float | None = None
    logistic: float | None = None


class ModelView(BaseModel):
    trained_on: TrainedOn | None = None
    metrics: list[ModelMetrics] | None = None
    calibration: dict[str, list[CalibrationBin]] | None = None
    importance: list[Importance] | None = None
    learning_curve: list[LearningPoint] | None = None


class PartyPresetView(BaseModel):
    id: str
    label: str
    nex: int
    party: list[AgentSheet]
    iconic: bool | None = None


class ScenarioPresetView(BaseModel):
    id: str
    label: str
    threats: list[ThreatPick]


class Presets(BaseModel):
    parties: list[PartyPresetView]
    scenarios: list[ScenarioPresetView]
