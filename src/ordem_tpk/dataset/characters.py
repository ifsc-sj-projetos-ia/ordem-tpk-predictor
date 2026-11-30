"""Random but legal agent builds: attributes, weapon, protection, attack and save grades.

Legality follows configs/rules.yaml (rulebook p. 11, 13-14, 26); the remaining choices are
the "sensible player" heuristics set in the ``sampling:`` section of configs/encounters.yaml.
"""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace
from random import Random

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.settings import (
    CategoryLimits,
    CharacterRules,
    SamplingSettings,
    item_limits_at,
)
from ordem_tpk.rules.agents import (
    HEAVY_PROTECTION,
    AgentBuild,
    ClassRules,
    ProtectionSpec,
    WeaponModification,
    WeaponSpec,
    build_conditions,
    has_proficiency,
    modified_item_categories,
    weapon_modification_fits,
)
from ordem_tpk.rules.curses import AccessoryCurse, curses_clash, item_category
from ordem_tpk.rules.trails import (
    TRAIL_REQUIRED_SKILLS,
    ClassPower,
    Trail,
    category_reduction,
)

STRENGTH, AGILITY = "strength", "agility"
# The saves block and dodge need trained (rulebook p. 88).
SAVE_SKILLS = ("fortitude", "reflexes")
TRAIL_FROM_NEX = 10  # rulebook p. 24, 28, 33
MEDICINE = "medicine"


def sample_agent_build(
    rng: Random, catalog: Catalog, settings: SamplingSettings, name: str, nex: int
) -> AgentBuild:
    """One agent of a uniformly drawn class at ``nex``.

    Protection is decided first and the weapon takes what the rank's item limits leave, then
    the weapon gets the modifications that still fit, so weapon + ammunition + protection
    always fit (rulebook p. 53, 60, docs/adr/0005).

    ``sample_agent_build(Random(7), catalog, settings, "agent1", nex=20).class_rules.name``
    """
    class_rules = catalog.classes[rng.choice(sorted(catalog.classes))]
    focus = sample_attack_focus(rng, settings.attack_attribute_focus_probability)
    if focus is not None:
        # An occultist's ritual DC rides on Presence (rulebook p. 121, docs/adr/0011).
        focus = settings.focus_attribute_by_class.get(class_rules.name, focus)
    attributes = sample_attributes(
        rng, settings.character_rules, settings.lower_attribute_to_zero_probability, nex, focus
    )
    limits = item_limits_at(settings, nex)
    wearable = wearable_protection(catalog, settings, class_rules, limits, nex)
    protection = sample_protection(rng, settings, class_rules.name, wearable)
    worn = () if protection is None else (protection.category,)
    usable = usable_weapons(catalog, settings, class_rules, nex, worn)
    weapon = choose_weapon(rng, usable, settings.weapon_choice_top, attributes)
    skill = "melee" if weapon.kind == "melee" else "ranged"
    grade = sample_attack_grade(rng, settings, class_rules.name, nex)
    saves = sample_save_grades(rng, settings, class_rules.name, nex, attributes)
    # Drawn last, so every earlier draw stays what it was before trails existed.
    trail = sample_trail(rng, catalog, class_rules.name, nex)
    grades = {skill: grade} | saves
    grades |= sample_medicine_grade(
        rng, settings, class_rules.name, trail, grades=grades, attributes=attributes, nex=nex
    )
    build = AgentBuild(
        name, class_rules, nex, attributes, weapon, protection, grades, trail=trail
    )
    return outfit(catalog, build, limits)


def outfit(catalog: Catalog, build: AgentBuild, limits: CategoryLimits) -> AgentBuild:
    """``build`` with the weapon modifications and curses, the cursed accessory and the class
    powers a sensible player takes within the rank's item ``limits`` (rulebook p. 52, 144).

    ``outfit(catalog, katana_build, {1: 3, 2: 3, 3: 3, 4: 2}).weapon_modifications``
    """
    weapon, nex = build.weapon, build.nex
    worn = () if build.protection is None else (build.protection.category,)
    reduction = category_reduction(build.trail, nex)
    cursed = catalog.curse_rules.allowed_at(nex)
    mods = best_weapon_modifications(catalog, weapon, limits, worn, reduction, cursed=cursed)
    carried = (*worn, *modified_item_categories(weapon, mods, reduction))
    build = replace(
        build,
        weapon_modifications=mods,
        accessory_curses=best_accessory_curses(catalog, limits, carried) if cursed else (),
    )
    return replace(build, class_powers=sample_class_powers(catalog, build))


