"""Random but legal agent builds: attributes, weapon, protection and attack grade.

Legality follows configs/rules.yaml (rulebook p. 11, 13-14, 26); the remaining choices are
the "sensible player" heuristics set in the ``sampling:`` section of configs/encounters.yaml.
"""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from random import Random

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.settings import (
    CategoryLimits,
    CharacterRules,
    SamplingSettings,
    item_limits_at,
)
from ordem_tpk.rules.agents import AgentBuild, ClassRules, ProtectionSpec, WeaponSpec

STRENGTH, AGILITY = "strength", "agility"


def sample_agent_build(
    rng: Random, catalog: Catalog, settings: SamplingSettings, name: str, nex: int
) -> AgentBuild:
    """One agent of a uniformly drawn class at ``nex``.

    Protection is decided first and the weapon takes what the rank's item limits leave, so
    weapon + ammunition + protection always fit (rulebook p. 53, docs/adr/0005).

    ``sample_agent_build(Random(7), catalog, settings, "agent1", nex=20).class_rules.name``
    """
    class_rules = catalog.classes[rng.choice(sorted(catalog.classes))]
    focus = sample_attack_focus(rng, settings.attack_attribute_focus_probability)
    attributes = sample_attributes(
        rng, settings.character_rules, settings.lower_attribute_to_zero_probability, nex, focus
    )
    limits = item_limits_at(settings, nex)
    protection = sample_protection(rng, catalog, settings, class_rules, limits)
    worn = () if protection is None else (protection.category,)
    usable = usable_weapons(catalog, settings, class_rules, nex, worn)
    weapon = choose_weapon(rng, usable, settings.weapon_choice_top, attributes)
    skill = "melee" if weapon.kind == "melee" else "ranged"
    grade = sample_attack_grade(rng, settings, class_rules.name, nex)
    return AgentBuild(name, class_rules, nex, attributes, weapon, protection, {skill: grade})


def sample_attack_focus(rng: Random, focus_probability: float) -> str | None:
    """The attack attribute a focused player maxes first, or None for an unfocused build.

    ``sample_attack_focus(Random(3), 1.0) in ("strength", "agility")``
    """
    if rng.random() >= focus_probability:
        return None
    return rng.choice((STRENGTH, AGILITY))


def sample_attributes(
    rng: Random,
    rules: CharacterRules,
    lower_to_zero_probability: float,
    nex: int,
    focus: str | None = None,
) -> dict[str, int]:
    """Creation points, then the +1 increases earned up to ``nex``.

    Points go to ``focus`` until it reaches the cap (creation max, then the overall max) and
    the rest at random; ``focus=None`` spends everything at random. Five attributes at 1 plus
    4 points always total 9 at creation, lowered or not:
    ``sum(sample_attributes(Random(1), rules, 0.25, nex=5, focus="agility").values()) == 9``
    """
    attributes = _creation_attributes(rng, rules, lower_to_zero_probability, focus)
    increases = sum(nex >= mark for mark in rules.increase_at_nex)
    increases = _raise_focus(attributes, focus, increases, rules.max_value)
    _spend_points(rng, attributes, increases, rules.max_value, rules.attribute_names)
    return attributes


def _creation_attributes(
    rng: Random, rules: CharacterRules, lower_to_zero_probability: float, focus: str | None
) -> dict[str, int]:
    attributes = dict.fromkeys(rules.attribute_names, rules.start_value)
    points = rules.points_to_distribute
    names = rules.attribute_names
    if rules.may_lower_one_to_zero and rng.random() < lower_to_zero_probability:
        # A focused player never lowers the attribute they attack with.
        lowered = rng.choice([name for name in names if name != focus])
        attributes[lowered] = 0
        points += 1  # rulebook p. 14: one attribute at 0 grants one extra point
        names = tuple(name for name in names if name != lowered)
    points = _raise_focus(attributes, focus, points, rules.max_at_creation)
    _spend_points(rng, attributes, points, rules.max_at_creation, names)
    return attributes


def _spend_points(
    rng: Random, attributes: dict[str, int], points: int, cap: int, names: Sequence[str]
) -> None:
    for _ in range(points):
        eligible = [name for name in names if attributes[name] < cap]
        attributes[rng.choice(eligible)] += 1


def _raise_focus(attributes: dict[str, int], focus: str | None, points: int, cap: int) -> int:
    """Spend points on ``focus`` up to ``cap``; return the points left for random spending."""
    if focus is None:
        return points
    raised = min(points, max(cap - attributes[focus], 0))
    attributes[focus] += raised
    return points - raised


def loadout_fits(limits: CategoryLimits, categories: Iterable[int]) -> bool:
    """Whether items of these categories fit the rank's per-category limits together.

    Category 0 is never limited (rulebook p. 53).

    >>> loadout_fits({1: 2}, [1, 1, 0])
    True
    >>> loadout_fits({1: 2}, [1, 1, 1])
    False
    """
    counts = Counter(category for category in categories if category != 0)
    return all(limits.get(category, 0) >= count for category, count in counts.items())


