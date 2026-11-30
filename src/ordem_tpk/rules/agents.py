"""Build an agent's combat stats from class, NEX, attributes and gear (rulebook ch. 1 and 3)."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace

from ordem_tpk.rules.being import Attack, Being, CheckBonus, Side
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses

STRENGTH_DAMAGE_KINDS = frozenset({"melee", "thrown"})


@dataclass(frozen=True)
class ClassRules:
    """Per-class progression numbers from configs/rules.yaml."""

    name: str
    hit_points_initial: int
    hit_points_per_level: int
    proficiencies: frozenset[str]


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

    The simulator does not model class powers, origins or tracks, so a GM matching a paper
    sheet writes the final number here. ``attack_bonus`` and ``damage_bonus`` replace the flat
    part of the attack test and of the weapon damage; ``resistances`` replaces the whole table.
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


def hit_points_at(class_rules: ClassRules, vigor: int, nex: int, nex_levels: Sequence[int]) -> int:
    """Max HP: initial + Vigor, then per-level + Vigor for each NEX level after the first.

    A NEX 10% combatant with Vigor 2: 20+2 at 5%, +4+2 at 10% = 28 (rulebook p. 25).

    >>> combatant = ClassRules("combatant", 20, 4, frozenset())
    >>> hit_points_at(combatant, vigor=2, nex=10, nex_levels=[5, 10, 15])
    28
    """
    if nex not in nex_levels:
        raise ValueError(f"nex must be one of {list(nex_levels)}, got {nex!r}")
    levels_after_first = list(nex_levels).index(nex)
    first = class_rules.hit_points_initial + vigor
    return first + levels_after_first * (class_rules.hit_points_per_level + vigor)


def weapon_attack(build: AgentBuild) -> Attack:
    """The agent's attack with its weapon: Melee (Str) or Ranged (Agi) check (rulebook p. 82).

    ``weapon_attack(build).check`` -> ``CheckBonus(strength, melee grade)`` for a sword.
    """
    weapon = build.weapon
    if weapon.proficiency not in build.class_rules.proficiencies:
        raise ValueError(
            f"{build.class_rules.name} lacks proficiency {weapon.proficiency!r} for "
            f"{weapon.name!r}; expected one of {sorted(build.class_rules.proficiencies)}"
        )
    skill, attribute = ("melee", "strength") if weapon.kind == "melee" else ("ranged", "agility")
    strength_bonus = build.attributes["strength"] if weapon.kind in STRENGTH_DAMAGE_KINDS else 0
    damage = DamageComponent(weapon.dice, weapon.sides, strength_bonus, weapon.damage_type)
    check = CheckBonus(build.attributes[attribute], build.grades.get(skill, 0))
    return Attack(weapon.name, 1, check, (damage,), weapon.threat_range, weapon.multiplier)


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
    protection = build.protection
    if protection and protection.proficiency not in build.class_rules.proficiencies:
        raise ValueError(
            f"{build.class_rules.name} lacks proficiency {protection.proficiency!r} for "
            f"{protection.name!r} protection"
        )
    attributes = build.attributes
    armor = protection.defense if protection else 0
    return Being(
        name=build.name,
        side=Side.PARTY,
        defense=defense_base + attributes["agility"] + armor,  # rulebook p. 36
        max_hit_points=hit_points_at(build.class_rules, attributes["vigor"], build.nex, nex_levels),
        attacks=(weapon_attack(build),),
        initiative=CheckBonus(attributes["agility"], build.grades.get("initiative", 0)),
        fortitude=CheckBonus(attributes["vigor"], build.grades.get("fortitude", 0)),
        reflexes=CheckBonus(attributes["agility"], build.grades.get("reflexes", 0)),
        will=CheckBonus(attributes["presence"], build.grades.get("will", 0)),
        defenses=DamageDefenses(resistances=dict(protection.resistances) if protection else {}),
    )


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
    damage = tuple(
        replace(component, bonus=_chosen(overrides.damage_bonus, component.bonus))
        for component in attack.damage
    )
    return replace(attack, check=check, damage=damage)


def _chosen(override: int | None, computed: int) -> int:
    return computed if override is None else override
