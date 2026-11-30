"""Build an agent's combat stats from class, NEX, attributes and gear (rulebook ch. 1 and 3)."""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from math import prod
from typing import Any

from ordem_tpk.rules.being import Attack, Being, CheckBonus, Side
from ordem_tpk.rules.curses import AccessoryCurse, cursed_attributes, item_category, with_accessory
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from ordem_tpk.rules.powers import ClassPowers, agent_powers
from ordem_tpk.rules.trail_build import (
    ALL_DAMAGE_TYPES,
    agent_conditions,
    apply_trail,
    trail_grants_proficiency,
)
from ordem_tpk.rules.trails import ClassPower, Trail, TrailEffect, TrailPower

STRENGTH_DAMAGE_KINDS = frozenset({"melee", "thrown"})
# Out-of-combat skills the simulator rolls and their attribute (rulebook p. 41-46): first
# aid, the SAN cost of a ritual, Acalmar.
CARE_SKILL_ATTRIBUTES = {"medicine": "intellect", "occultism": "intellect", "diplomacy": "presence"}
# Ammunition the "bullets" modifications fit: not arrows, not shotgun shells (rulebook p. 60).
BULLET_AMMO = frozenset({"short_bullets", "long_bullets"})
# The heavy protection and the trail condition of wearing it (Tanque de Guerra, p. 26).
HEAVY_PROTECTION, WEARING_HEAVY = "heavy", "heavy_protection"
# What a weapon modification may name in applies_to (configs/powers.yaml, p. 60-61).
MODIFICATION_TARGETS = frozenset({"melee", "firing", "firearm", "bullets"})


@dataclass(frozen=True)
class ClassRules:
    """Per-class progression numbers from configs/rules.yaml and configs/powers.yaml."""

    name: str
    hit_points_initial: int
    hit_points_per_level: int
    proficiencies: frozenset[str]
    powers: ClassPowers = field(default_factory=ClassPowers)
    # SAN = initial + per_level for each NEX level after the first (rulebook p. 25, 29, 33).
    sanity_initial: int = 0
    sanity_per_level: int = 0
    # Skills the class always trains, at their trained bonus (occultist: occultism, will).
    trained_grades: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class WeaponSpec:
    """A row of the weapons table (rulebook p. 56-57)."""

    name: str
    dice: int
    sides: int
    threat_range: int
    multiplier: int
    kind: str
    damage_type: str
    proficiency: str
    # Item category 0-IV (rulebook p. 53): a rank takes only so many of each per mission.
    category: int
    # Category of the ammunition item a firing weapon needs (p. 56-57), None without ammo.
    ammo_category: int | None = None
    # The ammunition's kind (arrows, short_bullets, long_bullets, shells), None without ammo.
    ammo: str | None = None


@dataclass(frozen=True)
class WeaponModification:
    """A weapon modification (rulebook p. 60-61); each raises the item category.

    ``applies_to`` holds weapon kinds (melee, firing), "firearm" (firing and ballistic) or
    "bullets", a modification of the ammunition whose category rises instead of the weapon's.
    ``extra_weapon_dice`` multiply on a critical; ``extra_damage`` (dice, sides) does not.
    """

    mod_id: str
    applies_to: frozenset[str]
    category_increase: int = 1
    attack_bonus: int = 0
    damage_bonus: int = 0
    threat_range_bonus: int = 0
    multiplier_bonus: int = 0
    extra_weapon_dice: int = 0
    extra_damage: tuple[int, int] | None = None
    # A curse (rulebook p. 144-146) has its element (None = a plain modification) and the
    # extra category the first curse on an item adds (II instead of I, p. 144).
    element: str | None = None
    curse_surcharge: int = 0
    # Predadora doubles the threat range before anything widens it (p. 146).
    threat_range_multiplier: int = 1
    # extra_damage's own type (None = the weapon's) and whether it multiplies (Lancinante).
    extra_damage_type: str | None = None
    extra_damage_multiplies: bool = False
    # Turn-time effects in the trails vocabulary (Energética, Vibrante), played like a trail's.
    effects: tuple[TrailEffect, ...] = ()
    # False keeps it out of the sampler (Antielemento needs the threats, drawn after).
    sampled: bool = True

    @property
    def on_ammo(self) -> bool:
        return "bullets" in self.applies_to