def sample_class_powers(catalog: Catalog, build: AgentBuild) -> tuple[ClassPower, ...]:
    """The class powers a sensible player has taken by the build's NEX: one per pick reached
    (rulebook p. 25, 29, 33), in the config's priority order, skipping a power whose
    prerequisites fail or that does nothing for the build's weapon and protection.

    Drawn with no dice, so the earlier draws of the build stay what they were.
    ``sample_class_powers(catalog, katana_combatant_at_nex_30)`` -> heavy_blow, heavy_protection
    """
    picks = sum(build.nex >= mark for mark in catalog.class_power_picks)
    conditions = build_conditions(build)
    gear = {build.weapon.proficiency} | (
        {build.protection.proficiency} if build.protection else set()
    )
    trained = {skill for skill, grade in build.grades.items() if grade > 0}
    chosen: list[ClassPower] = []
    for power in catalog.class_powers.get(build.class_rules.name, ()):
        held = [taken.power_id for taken in chosen]
        allowed = power.allowed(build.nex, build.attributes, trained, held)
        if len(chosen) < picks and allowed and _helps(power, conditions, gear):
            chosen.append(power)
    return tuple(chosen)


def _helps(power: ClassPower, conditions: frozenset[str], gear: set[str]) -> bool:
    # A proficiency helps only for the gear carried; any other effect when its condition holds.
    return any(
        (effect.condition is None or effect.condition in conditions)
        and (effect.kind != "proficiency" or effect.params.get("with") in gear)
        for effect in power.effects
    )


def sample_trail(rng: Random, catalog: Catalog, class_name: str, nex: int) -> Trail | None:
    """A trail of the class, uniform among those with a modeled power, from NEX 10
    (rulebook p. 24, 28, 33); None below it or when the class has none.

    shortcut: the weapon is drawn before the trail, so a sniper never gets the tactical
    long-bullet rifles Mira de Elite allows and the favorite weapon's lower category only
    buys modifications; upgrade if those builds matter.
    ``sample_trail(Random(1), catalog, "combatant", nex=10).class_name == "combatant"``
    """
    if nex < TRAIL_FROM_NEX:
        return None
    playable = sorted(
        trail_id for trail_id, trail in catalog.trails.get(class_name, {}).items() if trail.playable
    )
    return catalog.trails[class_name][rng.choice(playable)] if playable else None


def best_weapon_modifications(  # noqa: PLR0913 - the cursed flag is its own rank rule
    catalog: Catalog,
    weapon: WeaponSpec,
    limits: CategoryLimits,
    worn_categories: Sequence[int],
    reduction: int = 0,
    *,
    cursed: bool = False,
) -> tuple[WeaponModification, ...]:
    """The modifications a sensible player puts on ``weapon`` within the rank's item limits.

        Hitting comes first, since high-Defense threats are what high-NEX agents miss: attack
        bonus, then weapon dice, flat damage, extra dice, threat range, multiplier. Each one that
        still fits with the worn items is kept (rulebook p. 53, 60); ``reduction`` is the
    favorite weapon's lower category (Aniquilador, p. 26), which leaves room for more.
    With ``cursed`` (the rank allows cursed items, p. 144) the weapon curses come first, in
    the config's order, never two whose elements oppress each other.
        ``best_weapon_modifications(catalog, katana, {1: 3, 2: 2, 3: 1}, (2,))`` -> accurate, cruel
    """
    fitting = [
        m for m in catalog.weapon_modifications.values() if weapon_modification_fits(m, weapon)
    ]
    plain = sorted(
        (m for m in fitting if m.element is None), key=_modification_priority, reverse=True
    )
    curses = [m for m in fitting if m.element is not None and m.sampled] if cursed else []
    oppresses = catalog.curse_rules.oppresses
    chosen: list[WeaponModification] = []
    for mod in (*curses, *plain):
        categories = modified_item_categories(weapon, [*chosen, mod], reduction)
        clash = curses_clash([m.element for m in (*chosen, mod)], oppresses)
        if not clash and loadout_fits(limits, (*categories, *worn_categories)):
            chosen.append(mod)
    return tuple(chosen)


def best_accessory_curses(
    catalog: Catalog, limits: CategoryLimits, carried_categories: Sequence[int]
) -> tuple[AccessoryCurse, ...]:
    """The curses a sensible player puts on one accessory with what the rank's item limits
    leave beside ``carried_categories`` (rulebook p. 144, 147): the config's order, each
    that still fits and does not clash, so an empty tuple when not even one fits.

    ``best_accessory_curses(catalog, {1: 3, 2: 3, 3: 2, 4: 1}, (2, 4))`` -> defense, vitality
    """
    rules = catalog.curse_rules
    chosen: list[AccessoryCurse] = []
    for curse in catalog.accessory_curses.values():
        category = item_category(rules.accessory_category, [*chosen, curse])
        clash = curses_clash([c.element for c in (*chosen, curse)], rules.oppresses)
        if not clash and loadout_fits(limits, (*carried_categories, category)):
            chosen.append(curse)
    return tuple(chosen)


