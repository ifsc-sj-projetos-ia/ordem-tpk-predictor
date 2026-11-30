"""Turn the parsed configs/powers.yaml into rules-domain specs (pure: no file I/O)."""

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field, replace
from typing import Any

from ordem_tpk.catalog.fields import (
    require_int,
    require_key,
    require_list,
    require_mapping,
    require_str,
)
from ordem_tpk.catalog.rituals import RitualRules, parse_ritual_rules
from ordem_tpk.rules.agents import (
    MODIFICATION_TARGETS,
    ClassRules,
    ProtectionModification,
    WeaponModification,
)

PROTECTION_NAMES = frozenset({"light", "heavy", "shield"})
# Only the occultist casts rituals in the simulator (docs/adr/0008).
RITUAL_CASTER = "occultist"
# Proteção Pesada is a combatant power (rulebook p. 25).
HEAVY_PROTECTION_CLASS = "combatant"
HEAVY_PROTECTION = "heavy_protection"


@dataclass(frozen=True)
class PowersSection:
    """The part of the Catalog that comes from configs/powers.yaml (docs/adr/0008); the
    default is a catalog without that file."""

    weapon_modifications: Mapping[str, WeaponModification] = field(default_factory=dict)
    protection_modifications: Mapping[str, ProtectionModification] = field(default_factory=dict)
    # (from_nex, PE limit per turn) in ascending NEX (rulebook p. 23).
    effort_limits: tuple[tuple[int, int], ...] = ()
    rituals: RitualRules = field(default_factory=RitualRules)
    # NEX from which the combatant may take the heavy protection power (rulebook p. 25).
    heavy_protection_from_nex: int | None = None


def with_powers(class_rules: ClassRules, powers: PowersSection) -> ClassRules:
    """``class_rules`` with its powers.yaml numbers: the PE limit for every class, the damage
    rituals and their DC for the occultist (docs/adr/0008).

    ``with_powers(combatant, parse_powers(doc)).powers.effort_limits[0] == (5, 1)``
    """
    class_powers = replace(class_rules.powers, effort_limits=powers.effort_limits)
    if class_rules.name == HEAVY_PROTECTION_CLASS and powers.heavy_protection_from_nex:
        unlocks = {HEAVY_PROTECTION: powers.heavy_protection_from_nex}
        class_powers = replace(class_powers, proficiency_unlocks=unlocks)
    if class_rules.name == RITUAL_CASTER:
        rituals = powers.rituals
        class_powers = replace(
            class_powers,
            rituals=rituals.rituals,
            buff_rituals=rituals.buff_rituals,
            hex_rituals=rituals.hex_rituals,
            healing_rituals=rituals.healing_rituals,
            ritual_dc_base=rituals.dc_base,
            ritual_dc_terms=rituals.dc_terms,
        )
    return replace(class_rules, powers=class_powers)


def parse_powers(doc: object) -> PowersSection:
    """Read the powers document; ``protection_modifications`` may be absent.

    ``expert`` (Perito) is not read: the book bars it from attack tests (p. 28) and agents
    roll no saves against threats here, so it would change nothing in combat (ADR 0008).

    ``parse_powers(yaml.safe_load(powers_text)).weapon_modifications["accurate"].attack_bonus``
    """
    powers = require_mapping(doc, "powers")
    return PowersSection(
        weapon_modifications=_by_id(
            require_key(powers, "weapon_modifications", "powers"), parse_weapon_modification
        ),
        protection_modifications=_by_id(
            powers.get("protection_modifications", []), parse_protection_modification
        ),
        effort_limits=_effort_limits(require_key(powers, "effort_limit_per_turn", "powers")),
        rituals=parse_ritual_rules(powers),
        heavy_protection_from_nex=_int(
            require_mapping(require_key(powers, "heavy_protection", "powers"), "heavy_protection"),
            "combatant_from_nex",
            "heavy_protection",
        ),
    )


def _effort_limits(entries: object) -> tuple[tuple[int, int], ...]:
    where = "effort_limit_per_turn"
    steps = [require_mapping(entry, f"{where}[]") for entry in require_list(entries, where)]
    limits = tuple((_int(step, "from_nex", where), _int(step, "limit", where)) for step in steps)
    if list(limits) != sorted(limits):
        raise ValueError(f"{where} must ascend by from_nex; got {list(limits)}")
    return limits


def _by_id[T](entries: object, parse: Callable[[Mapping[str, Any], str], T]) -> dict[str, T]:
    parsed = {}
    for index, entry in enumerate(require_list(entries, "modifications")):
        fields = require_mapping(entry, f"modifications[{index}]")
        mod_id = require_str(require_key(fields, "id", "modification"), "modification.id")
        parsed[mod_id] = parse(fields, f"modification {mod_id!r}")
    return parsed


def parse_weapon_modification(fields: Mapping[str, Any], where: str) -> WeaponModification:
    """One weapon modification row (rulebook p. 60-61).

    ``parse_weapon_modification({"id": "cruel", "damage_bonus": 2, "applies_to": ["melee"],
    "category_increase": 1, ...}, "cruel").damage_bonus == 2``
    """
    extra = fields.get("extra_damage")
    if extra is not None:
        extra_fields = require_mapping(extra, f"{where}.extra_damage")
        extra = (_int(extra_fields, "dice", where), _int(extra_fields, "sides", where))
    return WeaponModification(
        mod_id=require_str(fields["id"], f"{where}.id"),
        applies_to=modification_targets(fields, where, MODIFICATION_TARGETS),
        category_increase=_int(fields, "category_increase", where),
        attack_bonus=_int(fields, "attack_bonus", where),
        damage_bonus=_int(fields, "damage_bonus", where),
        threat_range_bonus=_int(fields, "threat_range_bonus", where),
        multiplier_bonus=_int(fields, "multiplier_bonus", where),
        extra_weapon_dice=_int(fields, "extra_weapon_dice", where),
        extra_damage=extra,
    )


def parse_protection_modification(fields: Mapping[str, Any], where: str) -> ProtectionModification:
    """One protection modification row (rulebook p. 62).

    ``parse_protection_modification({"id": "reinforced", "defense_bonus": 2, ...},
    "reinforced").defense_bonus == 2``
    """
    return ProtectionModification(
        mod_id=require_str(fields["id"], f"{where}.id"),
        applies_to=modification_targets(fields, where, PROTECTION_NAMES),
        category_increase=_int(fields, "category_increase", where),
        defense_bonus=_int(fields, "defense_bonus", where),
        resistance_bonus=_int(fields, "resistance_bonus", where),
    )


def _int(fields: Mapping[str, Any], key: str, where: str) -> int:
    return require_int(require_key(fields, key, where), f"{where}.{key}")


def modification_targets(
    fields: Mapping[str, Any], where: str, known: Collection[str]
) -> frozenset[str]:
    """The non-empty ``applies_to`` of a modification or curse row, each name in ``known``.

    ``modification_targets({"applies_to": ["melee"]}, "cruel", {"melee"}) == {"melee"}``
    """
    targets = require_list(require_key(fields, "applies_to", where), f"{where}.applies_to")
    names = frozenset(require_str(target, f"{where}.applies_to[]") for target in targets)
    unknown = sorted(names - set(known))
    if unknown or not names:
        raise ValueError(
            f"{where}.applies_to has {sorted(names)}; expected a non-empty subset of "
            f"{sorted(known)}"
        )
    return names
