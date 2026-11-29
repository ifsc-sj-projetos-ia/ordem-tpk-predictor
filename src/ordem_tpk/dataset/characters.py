"""Random but legal agent builds: attributes, weapon, protection and attack grade.

Legality follows configs/rules.yaml (rulebook p. 11, 13-14, 26); the remaining choices are
the "sensible player" heuristics set in the ``sampling:`` section of configs/encounters.yaml.
"""

from collections.abc import Mapping, Sequence
from random import Random

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.settings import CharacterRules, SamplingSettings, item_limits_at
from ordem_tpk.rules.agents import AgentBuild, ClassRules, ProtectionSpec, WeaponSpec

STRENGTH, AGILITY = "strength", "agility"


def sample_agent_build(
    rng: Random, catalog: Catalog, settings: SamplingSettings, name: str, nex: int
) -> AgentBuild:
    """One agent of a uniformly drawn class at ``nex``.

    ``sample_agent_build(Random(7), catalog, settings, "agent1", nex=20).class_rules.name``
    """
    class_rules = catalog.classes[rng.choice(sorted(catalog.classes))]
    attributes = sample_attributes(
        rng, settings.character_rules, settings.lower_attribute_to_zero_probability, nex
    )
    usable = usable_weapons(catalog, settings, class_rules, nex)
    weapon = choose_weapon(rng, usable, settings.weapon_choice_top, attributes)
    skill = "melee" if weapon.kind == "melee" else "ranged"
    grade = sample_attack_grade(rng, settings, class_rules.name, nex)
    protection = sample_protection(rng, catalog, settings, class_rules)
    return AgentBuild(name, class_rules, nex, attributes, weapon, protection, {skill: grade})


def sample_attributes(
    rng: Random, rules: CharacterRules, lower_to_zero_probability: float, nex: int
) -> dict[str, int]:
    """Creation points spent at random, then the +1 increases earned up to ``nex``.

    Five attributes at 1 plus 4 points always total 9 at creation, lowered or not:
    ``sum(sample_attributes(Random(1), rules, 0.25, nex=5).values()) == 9``
    """
    attributes = _creation_attributes(rng, rules, lower_to_zero_probability)
    for _ in (mark for mark in rules.increase_at_nex if nex >= mark):
        eligible = [name for name in rules.attribute_names if attributes[name] < rules.max_value]
        attributes[rng.choice(eligible)] += 1
    return attributes


def _creation_attributes(
    rng: Random, rules: CharacterRules, lower_to_zero_probability: float
) -> dict[str, int]:
    attributes = dict.fromkeys(rules.attribute_names, rules.start_value)
    points = rules.points_to_distribute
    lowered = None
    if rules.may_lower_one_to_zero and rng.random() < lower_to_zero_probability:
        lowered = rng.choice(rules.attribute_names)
        attributes[lowered] = 0
        points += 1  # rulebook p. 14: one attribute at 0 grants one extra point
    for _ in range(points):
        eligible = [
            name
            for name in rules.attribute_names
            if name != lowered and attributes[name] < rules.max_at_creation
        ]
        attributes[rng.choice(eligible)] += 1
    return attributes


def usable_weapons(
    catalog: Catalog, settings: SamplingSettings, class_rules: ClassRules, nex: int
) -> list[WeaponSpec]:
    """Weapons the class is proficient in, not excluded, and allowed to the rank at ``nex``.

    Category 0 is never limited; any other needs a slot in the rank's item limits
    (rulebook p. 52, rank assumed from NEX per docs/adr/0005).
    ``[w.name for w in usable_weapons(catalog, settings, occultist, nex=5)] -> ["bow", ...]``
    """
    limits = item_limits_at(settings, nex)
    usable = [
        weapon
        for _, weapon in sorted(catalog.weapons.items())
        if weapon.proficiency in class_rules.proficiencies
        and weapon.name not in settings.excluded_weapons
        and (weapon.category == 0 or limits.get(weapon.category, 0) >= 1)
    ]
    if not usable:
        raise ValueError(
            f"class {class_rules.name!r} has no usable weapon at NEX {nex}; proficiencies "
            f"{sorted(class_rules.proficiencies)}, excluded {sorted(settings.excluded_weapons)}, "
            f"item limits {dict(limits)}"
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
    rng: Random, catalog: Catalog, settings: SamplingSettings, class_rules: ClassRules
) -> ProtectionSpec | None:
    """The configured protection, worn with the class's probability if proficient.

    ``sample_protection(rng, catalog, settings, occultist) is None``
    """
    protection = catalog.protections.get(settings.protection)
    if protection is None or protection.proficiency not in class_rules.proficiencies:
        return None
    if rng.random() >= settings.protection_probability.get(class_rules.name, 0.0):
        return None
    return protection