@dataclass(frozen=True)
class ProtectionModification:
    """A protection modification (rulebook p. 62): Defense, resistance on each of the
    protection's damage types, and one item category more."""

    mod_id: str
    applies_to: frozenset[str]
    category_increase: int = 1
    defense_bonus: int = 0
    resistance_bonus: int = 0
    # Curses (rulebook p. 146-147): element, first-curse surcharge, and RD on every damage
    # type by protection name (Cinética: 2 light or shield, 5 heavy).
    element: str | None = None
    curse_surcharge: int = 0
    general_resistance: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class ProtectionSpec:
    """A row of the protections table (rulebook p. 62)."""

    name: str
    defense: int
    proficiency: str
    resistances: Mapping[str, int] = field(default_factory=dict)
    # Item category (p. 62), counted against the rank's item limits like any other item.
    category: int = field(kw_only=True)


@dataclass(frozen=True)
class StatOverrides:
    """Values a sheet sets by hand in place of the rulebook formulas; None keeps the formula.

    The simulator models only the powers of docs/adr/0008, not origins or tracks, so a GM
    matching a paper sheet writes the final number here. ``attack_bonus`` and
    ``damage_bonus`` replace the flat part of the attack test and of the weapon damage;
    ``resistances`` replaces the whole table.
    """

    max_hit_points: int | None = None
    defense: int | None = None
    attack_bonus: int | None = None
    damage_bonus: int | None = None
    resistances: Mapping[str, int] | None = None


@dataclass(frozen=True)
class AgentBuild:
    """Everything that defines one agent's combat profile."""

    name: str
    class_rules: ClassRules
    nex: int
    attributes: Mapping[str, int]
    weapon: WeaponSpec
    protection: ProtectionSpec | None
    grades: Mapping[str, int]  # skill -> grade bonus (0, 5, 10, 15)
    overrides: StatOverrides = field(default_factory=StatOverrides)
    weapon_modifications: tuple[WeaponModification, ...] = ()
    protection_modifications: tuple[ProtectionModification, ...] = ()
    # The class trail, from NEX 10 (configs/trails.yaml, docs/adr/0009); None = no trail.
    trail: Trail | None = None
    # Curses on the agent's one cursed accessory (rulebook p. 147); () = no accessory.
    accessory_curses: tuple[AccessoryCurse, ...] = ()
    # Class powers with combat numbers (configs/powers.yaml class_powers), folded into the
    # trail by ``effective_trail``.
    class_powers: tuple[ClassPower, ...] = ()


def has_proficiency(class_rules: ClassRules, proficiency: str, nex: int) -> bool:
    """Whether the class uses ``proficiency`` at ``nex``: from the start, or from the NEX a
    power grants it (Proteção Pesada, rulebook p. 25).

    ``has_proficiency(combatant, "heavy_protection", nex=30) is True``
    """
    unlock = class_rules.powers.proficiency_unlocks.get(proficiency)
    return proficiency in class_rules.proficiencies or (unlock is not None and nex >= unlock)


def hit_points_at(class_rules: ClassRules, vigor: int, nex: int, nex_levels: Sequence[int]) -> int:
    """Max HP: initial + Vigor, then per-level + Vigor for each NEX level after the first.

    A NEX 10% combatant with Vigor 2: 20+2 at 5%, +4+2 at 10% = 28 (rulebook p. 25).

    >>> combatant = ClassRules("combatant", 20, 4, frozenset())
    >>> hit_points_at(combatant, vigor=2, nex=10, nex_levels=[5, 10, 15])
    28
    """
    first = class_rules.hit_points_initial + vigor
    return first + levels_after_first(nex, nex_levels) * (class_rules.hit_points_per_level + vigor)