def weapon_item_categories(weapon: WeaponSpec) -> tuple[int, ...]:
    """The weapon's item category plus its ammunition's, which is a separate item (p. 56-57).

    >>> weapon_item_categories(WeaponSpec("shotgun", 4, 6, 20, 3, "firing", "ballistic", "t", 1, 1))
    (1, 1)
    """
    if weapon.ammo_category is None:
        return (weapon.category,)
    return (weapon.category, weapon.ammo_category)


def usable_weapons(
    catalog: Catalog,
    settings: SamplingSettings,
    class_rules: ClassRules,
    nex: int,
    worn_categories: Sequence[int] = (),
) -> list[WeaponSpec]:
    """Weapons the class is proficient in, not excluded, and allowed to the rank at ``nex``.

    The weapon, its ammunition and the items already worn (``worn_categories``, e.g. the
    protection) must fit the rank's item limits together (rulebook p. 53, rank assumed from
    NEX per docs/adr/0005).
    ``[w.name for w in usable_weapons(catalog, settings, occultist, nex=5)] -> ["bow", ...]``
    """
    limits = item_limits_at(settings, nex)
    usable = [
        weapon
        for _, weapon in sorted(catalog.weapons.items())
        if weapon.proficiency in class_rules.proficiencies
        and weapon.name not in settings.excluded_weapons
        and loadout_fits(limits, (*weapon_item_categories(weapon), *worn_categories))
    ]
    if not usable:
        raise ValueError(
            f"class {class_rules.name!r} has no usable weapon at NEX {nex}; proficiencies "
            f"{sorted(class_rules.proficiencies)}, excluded {sorted(settings.excluded_weapons)}, "
            f"item limits {dict(limits)}, worn categories {list(worn_categories)}"
        )
    return usable


def choose_weapon(
    rng: Random, usable: Sequence[WeaponSpec], choice_top: int, attributes: Mapping[str, int]
) -> WeaponSpec:
    """A usable weapon that suits the agent: melee for Strength, ranged for Agility.

    Picks uniformly among the ``choice_top`` strongest that fit; a tie between Strength
    and Agility is broken at random.
    ``choose_weapon(rng, usable, 3, {"strength": 3, "agility": 1, ...}).kind == "melee"``
    """
    wants_melee = _attack_attribute(rng, attributes) == STRENGTH
    fitting = [weapon for weapon in usable if (weapon.kind == "melee") == wants_melee]
    ranked = sorted(fitting or usable, key=weapon_strength, reverse=True)
    return rng.choice(ranked[:choice_top])


def _attack_attribute(rng: Random, attributes: Mapping[str, int]) -> str:
    if attributes[STRENGTH] != attributes[AGILITY]:
        return max((STRENGTH, AGILITY), key=lambda name: attributes[name])
    return rng.choice((STRENGTH, AGILITY))


def weapon_strength(weapon: WeaponSpec) -> float:
    """Average dice damage per hit, counting the critical chance on a single d20.

    >>> weapon_strength(WeaponSpec("sword", 1, 8, 19, 2, "melee", "slashing", "tactical", 1))
    4.95
    """
    critical_chance = (21 - weapon.threat_range) / 20
    dice_average = weapon.dice * (weapon.sides + 1) / 2
    return dice_average * (1 + critical_chance * (weapon.multiplier - 1))


def sample_attack_grade(rng: Random, settings: SamplingSettings, class_name: str, nex: int) -> int:
    """Attack skill bonus: trained by class probability, raised at each grade-raise NEX.

    A trained agent at NEX 40 is a veteran (one raise, at NEX 35):
    ``sample_attack_grade(rng, settings, "combatant", nex=40) == 10``
    """
    if rng.random() >= settings.attack_training_probability.get(class_name, 0.0):
        return 0
    rules = settings.character_rules
    raises = sum(nex >= mark for mark in rules.grade_raise_at_nex)
    return rules.grade_bonuses[min(raises, len(rules.grade_bonuses) - 1)]


def sample_protection(
    rng: Random,
    catalog: Catalog,
    settings: SamplingSettings,
    class_rules: ClassRules,
    limits: CategoryLimits,
) -> ProtectionSpec | None:
    """The configured protection, worn with the class's probability if proficient and the
    rank's item ``limits`` have room for it.

    ``sample_protection(rng, catalog, settings, occultist, {1: 2}) is None``
    """
    protection = catalog.protections.get(settings.protection)
    if protection is None or protection.proficiency not in class_rules.proficiencies:
        return None
    if not loadout_fits(limits, (protection.category,)):
        return None
    if rng.random() >= settings.protection_probability.get(class_rules.name, 0.0):
        return None
    return protection
