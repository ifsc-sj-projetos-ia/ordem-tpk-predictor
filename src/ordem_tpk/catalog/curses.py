"""Turn the ``curses:`` block of configs/powers.yaml into rules-domain curses (pure).

Weapon and protection curses become modifications with an element (rulebook p. 144: curses
work like modifications); accessory curses get their own type (rules.curses).
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from ordem_tpk.catalog.fields import (
    require_int,
    require_key,
    require_list,
    require_mapping,
    require_str,
)
from ordem_tpk.catalog.powers import PROTECTION_NAMES, modification_targets
from ordem_tpk.catalog.trails import parse_effect
from ordem_tpk.rules.agents import MODIFICATION_TARGETS, ProtectionModification, WeaponModification
from ordem_tpk.rules.curses import AccessoryCurse, CurseRules

ELEMENTS = frozenset({"blood", "death", "knowledge", "energy", "fear"})


@dataclass(frozen=True)
class CursesSection:
    """Every curse by id plus the rules shared by all of them; the default has none."""

    weapon: Mapping[str, WeaponModification] = field(default_factory=dict)
    protection: Mapping[str, ProtectionModification] = field(default_factory=dict)
    accessory: Mapping[str, AccessoryCurse] = field(default_factory=dict)
    rules: CurseRules = field(default_factory=CurseRules)


@dataclass(frozen=True)
class _Costs:
    increase: int
    surcharge: int


def parse_curses(doc: object) -> CursesSection:
    """The curses block; every row needs an id and a known element.

    ``parse_curses(powers["curses"]).weapon["energetic"].element == "energy"``
    """
    block = require_mapping(doc, "curses")
    increase = _int(block, "category_increase", "curses")
    costs = _Costs(increase, _int(block, "first_category_increase", "curses") - increase)
    rules = CurseRules(
        from_nex=_int(block, "from_nex", "curses"),
        accessory_category=_int(block, "accessory_category", "curses"),
        oppresses=_oppresses(require_key(block, "oppresses", "curses")),
    )
    return CursesSection(
        weapon=_rows(block, "weapon", lambda row, where: _weapon_curse(row, where, costs)),
        protection=_rows(block, "protection", lambda r, w: _protection_curse(r, w, costs)),
        accessory=_rows(block, "accessory", lambda r, w: _accessory_curse(r, w, costs)),
        rules=rules,
    )


def _rows[T](block: Mapping[str, Any], key: str, parse: Any) -> dict[str, T]:
    parsed: dict[str, T] = {}
    for entry in require_list(block.get(key, []), f"curses.{key}"):
        row = require_mapping(entry, f"curses.{key}[]")
        curse_id = require_str(require_key(row, "id", f"curses.{key}[]"), f"curses.{key}[].id")
        parsed[curse_id] = parse(row, f"curses.{key}.{curse_id}")
    return parsed


def _weapon_curse(row: Mapping[str, Any], where: str, costs: _Costs) -> WeaponModification:
    extra = require_mapping(row.get("extra_damage", {}), f"{where}.extra_damage")
    multiplies = _flag(extra.get("multiplies", False), f"{where}.extra_damage.multiplies")
    return WeaponModification(
        mod_id=require_str(row["id"], f"{where}.id"),
        applies_to=modification_targets(row, where, MODIFICATION_TARGETS),
        category_increase=costs.increase,
        curse_surcharge=costs.surcharge,
        element=_element(row, where),
        threat_range_multiplier=require_int(
            row.get("threat_range_multiplier", 1), f"{where}.threat_range_multiplier"
        ),
        extra_damage=(_int(extra, "dice", where), _int(extra, "sides", where)) if extra else None,
        extra_damage_type=require_str(extra["type"], f"{where}.extra_damage.type")
        if extra
        else None,
        extra_damage_multiplies=multiplies,
        sampled=_flag(row.get("sampled", True), f"{where}.sampled"),
        effects=tuple(
            parse_effect(require_mapping(effect, f"{where}.effects[]"), 0, f"{where}.effects")
            for effect in require_list(row.get("effects", []), f"{where}.effects")
        ),
    )


def _protection_curse(row: Mapping[str, Any], where: str, costs: _Costs) -> ProtectionModification:
    general = require_mapping(row.get("general_resistance", {}), f"{where}.general_resistance")
    return ProtectionModification(
        mod_id=require_str(row["id"], f"{where}.id"),
        applies_to=modification_targets(row, where, PROTECTION_NAMES),
        category_increase=costs.increase,
        defense_bonus=require_int(row.get("defense_bonus", 0), f"{where}.defense_bonus"),
        element=_element(row, where),
        curse_surcharge=costs.surcharge,
        general_resistance={
            name: require_int(amount, f"{where}.general_resistance.{name}")
            for name, amount in general.items()
        },
    )


def _accessory_curse(row: Mapping[str, Any], where: str, costs: _Costs) -> AccessoryCurse:
    attributes = require_mapping(row.get("attributes", {}), f"{where}.attributes")
    numbers = {
        key: require_int(row.get(key, 0), f"{where}.{key}")
        for key in ("defense_bonus", "hit_points_bonus", "effort_bonus", "dc_bonus")
    }
    return AccessoryCurse(
        curse_id=require_str(row["id"], f"{where}.id"),
        element=_element(row, where),
        category_increase=costs.increase,
        curse_surcharge=costs.surcharge,
        attributes={
            name: require_int(bonus, f"{where}.attributes.{name}")
            for name, bonus in attributes.items()
        },
        **numbers,
    )


def _element(row: Mapping[str, Any], where: str) -> str:
    element = require_str(require_key(row, "element", where), f"{where}.element")
    if element not in ELEMENTS:
        raise ValueError(f"{where}.element is {element!r}; expected one of {sorted(ELEMENTS)}")
    return element


def _oppresses(value: object) -> dict[str, str]:
    pairs = require_mapping(value, "curses.oppresses")
    return {
        require_str(key, "curses.oppresses key"): require_str(item, f"curses.oppresses.{key}")
        for key, item in pairs.items()
    }


def _int(fields: Mapping[str, Any], key: str, where: str) -> int:
    return require_int(require_key(fields, key, where), f"{where}.{key}")


def _flag(value: object, where: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{where} must be true or false, got {value!r}")
    return value
