"""Encounter sampling settings and the character-creation rules they rely on.

Parsed from already-loaded YAML mappings (``sampling:`` in configs/encounters.yaml, plus the
attribute and grade sections of configs/rules.yaml); reading the files is the caller's job.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from typing import Any

from ordem_tpk.rules.being import Side


@dataclass(frozen=True)
class CharacterRules:
    """Character-creation numbers from configs/rules.yaml (rulebook p. 11, 13-14, 26)."""

    attribute_names: tuple[str, ...]
    start_value: int
    points_to_distribute: int
    may_lower_one_to_zero: bool
    max_at_creation: int
    increase_at_nex: tuple[int, ...]
    max_value: int
    # Grade bonus after 0, 1, 2... raises: trained, veteran, expert.
    grade_bonuses: tuple[int, ...]
    grade_raise_at_nex: tuple[int, ...]
    # Each raise moves up (base + this attribute) trained skills by one grade.
    grade_raise_skill_base: int
    grade_raise_skill_attribute: str


# Item category -> how many items of it a rank may take per mission (rulebook p. 52).
CategoryLimits = Mapping[int, int]
# Categories a rank limits; 0 is unlimited (rulebook p. 53).
LIMITED_CATEGORIES = range(1, 5)
# (lowest NEX, value) pairs in ascending NEX: each value holds from its NEX up to the next.
type NexSteps[T] = tuple[tuple[int, T], ...]


@dataclass(frozen=True)
class BoundarySampling:
    """Keep encounters near the decision boundary, judged by physics (docs/adr/0011).

    Inside the band, |log(rounds for the threats to drop the party / rounds for the party to
    drop the threats)| <= ``max_abs_log_rounds_ratio``, an encounter is always kept; outside
    it, with ``outside_acceptance_probability``, so the tails stay in the data.
    """

    max_abs_log_rounds_ratio: float
    outside_acceptance_probability: float


@dataclass(frozen=True)
class TacticsSampling:
    """How well each side plays, drawn per encounter (docs/adr/0013).

    With ``optimal_probability`` both sides play the argmax (λ = ∞, the simulator before
    the softmax policy); otherwise the party's and the GM's λ are drawn apart, log-uniform
    over ``tactics_range``. Then, with ``random_gm_probability``, the GM plays at random
    (λ = 0); otherwise the GM's mercy (rules.gm_style) is drawn from Beta(``gm_mercy_beta``),
    and no ``gm_mercy_beta`` keeps it at 0 (docs/adr/0019).
    """

    tactics_range: tuple[float, float]
    optimal_probability: float
    random_gm_probability: float = 0.0
    gm_mercy_beta: tuple[float, float] | None = None


@dataclass(frozen=True)
class StatPerturbation:
    """Domain randomization of threat stat blocks, for training data only (docs/adr/0011).

    With ``probability`` an encounter's threats get new stats: HP and damage scaled by a
    factor drawn from their range, Defense, attack bonus and attacks per action shifted by
    an integer in [-shift, shift].
    """

    probability: float
    hit_points_factor: tuple[float, float]
    defense_shift: int
    attack_bonus_shift: int
    damage_factor: tuple[float, float]
    attack_count_shift: int


@dataclass(frozen=True)
class SamplingSettings:
    """Everything the encounter sampler draws from besides the catalog."""

    party_size_weights: Mapping[int, float]
    # The rank assumed from each NEX up (docs/adr/0005).
    item_limits_by_nex: NexSteps[CategoryLimits]
    max_nex: int
    nex_offset_probability: float
    # Target summed VD / summed NEX range, by party mean NEX (docs/adr/0005).
    challenge_ratio_by_nex: NexSteps[tuple[float, float]]
    max_threats: int
    lower_attribute_to_zero_probability: float
    attack_attribute_focus_probability: float
    weapon_choice_top: int
    excluded_weapons: frozenset[str]
    attack_training_probability: Mapping[str, float]
    # Chance per class of training Fortitude or Reflexes, the block and dodge skills.
    save_training_probability: Mapping[str, float]
    # Chance per encounter that the party or the threats start surprised (rulebook p. 83).
    surprise_probability: Mapping[Side, float]
    protection: str
    protection_probability: Mapping[str, float]
    character_rules: CharacterRules
    boundary: BoundarySampling | None = None
    perturbation: StatPerturbation | None = None
    # None plays both sides at λ = ∞ in every encounter.
    tactics: TacticsSampling | None = None
    # The attribute a class focuses instead of Strength or Agility (docs/adr/0011).
    focus_attribute_by_class: Mapping[str, str] = field(default_factory=dict)
    # Chance per class of training Medicine, what first aid needs to carry a kit (p. 46).
    medicine_training_probability: Mapping[str, float] = field(default_factory=dict)


def parse_character_rules(rules: Mapping[str, Any]) -> CharacterRules:
    """Read the creation rules from the whole configs/rules.yaml mapping.

    ``parse_character_rules(yaml.safe_load(rules_text)).points_to_distribute == 4``
    """
    attributes = rules["attributes"]
    grades = rules["skill_grades"]
    return CharacterRules(
        attribute_names=tuple(attributes["names"]),
        start_value=int(attributes["start_value"]),
        points_to_distribute=int(attributes["points_to_distribute"]),
        may_lower_one_to_zero=bool(attributes["may_lower_one_to_zero_for_extra_point"]),
        max_at_creation=int(attributes["max_at_creation"]),
        increase_at_nex=tuple(int(nex) for nex in attributes["increase_at_nex"]),
        max_value=int(attributes["max_value"]),
        grade_bonuses=(int(grades["trained"]), int(grades["veteran"]), int(grades["expert"])),
        grade_raise_at_nex=tuple(int(nex) for nex in rules["training_grade_raise_at_nex"]),
        grade_raise_skill_base=int(rules["training_grade_raise_skills"]["base"]),
        grade_raise_skill_attribute=str(rules["training_grade_raise_skills"]["plus_attribute"]),
    )


def parse_sampling_settings(
    sampling: Mapping[str, Any], rules: Mapping[str, Any]
) -> SamplingSettings:
    """Validate the ``sampling:`` section and pair it with the creation rules.

    ``parse_sampling_settings(encounters["sampling"], rules).max_nex == 99``
    """
    return SamplingSettings(
        party_size_weights=_party_size_weights(sampling["party_size_weights"]),
        item_limits_by_nex=_nex_steps(sampling, "item_limits_by_nex", _category_limits),
        max_nex=_at_least_one(sampling, "max_nex"),
        nex_offset_probability=_probability(sampling["nex_offset_probability"]),
        challenge_ratio_by_nex=_nex_steps(sampling, "challenge_ratio_by_nex", _ratio_range),
        max_threats=_at_least_one(sampling, "max_threats"),
        lower_attribute_to_zero_probability=_probability(
            sampling["lower_attribute_to_zero_probability"]
        ),
        attack_attribute_focus_probability=_probability(
            sampling["attack_attribute_focus_probability"]
        ),
        weapon_choice_top=_at_least_one(sampling, "weapon_choice_top"),
        excluded_weapons=frozenset(sampling["excluded_weapons"]),
        attack_training_probability=_class_probabilities(sampling["attack_training_probability"]),
        save_training_probability=_class_probabilities(sampling["save_training_probability"]),
        surprise_probability=_surprise_probabilities(sampling["surprise_probability"]),
        protection=str(sampling["protection"]),
        protection_probability=_class_probabilities(sampling["protection_probability"]),
        character_rules=parse_character_rules(rules),
        boundary=_optional(sampling, "boundary_sampling", _boundary_sampling),
        perturbation=_optional(sampling, "stat_perturbation", _stat_perturbation),
        tactics=_optional(sampling, "tactics_sampling", _tactics_sampling),
        focus_attribute_by_class={
            str(class_name): str(attribute)
            for class_name, attribute in sampling.get("focus_attribute_by_class", {}).items()
        },
        medicine_training_probability=_class_probabilities(
            sampling["medicine_training_probability"]
        ),
    )


def _optional[T](section: Mapping[str, Any], key: str, parse: Callable[[Any], T]) -> T | None:
    return None if section.get(key) is None else parse(section[key])


def _boundary_sampling(raw: Mapping[str, Any]) -> BoundarySampling:
    band = float(raw["max_abs_log_rounds_ratio"])
    if band <= 0:
        raise ValueError(f"max_abs_log_rounds_ratio must be > 0, got {raw!r}")
    return BoundarySampling(band, _probability(raw["outside_acceptance_probability"]))


def _tactics_sampling(raw: Mapping[str, Any]) -> TacticsSampling:
    # _ratio_range keeps low > 0, which the log-uniform draw needs.
    beta = raw.get("gm_mercy_beta")
    return TacticsSampling(
        _ratio_range(raw["range"]),
        _probability(raw["optimal_probability"]),
        _probability(raw.get("random_gm_probability", 0.0)),
        None if beta is None else _ratio_range(beta),
    )


def _stat_perturbation(raw: Mapping[str, Any]) -> StatPerturbation:
    return StatPerturbation(
        probability=_probability(raw["probability"]),
        hit_points_factor=_ratio_range(raw["hit_points_factor"]),
        defense_shift=_at_least_zero(raw, "defense_shift"),
        attack_bonus_shift=_at_least_zero(raw, "attack_bonus_shift"),
        damage_factor=_ratio_range(raw["damage_factor"]),
        attack_count_shift=_at_least_zero(raw, "attack_count_shift"),
    )


def _at_least_zero(section: Mapping[str, Any], key: str) -> int:
    value = int(section[key])
    if value < 0:
        raise ValueError(f"{key} must be an int >= 0, got {section[key]!r}")
    return value


def _party_size_weights(raw: Mapping[Any, Any]) -> dict[int, float]:
    weights = {int(size): float(weight) for size, weight in raw.items()}
    if not weights or min(weights) < 1 or min(weights.values()) <= 0:
        raise ValueError(
            f"party_size_weights must map sizes >= 1 to positive weights, got {dict(raw)!r}"
        )
    return weights


def _nex_steps[T](
    section: Mapping[str, Any], key: str, parse_value: Callable[[Any], T]
) -> NexSteps[T]:
    raw: Mapping[Any, Any] = section[key]
    steps = tuple((int(nex), parse_value(value)) for nex, value in sorted(raw.items(), key=_nex))
    if not steps:
        raise ValueError(f"{key} must map NEX to a value per step, got {dict(raw)!r}")
    return steps


def _nex(item: tuple[Any, Any]) -> int:
    return int(item[0])


def _step_at[T](steps: NexSteps[T], nex: float) -> T | None:
    value = None
    for lowest_nex, step_value in steps:
        if nex >= lowest_nex:
            value = step_value
    return value


def _ratio_range(raw: Any) -> tuple[float, float]:
    low, high = (float(bound) for bound in raw)
    if not 0 < low <= high:
        raise ValueError(f"range must be [low, high] with 0 < low <= high, got {raw!r}")
    return low, high


def _category_limits(raw: Mapping[Any, Any]) -> dict[int, int]:
    limits = {int(category): int(count) for category, count in raw.items()}
    if any(category not in LIMITED_CATEGORIES or count < 0 for category, count in limits.items()):
        raise ValueError(f"item limits must map categories 1-4 to counts >= 0, got {dict(raw)!r}")
    return limits


def item_limits_at(settings: SamplingSettings, nex: int) -> CategoryLimits:
    """The item limits of the rank assumed at ``nex``; below every step, no limited item.

    ``item_limits_at(settings, nex=5) == {1: 2}`` (a recruit, rulebook p. 52)
    """
    return _step_at(settings.item_limits_by_nex, nex) or {}


def challenge_ratio_range_at(settings: SamplingSettings, nex_mean: float) -> tuple[float, float]:
    """The target VD/NEX ratio range for a party of mean NEX ``nex_mean``.

    ``challenge_ratio_range_at(settings, nex_mean=12.5) == (0.75, 2.75)``
    """
    ratio_range = _step_at(settings.challenge_ratio_by_nex, nex_mean)
    if ratio_range is None:
        raise ValueError(
            f"challenge_ratio_by_nex has no step at or below NEX {nex_mean}; expected one of "
            f"{[nex for nex, _ in settings.challenge_ratio_by_nex]} to start at the lowest NEX"
        )
    return ratio_range


def _at_least_one(section: Mapping[str, Any], key: str) -> int:
    value = int(section[key])
    if value < 1:
        raise ValueError(f"{key} must be an int >= 1, got {section[key]!r}")
    return value


def _probability(raw: Any) -> float:
    value = float(raw)
    if not 0 <= value <= 1:
        raise ValueError(f"probability must be in [0, 1], got {raw!r}")
    return value


def _surprise_probabilities(raw: Mapping[str, Any]) -> dict[Side, float]:
    sides = [side.value for side in Side]
    if not set(raw) <= set(sides):
        raise ValueError(f"surprise_probability keys must be among {sides}, got {sorted(raw)}")
    chances = {Side(side): _probability(value) for side, value in raw.items()}
    if sum(chances.values()) > 1:
        raise ValueError(f"surprise_probability must sum to at most 1, got {dict(raw)!r}")
    return chances


def _class_probabilities(raw: Mapping[str, Any]) -> dict[str, float]:
    return {str(class_name): _probability(value) for class_name, value in raw.items()}