def _modification_priority(mod: WeaponModification) -> tuple[int, ...]:
    extra_dice = mod.extra_damage[0] if mod.extra_damage else 0
    return (
        mod.attack_bonus,
        mod.extra_weapon_dice,
        mod.damage_bonus,
        extra_dice,
        mod.threat_range_bonus,
        mod.multiplier_bonus,
    )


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
    return raised_grade(settings.character_rules, nex)


def raised_grade(rules: CharacterRules, nex: int) -> int:
    """The bonus of a trained skill raised at every grade raise reached by ``nex`` (p. 26).

    ``raised_grade(rules, nex=40) == 10``
    """
    raises = sum(nex >= mark for mark in rules.grade_raise_at_nex)
    return rules.grade_bonuses[min(raises, len(rules.grade_bonuses) - 1)]


def sample_save_grades(
    rng: Random,
    settings: SamplingSettings,
    class_name: str,
    nex: int,
    attributes: Mapping[str, int],
) -> dict[str, int]:
    """Fortitude or Reflexes (drawn evenly) trained with the class probability, for block and
    dodge; empty when untrained.

    It takes the grade raises too while the raises' skill count (base + Intellect, p. 26)
    has room beside the attack skill, counted as raised even when untrained.
    shortcut: one save at most, though specialists may train both; upgrade if sampled
    agents should react more.
    ``sample_save_grades(rng, settings, "combatant", 40, attributes) == {"reflexes": 10}``
    """
    if rng.random() >= settings.save_training_probability.get(class_name, 0.0):
        return {}
    rules = settings.character_rules
    save = rng.choice(SAVE_SKILLS)
    allowed = rules.grade_raise_skill_base + attributes[rules.grade_raise_skill_attribute]
    if allowed > 1:
        return {save: raised_grade(rules, nex)}
    return {save: rules.grade_bonuses[0]}


def sample_medicine_grade(  # noqa: PLR0913 - the class, trail, grades so far and NEX it reads
    rng: Random,
    settings: SamplingSettings,
    class_name: str,
    trail: Trail | None,
    *,
    grades: Mapping[str, int],
    attributes: Mapping[str, int],
    nex: int,
) -> dict[str, int]:
    """Medicine trained with the class probability, always for a trail that needs it
    (Médico de Campo, rulebook p. 31); empty when untrained.

    Raised with the others while the raises' skill count (base + Intellect, p. 26) has room
    after the skills ``grades`` already raised.
    ``sample_medicine_grade(rng, settings, "specialist", medic, grades={}, attributes=a, nex=10)``
    -> ``{"medicine": 5}``
    """
    needed = trail is not None and TRAIL_REQUIRED_SKILLS.get(trail.trail_id) == MEDICINE
    chance = settings.medicine_training_probability.get(class_name, 0.0)
    if not needed and rng.random() >= chance:
        return {}
    rules = settings.character_rules
    raised = sum(grade > rules.grade_bonuses[0] for grade in grades.values())
    allowed = rules.grade_raise_skill_base + attributes[rules.grade_raise_skill_attribute]
    grade = raised_grade(rules, nex) if allowed > raised else rules.grade_bonuses[0]
    return {MEDICINE: grade}


def sample_protection(
    rng: Random, settings: SamplingSettings, class_name: str, wearable: ProtectionSpec | None
) -> ProtectionSpec | None:
    """The ``wearable`` protection (see ``wearable_protection``), worn with the class's
    probability.

    ``sample_protection(rng, settings, "occultist", light) is None``
    """
    if wearable is None:
        return None
    if rng.random() >= settings.protection_probability.get(class_name, 0.0):
        return None
    return wearable


def wearable_protection(
    catalog: Catalog,
    settings: SamplingSettings,
    class_rules: ClassRules,
    limits: CategoryLimits,
    nex: int,
) -> ProtectionSpec | None:
    """Heavy protection if the class may wear it at ``nex``, else the configured one; only
    if proficient and the rank's item ``limits`` have room for it.

    ``wearable_protection(catalog, settings, combatant, {1: 3, 2: 2}, nex=30).name == "heavy"``
    """
    # Worn instead of the configured protection by agents who may (Proteção Pesada, p. 25).
    for name in (HEAVY_PROTECTION, settings.protection):
        protection = catalog.protections.get(name)
        if (
            protection is not None
            and has_proficiency(class_rules, protection.proficiency, nex)
            and loadout_fits(limits, (protection.category,))
        ):
            return protection
    return None