def levels_after_first(nex: int, nex_levels: Sequence[int]) -> int:
    """How many NEX levels the agent gained after the first one (NEX 5%).

    >>> levels_after_first(15, [5, 10, 15])
    2
    """
    if nex not in nex_levels:
        raise ValueError(f"nex must be one of {list(nex_levels)}, got {nex!r}")
    return list(nex_levels).index(nex)


def weapon_attack(build: AgentBuild) -> Attack:
    """The agent's attack with its weapon: Melee (Str) or Ranged (Agi) check (rulebook p. 82).

    ``weapon_attack(build).check`` -> ``CheckBonus(strength, melee grade)`` for a sword.
    """
    weapon = build.weapon
    if weapon.proficiency not in build.class_rules.proficiencies and not (
        trail_grants_proficiency(
            effective_trail(build), build.nex, build_conditions(build), weapon.proficiency
        )
    ):
        raise ValueError(
            f"{build.class_rules.name} lacks proficiency {weapon.proficiency!r} for "
            f"{weapon.name!r}; expected one of {sorted(build.class_rules.proficiencies)}"
        )
    mods = build.weapon_modifications
    _require_modifications_fit(mods, weapon.name, lambda mod: weapon_modification_fits(mod, weapon))
    skill, attribute = ("melee", "strength") if weapon.kind == "melee" else ("ranged", "agility")
    strength_bonus = build.attributes["strength"] if weapon.kind in STRENGTH_DAMAGE_KINDS else 0
    damage = DamageComponent(
        weapon.dice + sum(mod.extra_weapon_dice for mod in mods),
        weapon.sides,
        strength_bonus + sum(mod.damage_bonus for mod in mods),
        weapon.damage_type,
    )
    extra = tuple(
        DamageComponent(
            *mod.extra_damage,
            0,
            mod.extra_damage_type or weapon.damage_type,
            multiplies=mod.extra_damage_multiplies,
        )
        for mod in mods
        if mod.extra_damage
    )
    attack_bonus = build.grades.get(skill, 0) + sum(mod.attack_bonus for mod in mods)
    return Attack(
        weapon.name,
        1,
        CheckBonus(build.attributes[attribute], attack_bonus),
        (damage, *extra),
        _threat_range(weapon, mods),
        weapon.multiplier + sum(mod.multiplier_bonus for mod in mods),
        melee=weapon.kind == "melee",
        aimed=skill == "ranged" and build.grades.get(skill, 0) > 0,
    )


def _threat_range(weapon: WeaponSpec, mods: Sequence[WeaponModification]) -> int:
    # Doubling comes before widening (Predadora, rulebook p. 146): 19 doubled is 17.
    width = (21 - weapon.threat_range) * prod(mod.threat_range_multiplier for mod in mods)
    return 21 - width - sum(mod.threat_range_bonus for mod in mods)


def build_conditions(build: AgentBuild) -> frozenset[str]:
    """The trail conditions the build's weapon and training meet (rules.trail_build).

    ``"melee" in build_conditions(katana_build)``
    """
    weapon = build.weapon
    aims = build.grades.get("ranged", 0) > 0
    conditions = agent_conditions(weapon.kind, weapon.damage_type, weapon.ammo, aims)
    wears_heavy = build.protection is not None and build.protection.name == HEAVY_PROTECTION
    return conditions | {WEARING_HEAVY} if wears_heavy else conditions


def weapon_modification_fits(mod: WeaponModification, weapon: WeaponSpec) -> bool:
    """Whether ``mod`` may go on ``weapon`` (rulebook p. 60).

    ``weapon_modification_fits(hollow_point, shotgun) is False``: shells are not bullets.
    """
    fits = {
        "melee": weapon.kind == "melee",
        "firing": weapon.kind == "firing",
        "firearm": weapon.kind == "firing" and weapon.damage_type == "ballistic",
        "bullets": weapon.ammo in BULLET_AMMO,
    }
    return any(fits.get(target, False) for target in mod.applies_to)


