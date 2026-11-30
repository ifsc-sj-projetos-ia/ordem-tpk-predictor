"""Turn already-parsed config documents into rules-domain specs (pure: no file I/O)."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from functools import partial
from typing import Any

from ordem_tpk.catalog.care import parse_care_rules, parse_disturbing_presence
from ordem_tpk.catalog.class_powers import ClassPowersSection, parse_class_powers
from ordem_tpk.catalog.curses import CursesSection, parse_curses
from ordem_tpk.catalog.fields import (
    require_int,
    require_int_pair,
    require_key,
    require_list,
    require_mapping,
    require_number,
    require_str,
)
from ordem_tpk.catalog.generic import GENERIC_ID_PREFIX
from ordem_tpk.catalog.model import Catalog
from ordem_tpk.catalog.powers import PowersSection, parse_powers, with_powers
from ordem_tpk.catalog.reactions import parse_reaction_rules
from ordem_tpk.catalog.trails import parse_trails
from ordem_tpk.rules.agents import ClassRules, ProtectionSpec, WeaponSpec
from ordem_tpk.rules.being import Attack, CheckBonus
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from ordem_tpk.rules.powers import AttackBoost, ClassPowers
from ordem_tpk.rules.threats import ThreatSpec

# Shields need heavy protection proficiency even though their category is 1 (rulebook p. 62).
PROTECTION_PROFICIENCY = {
    "light": "light_protection",
    "heavy": "heavy_protection",
    "shield": "heavy_protection",
}

# Stat blocks print an attribute of 0 as "-2O" (2d20 keep the lowest, rulebook p. 14): every
# printed -2O sits beside a 0 in the same block's attribute line, e.g. Fortitude/Vontade -2O
# with VIG 0 / PRE 0 (p. 268), Vontade -2O with PRE 0 (p. 257), a swarm's Fortitude -2O with
# VIG 0. So -2 dice parse as attribute 0; any other negative count is rejected.
PRINTED_ZERO_ATTRIBUTE_DICE = -2

# A stat block attack without a kind is melee, the usual case (configs/generic_threats.yaml).
ATTACK_KINDS = ("melee", "ranged")

# A class's trained_skills entry naming a choice (melee_or_ranged): the sheet picks the skill.
SKILL_CHOICE = "_or_"

# No threat range listed = 20; no multiplier listed = x2 (rulebook p. 82).
DEFAULT_CRITICAL = {"threat_range": 20, "multiplier": 2}


@dataclass(frozen=True)
class RulesSection:
    """The part of the Catalog that comes from configs/rules.yaml."""

    nex_levels: tuple[int, ...]
    classes: Mapping[str, ClassRules]
    weapons: Mapping[str, WeaponSpec]
    protections: Mapping[str, ProtectionSpec]
    encounter_balance: Mapping[str, float]
    defense_base: int


def parse_rules(doc: object) -> RulesSection:
    """Read the rules document into class, weapon and protection specs.

    ``parse_rules(yaml.safe_load(rules_text)).weapons["sword"].proficiency == "tactical_weapons"``
    """
    rules = require_mapping(doc, "rules")
    nex_levels = require_list(require_key(rules, "nex_levels", "rules"), "nex_levels")
    defense = require_mapping(require_key(rules, "defense", "rules"), "defense")
    # Only the classes' trained_skills read it; a rules document without either stays valid.
    grades = require_mapping(rules.get("skill_grades", {"trained": 0}), "skill_grades")
    trained = require_int(require_key(grades, "trained", "skill_grades"), "skill_grades.trained")
    return RulesSection(
        nex_levels=tuple(require_int(level, "nex_levels[]") for level in nex_levels),
        classes=_parse_section(rules, "classes", partial(parse_class, trained_bonus=trained)),
        weapons=_skip_none(_parse_section(rules, "weapons", parse_weapon)),
        protections=_parse_section(rules, "protections", parse_protection),
        encounter_balance=_parse_section(rules, "encounter_balance", _parse_ratio),
        defense_base=require_int(require_key(defense, "base", "defense"), "defense.base"),
    )


def _parse_section[T](
    rules: Mapping[str, Any], key: str, parse: Callable[[str, object], T]
) -> dict[str, T]:
    section = require_mapping(require_key(rules, key, "rules"), key)
    return {name: parse(name, entry) for name, entry in section.items()}


def _skip_none[T](specs: Mapping[str, T | None]) -> dict[str, T]:
    return {name: spec for name, spec in specs.items() if spec is not None}


def _parse_ratio(name: str, value: object) -> float:
    return require_number(value, f"encounter_balance.{name}")


def parse_class(name: str, entry: object, trained_bonus: int = 0) -> ClassRules:
    """One class's HP and SAN progression, proficiencies and the skills it always trains, at
    ``trained_bonus`` (rulebook p. 25, 29, 33); ``sanity`` and ``trained_skills`` may be absent.

    ``parse_class("occultist", {"hit_points": {"initial": 12, "per_level": 2},
    "proficiencies": ["simple_weapons"]})``
    """
    where = f"classes.{name}"
    fields = require_mapping(entry, where)
    hit_points = require_mapping(require_key(fields, "hit_points", where), f"{where}.hit_points")
    effort = require_mapping(require_key(fields, "effort_points", where), f"{where}.effort_points")
    proficiencies = require_list(require_key(fields, "proficiencies", where), where)
    sanity = require_mapping(fields.get("sanity", {}), f"{where}.sanity")
    return ClassRules(
        name=name,
        hit_points_initial=require_int(
            require_key(hit_points, "initial", where), f"{where}.hit_points.initial"
        ),
        hit_points_per_level=require_int(
            require_key(hit_points, "per_level", where), f"{where}.hit_points.per_level"
        ),
        proficiencies=frozenset(
            require_str(item, f"{where}.proficiencies[]") for item in proficiencies
        ),
        powers=ClassPowers(
            effort_initial=_threat_int(effort, "initial", f"{where}.effort_points"),
            effort_per_level=_threat_int(effort, "per_level", f"{where}.effort_points"),
            special_attack=_parse_special_attack(fields, where),
        ),
        sanity_initial=_threat_int(sanity, "initial", f"{where}.sanity") if sanity else 0,
        sanity_per_level=_threat_int(sanity, "per_level", f"{where}.sanity") if sanity else 0,
        trained_grades={
            require_str(skill, f"{where}.trained_skills[]"): trained_bonus
            for skill in require_list(fields.get("trained_skills", []), f"{where}.trained_skills")
            if SKILL_CHOICE not in skill
        },
    )


def _parse_special_attack(fields: Mapping[str, Any], where: str) -> tuple[AttackBoost, ...]:
    steps = require_list(fields.get("special_attack", []), f"{where}.special_attack")
    return tuple(
        AttackBoost(
            from_nex=_threat_int(step, "from_nex", f"{where}.special_attack[]"),
            cost=_threat_int(step, "cost", f"{where}.special_attack[]"),
            bonus=_threat_int(step, "bonus", f"{where}.special_attack[]"),
        )
        for step in (require_mapping(item, f"{where}.special_attack[]") for item in steps)
    )


def parse_weapon(name: str, entry: object) -> WeaponSpec | None:
    """One weapons-table row, or None for an entry without category such as unarmed.

    ``parse_weapon("knife", {"category": 0, "damage": [1, 4], "critical": [19, 2],
    "kind": "melee", "type": "slashing"}).threat_range == 19``; a firing weapon may add
    ``"ammo_category": 1`` for the ammunition item it needs (rulebook p. 56-57).
    """
    where = f"weapons.{name}"
    fields = require_mapping(entry, where)
    category = require_key(fields, "category", where)
    if category is None:
        return None
    dice, sides = require_int_pair(require_key(fields, "damage", where), f"{where}.damage")
    threat_range, multiplier = require_int_pair(
        require_key(fields, "critical", where), f"{where}.critical"
    )
    # Heavy weapons need their own proficiency (Armamento Pesado, rulebook p. 25, 54).
    tactical, heavy = (fields.get(flag, False) is True for flag in ("tactical", "heavy"))
    proficiency = "heavy_weapons" if heavy else "tactical_weapons" if tactical else "simple_weapons"
    return WeaponSpec(
        name=name,
        dice=dice,
        sides=sides,
        threat_range=threat_range,
        multiplier=multiplier,
        kind=require_str(require_key(fields, "kind", where), f"{where}.kind"),
        damage_type=require_str(require_key(fields, "type", where), f"{where}.type"),
        proficiency=proficiency,
        category=require_int(category, f"{where}.category"),
        ammo_category=_optional_int(fields, "ammo_category", where),
        ammo=_optional_str(fields, "ammo", where),
    )


def _optional_str(fields: Mapping[str, Any], key: str, where: str) -> str | None:
    value = fields.get(key)
    return None if value is None else require_str(value, f"{where}.{key}")


def _optional_int(fields: Mapping[str, Any], key: str, where: str) -> int | None:
    value = fields.get(key)
    return None if value is None else require_int(value, f"{where}.{key}")


def parse_protection(name: str, entry: object) -> ProtectionSpec:
    """One protections-table row (rulebook p. 62).

    ``parse_protection("heavy", {"defense": 10, "category": 2, "resistance": {"ballistic": 2}})``
    """
    where = f"protections.{name}"
    if name not in PROTECTION_PROFICIENCY:
        raise ValueError(
            f"unknown protection {name!r}; expected one of {sorted(PROTECTION_PROFICIENCY)}"
        )
    fields = require_mapping(entry, where)
    resistances = require_mapping(fields.get("resistance", {}), f"{where}.resistance")
    return ProtectionSpec(
        name=name,
        defense=require_int(require_key(fields, "defense", where), f"{where}.defense"),
        proficiency=PROTECTION_PROFICIENCY[name],
        resistances=_parse_resistances(resistances, f"{where}.resistance"),
        category=require_int(require_key(fields, "category", where), f"{where}.category"),
    )


def _parse_resistances(resistances: Mapping[str, Any], where: str) -> dict[str, int]:
    return {kind: require_int(amount, f"{where}.{kind}") for kind, amount in resistances.items()}


def parse_threats(doc: object) -> dict[str, ThreatSpec]:
    """Every stat block of a creatures document, keyed by id.

    Threats without attacks are kept (with ``attacks=()``) so the catalog stays complete;
    ``build_catalog`` rejects them unless they are excluded from sampling (docs/adr/0003).

    ``parse_threats(yaml.safe_load(text))["generic_vd_20"].challenge_value == 20``
    """
    creatures = require_list(
        require_key(require_mapping(doc, "threats"), "creatures", "threats"), "creatures"
    )
    threats: dict[str, ThreatSpec] = {}
    for index, entry in enumerate(creatures):
        spec = parse_threat(entry, f"creatures[{index}]")
        if spec.threat_id in threats:
            raise ValueError(f"duplicate threat id {spec.threat_id!r}; expected unique ids")
        threats[spec.threat_id] = spec
    return threats


def parse_threat(entry: object, where: str) -> ThreatSpec:
    """One creature stat block, reduced to what the simulator models.

    ``parse_threat(creature_entry, "creatures[0]").fortitude``
    """
    fields = require_mapping(entry, where)
    threat_id = require_str(require_key(fields, "id", where), f"{where}.id")
    where = f"threat {threat_id!r}"
    attacks = require_list(require_key(fields, "attacks", where), f"{where}.attacks")
    challenge_value = _threat_int(fields, "challenge_value", where)
    return ThreatSpec(
        threat_id=threat_id,
        challenge_value=challenge_value,
        defense=_threat_int(fields, "defense", where),
        hit_points=_threat_int(fields, "hit_points", where),
        initiative=parse_check(require_key(fields, "initiative", where), f"{where}.initiative"),
        fortitude=_parse_save(fields, "fortitude", where),
        attacks=tuple(
            parse_attack(attack, f"{where}.attacks[{i}]") for i, attack in enumerate(attacks)
        ),
        defenses=parse_damage_defenses(fields, where),
        reflexes=_parse_save(fields, "reflexes", where),
        will=_parse_save(fields, "will", where),
        element=_optional_str(fields, "element", where),
        disturbing_presence=parse_disturbing_presence(fields, where, challenge_value),
    )


def _threat_int(fields: Mapping[str, Any], key: str, where: str) -> int:
    return require_int(require_key(fields, key, where), f"{where}.{key}")


def parse_check(value: object, where: str) -> CheckBonus:
    """A ``{dice, bonus}`` test as a CheckBonus, with printed -2O read as attribute 0.

    ``parse_check({"dice": -2, "bonus": 0}, "will") == CheckBonus(0, 0)``
    """
    fields = require_mapping(value, where)
    return CheckBonus(
        _parse_test_dice(require_key(fields, "dice", where), f"{where}.dice"),
        require_int(require_key(fields, "bonus", where), f"{where}.bonus"),
    )


def _parse_test_dice(value: object, where: str) -> int:
    dice = require_int(value, where)
    if dice == PRINTED_ZERO_ATTRIBUTE_DICE:
        return 0
    if dice < 0:
        raise ValueError(
            f"{where} must be an int >= 0 or the printed {PRINTED_ZERO_ATTRIBUTE_DICE} "
            f"(attribute 0, rulebook p. 14), got {dice!r}"
        )
    return dice


# Each save's attribute, tested untrained when a stat block prints no saves (rulebook p. 15).
SAVE_ATTRIBUTES = {"fortitude": "vigor", "reflexes": "agility", "will": "presence"}


def _parse_save(fields: Mapping[str, Any], save: str, where: str) -> CheckBonus:
    if "saves" not in fields:
        attributes = require_mapping(
            require_key(fields, "attributes", where), f"{where}.attributes"
        )
        attribute = SAVE_ATTRIBUTES[save]
        value = require_int(
            require_key(attributes, attribute, where), f"{where}.attributes.{attribute}"
        )
        return CheckBonus(value, 0)
    saves = require_mapping(fields["saves"], f"{where}.saves")
    return parse_check(require_key(saves, save, where), f"{where}.saves.{save}")


def parse_attack(value: object, where: str) -> Attack:
    """One attack option of the stat block (docs/adr/0002).

    ``parse_attack({"name": "claws", "count": 2, "test": {"dice": 2, "bonus": 5},
    "damage": [{"dice": 1, "sides": 6, "bonus": 3, "type": "slashing"}]}, "claws").count == 2``
    """
    fields = require_mapping(value, where)
    damage = require_list(require_key(fields, "damage", where), f"{where}.damage")
    critical = require_mapping(fields.get("critical", DEFAULT_CRITICAL), f"{where}.critical")
    return Attack(
        name=require_str(require_key(fields, "name", where), f"{where}.name"),
        count=require_int(require_key(fields, "count", where), f"{where}.count"),
        check=parse_check(require_key(fields, "test", where), f"{where}.test"),
        damage=tuple(parse_damage(part, f"{where}.damage[{i}]") for i, part in enumerate(damage)),
        threat_range=_threat_int(critical, "threat_range", f"{where}.critical"),
        multiplier=_threat_int(critical, "multiplier", f"{where}.critical"),
        melee=_parse_attack_kind(fields, where) == "melee",
    )


def _parse_attack_kind(fields: Mapping[str, Any], where: str) -> str:
    kind = require_str(fields.get("kind", "melee"), f"{where}.kind")
    if kind not in ATTACK_KINDS:
        raise ValueError(f"{where}.kind must be one of {list(ATTACK_KINDS)}, got {kind!r}")
    return kind


def parse_damage(value: object, where: str) -> DamageComponent:
    """One ``{dice, sides, bonus, type}`` damage term.

    ``parse_damage({"dice": 1, "sides": 6, "bonus": 3, "type": "impact"}, "bite").average == 6.5``
    """
    fields = require_mapping(value, where)
    return DamageComponent(
        dice=_threat_int(fields, "dice", where),
        sides=_threat_int(fields, "sides", where),
        bonus=_threat_int(fields, "bonus", where),
        damage_type=require_str(require_key(fields, "type", where), f"{where}.type"),
    )


def parse_damage_defenses(fields: Mapping[str, Any], where: str) -> DamageDefenses:
    """Resistances, vulnerabilities and immunities of a stat block (all optional).

    ``parse_damage_defenses({"resistances": {"blood": 10}}, "zombie").resistances["blood"]``
    """
    resistances = require_mapping(fields.get("resistances", {}), f"{where}.resistances")
    return DamageDefenses(
        resistances=_parse_resistances(resistances, f"{where}.resistances"),
        vulnerabilities=_parse_type_set(fields, "vulnerabilities", where),
        immunities=_parse_type_set(fields, "immunities", where),
        aimed_ignores=_parse_type_set(fields, "aimed_shot_ignores_immunities", where),
    )


def _parse_type_set(fields: Mapping[str, Any], key: str, where: str) -> frozenset[str]:
    types = require_list(fields.get(key, []), f"{where}.{key}")
    return frozenset(require_str(kind, f"{where}.{key}[]") for kind in types)


def parse_excluded_threats(doc: object) -> frozenset[str]:
    """Ids under ``excluded_threats`` in configs/encounters.yaml (docs/adr/0003).

    ``"bee_swarm" in parse_excluded_threats(yaml.safe_load(encounters_text))``
    """
    encounters = require_mapping(doc, "encounters")
    excluded = require_mapping(
        require_key(encounters, "excluded_threats", "encounters"), "excluded_threats"
    )
    return frozenset(require_str(threat_id, "excluded_threats key") for threat_id in excluded)


def parse_approximated_threats(doc: object) -> dict[str, str]:
    """Id -> reason under the optional ``approximated_threats`` of configs/encounters.yaml
    (docs/adr/0011).

    ``"kerberos" in parse_approximated_threats(yaml.safe_load(encounters_text))``
    """
    encounters = require_mapping(doc, "encounters")
    key = "approximated_threats"
    listed = require_mapping(encounters.get(key, {}), key)
    return {
        require_str(threat_id, f"{key} key"): require_str(reason, f"{key}.{threat_id}")
        for threat_id, reason in listed.items()
    }


def _require_known_ids(threats: Mapping[str, ThreatSpec], key: str, ids: frozenset[str]) -> None:
    # A typo in excluded_threats would silently put an unfit threat back into sampling. The
    # generic catalog legitimately lacks the real ids the shared encounters config lists.
    if all(threat_id.startswith(GENERIC_ID_PREFIX) for threat_id in threats):
        return
    unknown = sorted(ids - threats.keys())
    if unknown:
        raise ValueError(
            f"{key} {unknown} match no threat in the threats file; expected ids "
            f"from {sorted(threats)}"
        )


def build_catalog(  # noqa: PLR0913 - one parsed document per config file
    rules_doc: object,
    threats_doc: object,
    encounters_doc: object,
    powers_doc: object = None,
    trails_doc: object = None,
    *,
    sanity_doc: object = None,
) -> Catalog:
    """The full Catalog from the parsed config documents; ``powers_doc`` (configs/powers.yaml)
    is optional and, when None, leaves agents without powers or item modifications;
    ``trails_doc`` (configs/trails.yaml) likewise leaves them without trails, and
    ``sanity_doc`` (configs/sanity.yaml) leaves combat without SAN and healing.

    Raises ValueError when a threat without attacks could be sampled, since combat needs at
    least one attack option per threat, and when an excluded id names no threat in the file.

    ``build_catalog(rules_doc, threats_doc, encounters_doc).sampleable_threats``
    """
    rules = parse_rules(rules_doc)
    rules_mapping = require_mapping(rules_doc, "rules")
    powers = PowersSection() if powers_doc is None else parse_powers(powers_doc)
    curses = _curses(powers_doc)
    class_powers = _class_powers(powers_doc)
    threats = parse_threats(threats_doc)
    excluded = parse_excluded_threats(encounters_doc)
    _require_known_ids(threats, "excluded_threats", excluded)
    approximated = parse_approximated_threats(encounters_doc)
    _require_known_ids(threats, "approximated_threats", frozenset(approximated))
    unarmed = sorted(
        tid for tid, spec in threats.items() if not spec.attacks and tid not in excluded
    )
    if unarmed:
        raise ValueError(
            f"threats {unarmed} have no attacks; expected each listed in excluded_threats"
        )
    return Catalog(
        nex_levels=rules.nex_levels,
        classes={name: with_powers(rules, powers) for name, rules in rules.classes.items()},
        weapons=rules.weapons,
        protections=rules.protections,
        threats=threats,
        excluded_threats=excluded,
        encounter_balance=rules.encounter_balance,
        defense_base=rules.defense_base,
        approximated_threats=approximated,
        weapon_modifications={**powers.weapon_modifications, **curses.weapon},
        protection_modifications={**powers.protection_modifications, **curses.protection},
        reaction_rules=parse_reaction_rules(rules_mapping),
        trails={} if trails_doc is None else parse_trails(trails_doc),
        accessory_curses=curses.accessory,
        curse_rules=curses.rules,
        class_powers=class_powers.by_class,
        class_power_picks=class_powers.picks_at_nex,
        care_rules=None if sanity_doc is None else parse_care_rules(rules_mapping, sanity_doc),
    )


def _class_powers(powers_doc: object) -> ClassPowersSection:
    # Optional too: a powers file without class_powers leaves agents without them.
    if powers_doc is None or "class_powers" not in require_mapping(powers_doc, "powers"):
        return ClassPowersSection()
    return parse_class_powers(require_mapping(powers_doc, "powers")["class_powers"])


def _curses(powers_doc: object) -> CursesSection:
    # The curses block is optional, like the powers file itself (rulebook p. 144-147).
    if powers_doc is None or "curses" not in require_mapping(powers_doc, "powers"):
        return CursesSection()
    return parse_curses(require_mapping(powers_doc, "powers")["curses"])
