"""Encounter sampling settings and the character-creation rules they rely on.

Parsed from already-loaded YAML mappings (``sampling:`` in configs/encounters.yaml, plus the
attribute and grade sections of configs/rules.yaml); reading the files is the caller's job.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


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


# Item category -> how many items of it a rank may take per mission (rulebook p. 52).
CategoryLimits = Mapping[int, int]
# Categories a rank limits; 0 is unlimited (rulebook p. 52).
LIMITED_CATEGORIES = range(1, 5)


@dataclass(frozen=True)
class SamplingSettings:
    """Everything the encounter sampler draws from besides the catalog."""

    party_size_weights: Mapping[int, float]
    # (lowest NEX, limits) steps, ascending: the rank assumed from that NEX up (docs/adr/0005).
    item_limits_by_nex: tuple[tuple[int, CategoryLimits], ...]
    max_nex: int
    nex_offset_probability: float
    challenge_ratio_range: tuple[float, float]
    max_threats: int
    lower_attribute_to_zero_probability: float
    attack_attribute_focus_probability: float
    weapon_choice_top: int
    excluded_weapons: frozenset[str]
    attack_training_probability: Mapping[str, float]
    protection: str
    protection_probability: Mapping[str, float]
    character_rules: CharacterRules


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
    )


def parse_sampling_settings(
    sampling: Mapping[str, Any], rules: Mapping[str, Any]
) -> SamplingSettings:
    """Validate the ``sampling:`` section and pair it with the creation rules.

    ``parse_sampling_settings(encounters["sampling"], rules).max_nex == 50``
    """
    low, high = (float(bound) for bound in sampling["challenge_ratio_range"])
    if not 0 < low <= high:
        raise ValueError(
            f"challenge_ratio_range must be [low, high] with 0 < low <= high, got "
            f"{sampling['challenge_ratio_range']!r}"
        )
    return SamplingSettings(
        party_size_weights=_party_size_weights(sampling["party_size_weights"]),
        item_limits_by_nex=_item_limits_by_nex(sampling["item_limits_by_nex"]),
        max_nex=_at_least_one(sampling, "max_nex"),
        nex_offset_probability=_probability(sampling["nex_offset_probability"]),
        challenge_ratio_range=(low, high),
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
        protection=str(sampling["protection"]),
        protection_probability=_class_probabilities(sampling["protection_probability"]),
        character_rules=parse_character_rules(rules),
    )


def _party_size_weights(raw: Mapping[Any, Any]) -> dict[int, float]:
    weights = {int(size): float(weight) for size, weight in raw.items()}
    if not weights or min(weights) < 1 or min(weights.values()) <= 0:
        raise ValueError(
            f"party_size_weights must map sizes >= 1 to positive weights, got {dict(raw)!r}"
        )
    return weights


def _item_limits_by_nex(raw: Mapping[Any, Any]) -> tuple[tuple[int, CategoryLimits], ...]:
    steps = tuple(
        (int(nex), _category_limits(limits)) for nex, limits in sorted(raw.items(), key=_int_key)
    )
    if not steps:
        raise ValueError(
            f"item_limits_by_nex must map NEX to {{category: count}}, got {dict(raw)!r}"
        )
    return steps


def _int_key(item: tuple[Any, Any]) -> int:
    return int(item[0])


def _category_limits(raw: Mapping[Any, Any]) -> dict[int, int]:
    limits = {int(category): int(count) for category, count in raw.items()}
    if any(category not in LIMITED_CATEGORIES or count < 0 for category, count in limits.items()):
        raise ValueError(f"item limits must map categories 1-4 to counts >= 0, got {dict(raw)!r}")
    return limits


def item_limits_at(settings: SamplingSettings, nex: int) -> CategoryLimits:
    """The item limits of the rank assumed at ``nex``; below every step, no limited item.

    ``item_limits_at(settings, nex=5) == {1: 2}`` (a recruit, rulebook p. 52)
    """
    limits: CategoryLimits = {}
    for lowest_nex, step_limits in settings.item_limits_by_nex:
        if nex >= lowest_nex:
            limits = step_limits
    return limits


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


def _class_probabilities(raw: Mapping[str, Any]) -> dict[str, float]:
    return {str(class_name): _probability(value) for class_name, value in raw.items()}