def modified_item_categories(
    weapon: WeaponSpec, mods: Sequence[WeaponModification], reduction: int = 0
) -> tuple[int, ...]:
    """Item categories of the weapon and its ammunition once modified (rulebook p. 53, 60);
    ``reduction`` lowers the weapon's, never below 0 (a favorite weapon, p. 26).

    A category I katana with two modifications is a category III item:
    ``modified_item_categories(katana, [accurate, cruel]) == (3,)``
    """
    raised = item_category(weapon.category, [m for m in mods if not m.on_ammo])
    weapon_category = max(raised - reduction, 0)
    if weapon.ammo_category is None:
        return (weapon_category,)
    ammo_category = item_category(weapon.ammo_category, [m for m in mods if m.on_ammo])
    return (weapon_category, ammo_category)


def _require_modifications_fit(
    mods: Sequence[WeaponModification] | Sequence[ProtectionModification],
    item: str,
    fits: Callable[[Any], bool],
) -> None:
    ids = [mod.mod_id for mod in mods]
    if len(set(ids)) != len(ids):
        raise ValueError(f"modifications {ids} repeat on {item!r}; expected each at most once")
    wrong = [mod.mod_id for mod in mods if not fits(mod)]
    if wrong:
        raise ValueError(f"modifications {wrong} do not fit {item!r}; expected matching items")


def build_agent(build: AgentBuild, nex_levels: Sequence[int], defense_base: int = 10) -> Being:
    """A fresh agent ready for combat: the rulebook formulas, then the sheet's overrides.

    ``build_agent(build, nex_levels=[5, 10, 15]).max_hit_points``
    """
    return apply_overrides(rulebook_agent(build, nex_levels, defense_base), build.overrides)


def rulebook_agent(build: AgentBuild, nex_levels: Sequence[int], defense_base: int = 10) -> Being:
    """A fresh agent from the rulebook formulas alone, ignoring ``build.overrides``.

    What a sheet would show before any manual adjustment:
    ``rulebook_agent(build, nex_levels=[5, 10, 15]).defense``
    """
    # The accessory's attributes feed every derived number (rulebook p. 147).
    build = replace(build, attributes=cursed_attributes(build.attributes, build.accessory_curses))
    protection = build.protection
    if protection and not has_proficiency(build.class_rules, protection.proficiency, build.nex):
        raise ValueError(
            f"{build.class_rules.name} lacks proficiency {protection.proficiency!r} for "
            f"{protection.name!r} protection"
        )
    attributes = build.attributes
    grades = skill_grades(build)
    levels = levels_after_first(build.nex, nex_levels)
    armor, resistances = _protection_values(protection, build.protection_modifications)
    agent = Being(
        name=build.name,
        side=Side.PARTY,
        defense=defense_base + attributes["agility"] + armor,  # rulebook p. 36
        max_hit_points=hit_points_at(build.class_rules, attributes["vigor"], build.nex, nex_levels),
        attacks=(weapon_attack(build),),
        initiative=CheckBonus(attributes["agility"], grades.get("initiative", 0)),
        fortitude=CheckBonus(attributes["vigor"], grades.get("fortitude", 0)),
        reflexes=CheckBonus(attributes["agility"], grades.get("reflexes", 0)),
        will=CheckBonus(attributes["presence"], grades.get("will", 0)),
        defenses=DamageDefenses(resistances=resistances),
        trained=frozenset(skill for skill, grade in grades.items() if grade > 0),
        powers=agent_powers(build.class_rules.powers, build.nex, levels, attributes),
        nex=build.nex,
        max_sanity=build.class_rules.sanity_initial + levels * build.class_rules.sanity_per_level,
        skills={
            skill: CheckBonus(attributes[attribute], grades.get(skill, 0))
            for skill, attribute in CARE_SKILL_ATTRIBUTES.items()
        },
        attributes=dict(attributes),
    )
    agent = with_accessory(agent, build.accessory_curses)
    conditions = build_conditions(build)
    return apply_trail(agent, effective_trail(build), build.nex, attributes, conditions)


