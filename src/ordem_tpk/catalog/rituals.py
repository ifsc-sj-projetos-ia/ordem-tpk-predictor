"""The rituals part of configs/powers.yaml as DamageRitual specs (pure: no file I/O)."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from ordem_tpk.catalog.fields import (
    require_int,
    require_key,
    require_list,
    require_mapping,
    require_str,
)
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.powers import DamageRitual

SAVES = ("fortitude", "reflexes", "will")
SAVE_EFFECTS = ("half", "none")
# Both fit the simulator's single action per turn; a full action only rules out moving.
ACTIONS = ("standard", "full")
AREA_TARGETS = "all_in_area"


@dataclass(frozen=True)
class RitualRules:
    """Occultist rituals and the DC to resist them (rulebook p. 78, 119-132)."""

    rituals: tuple[DamageRitual, ...] = ()
    dc_base: int = 0
    dc_terms: tuple[str, ...] = ()


def parse_ritual_rules(powers: Mapping[str, Any]) -> RitualRules:
    """Rituals, checked against the circle each NEX unlocks and the PE cost of each circle,
    plus the ritual DC.

    ``parse_ritual_rules(yaml.safe_load(powers_text)).rituals[0].ritual_id == "electrocution"``
    """
    unlocks = {
        _int(step, "circle", "ritual_circle_by_nex"): _int(step, "from_nex", "ritual_circle_by_nex")
        for step in _mappings(powers, "ritual_circle_by_nex")
    }
    costs = require_mapping(require_key(powers, "ritual_cost_by_circle", "powers"), "costs")
    rituals = tuple(
        _checked(parse_ritual(entry), unlocks, costs) for entry in _mappings(powers, "rituals")
    )
    dc = require_mapping(require_key(powers, "ritual_dc", "powers"), "ritual_dc")
    terms = require_list(require_key(dc, "add", "ritual_dc"), "ritual_dc.add")
    return RitualRules(
        rituals=rituals,
        dc_base=_int(dc, "base", "ritual_dc"),
        dc_terms=tuple(require_str(term, "ritual_dc.add[]") for term in terms),
    )


def parse_ritual(fields: Mapping[str, Any]) -> DamageRitual:
    """One ritual row (rulebook p. 129-132).

    ``parse_ritual({"id": "flay", "circle": 2, ..., "save_effect": "half"}).half_on_save``
    """
    where = f"ritual {require_str(require_key(fields, 'id', 'ritual'), 'ritual.id')!r}"
    damage = require_mapping(require_key(fields, "damage", where), f"{where}.damage")
    targets = require_key(fields, "targets", where)
    if targets not in (1, AREA_TARGETS):
        raise ValueError(f"{where}.targets is {targets!r}; expected 1 or {AREA_TARGETS!r}")
    _require_choice(fields, "action", ACTIONS, where)
    return DamageRitual(
        ritual_id=fields["id"],
        circle=_int(fields, "circle", where),
        from_nex=_int(fields, "from_nex", where),
        cost=_int(fields, "cost", where),
        damage=DamageComponent(
            _int(damage, "dice", where),
            _int(damage, "sides", where),
            _int(damage, "bonus", where),
            require_str(require_key(fields, "damage_type", where), f"{where}.damage_type"),
        ),
        save=_require_choice(fields, "save", SAVES, where),
        times=_int(damage, "times", where),
        half_on_save=_require_choice(fields, "save_effect", SAVE_EFFECTS, where) == "half",
        area=targets == AREA_TARGETS,
        hits_allies=_flag(fields, "area_hits_allies", where),
        sustained=_flag(fields, "sustained", where),
    )


def _checked(
    ritual: DamageRitual, unlocks: Mapping[int, int], costs: Mapping[Any, Any]
) -> DamageRitual:
    expected = (unlocks.get(ritual.circle), costs.get(ritual.circle))
    if (ritual.from_nex, ritual.cost) != expected:
        raise ValueError(
            f"ritual {ritual.ritual_id!r} has from_nex {ritual.from_nex} and cost {ritual.cost}; "
            f"expected {expected} for circle {ritual.circle}"
        )
    return ritual


def _mappings(powers: Mapping[str, Any], key: str) -> list[Mapping[str, Any]]:
    entries = require_list(require_key(powers, key, "powers"), key)
    return [require_mapping(entry, f"{key}[]") for entry in entries]


def _int(fields: Mapping[str, Any], key: str, where: str) -> int:
    return require_int(require_key(fields, key, where), f"{where}.{key}")


def _flag(fields: Mapping[str, Any], key: str, where: str) -> bool:
    value = require_key(fields, key, where)
    if not isinstance(value, bool):
        raise ValueError(f"{where}.{key} must be true or false, got {value!r}")
    return value


def _require_choice(
    fields: Mapping[str, Any], key: str, choices: tuple[str, ...], where: str
) -> str:
    value = require_str(require_key(fields, key, where), f"{where}.{key}")
    if value not in choices:
        raise ValueError(f"{where}.{key} is {value!r}; expected one of {list(choices)}")
    return value