def effective_trail(build: AgentBuild) -> Trail | None:
    """The build's trail plus its class powers and the weapon curses' turn-time effects as
    more powers, so the trail machinery applies and plays them; None when there is nothing.

    ``effective_trail(build_with_vibrant_katana).effects_at(build.nex)`` -> the extra attack.
    """
    owned = [e for p in build.class_powers for e in p.effects]
    owned += build.trail.effects_at(build.nex) if build.trail else ()
    effects = tuple(
        _cheaper_if_owned(effect, owned)
        for mod in build.weapon_modifications
        for effect in mod.effects
    )
    extra = [power.as_trail_power() for power in build.class_powers]
    if effects:
        extra.append(TrailPower("weapon_curses", 0, True, effects))
    if not extra:
        return build.trail
    base = build.trail or Trail("", build.class_rules.name, ())
    return replace(base, powers=(*base.powers, *extra))


def _cheaper_if_owned(effect: TrailEffect, owned: Sequence[TrailEffect]) -> TrailEffect:
    # Vibrante: an agent who already has Ataque Extra pays 1 PE less for it (rulebook p. 146);
    # the cheaper copy wins the tie in the turn logic, which buys one of the two.
    same = [
        mine
        for mine in owned
        if (mine.kind, mine.condition, mine.frequency, mine.cost)
        == (effect.kind, effect.condition, effect.frequency, effect.cost)
    ]
    return replace(effect, cost=effect.cost - 1) if same else effect


def skill_grades(build: AgentBuild) -> dict[str, int]:
    """The build's grades, with the skills its class always trains at least trained.

    ``skill_grades(occultist_build)["occultism"] == 5`` even when the sheet leaves it out.
    """
    trained = build.class_rules.trained_grades
    return {
        skill: max(build.grades.get(skill, 0), trained.get(skill, 0))
        for skill in {*build.grades, *trained}
    }


def _protection_values(
    protection: ProtectionSpec | None, mods: Sequence[ProtectionModification]
) -> tuple[int, dict[str, int]]:
    if protection is None:
        if mods:
            raise ValueError(f"protection modifications {mods} need a protection; got None")
        return 0, {}
    _require_modifications_fit(mods, protection.name, lambda mod: protection.name in mod.applies_to)
    extra = sum(mod.resistance_bonus for mod in mods)
    resistances = {kind: amount + extra for kind, amount in protection.resistances.items()}
    general = sum(mod.general_resistance.get(protection.name, 0) for mod in mods)
    if general:
        resistances = {kind: resistances.get(kind, 0) + general for kind in ALL_DAMAGE_TYPES}
    return protection.defense + sum(mod.defense_bonus for mod in mods), resistances


def apply_overrides(agent: Being, overrides: StatOverrides) -> Being:
    """A fresh copy of ``agent`` with every set override in place of the computed value.

    ``apply_overrides(agent, StatOverrides(defense=20)).defense == 20``
    """
    resistances = agent.defenses.resistances
    if overrides.resistances is not None:
        resistances = dict(overrides.resistances)
    return replace(
        agent,
        defense=_chosen(overrides.defense, agent.defense),
        max_hit_points=_chosen(overrides.max_hit_points, agent.max_hit_points),
        attacks=tuple(_override_attack(attack, overrides) for attack in agent.attacks),
        defenses=replace(agent.defenses, resistances=resistances),
    )


def _override_attack(attack: Attack, overrides: StatOverrides) -> Attack:
    check = replace(attack.check, bonus=_chosen(overrides.attack_bonus, attack.check.bonus))
    weapon_damage, *extra = attack.damage
    # The override sets the weapon's flat damage; extra dice from modifications keep theirs.
    weapon_damage = replace(
        weapon_damage, bonus=_chosen(overrides.damage_bonus, weapon_damage.bonus)
    )
    return replace(attack, check=check, damage=(weapon_damage, *extra))


def _chosen(override: int | None, computed: int) -> int:
    return computed if override is None else override
