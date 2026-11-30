"""Turn the ``class_powers:`` block of configs/powers.yaml into rules-domain powers (pure).

Effects reuse the trails parser, so a class power speaks the configs/trails.yaml vocabulary.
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
from ordem_tpk.catalog.trails import CLASS_NAMES, parse_effect, text_list
from ordem_tpk.rules.trails import ClassPower

REQUIREMENT_KEYS = frozenset({"nex", "attributes", "trained", "powers"})


@dataclass(frozen=True)
class ClassPowersSection:
    """Powers by class in the sampler's priority order, and the NEX of each pick; the
    default has none."""

    by_class: Mapping[str, tuple[ClassPower, ...]] = field(default_factory=dict)
    picks_at_nex: tuple[int, ...] = ()


def parse_class_powers(doc: object) -> ClassPowersSection:
    """The class powers block; a power may only require powers of its own class.

    ``parse_class_powers(powers["class_powers"]).by_class["combatant"][0].power_id``
    """
    block = require_mapping(doc, "class_powers")
    picks = require_list(require_key(block, "picks_at_nex", "class_powers"), "picks_at_nex")
    by_class = {
        name: _class(name, entries) for name, entries in block.items() if name != "picks_at_nex"
    }
    unknown = sorted(set(by_class) - CLASS_NAMES)
    if unknown:
        raise ValueError(f"class_powers has classes {unknown}; expected only {sorted(CLASS_NAMES)}")
    return ClassPowersSection(by_class, tuple(require_int(n, "picks_at_nex[]") for n in picks))


def _class(class_name: str, entries: object) -> tuple[ClassPower, ...]:
    where = f"class_powers.{class_name}"
    powers = tuple(
        _power(require_mapping(entry, f"{where}[]"), where)
        for entry in require_list(entries, where)
    )
    ids = {power.power_id for power in powers}
    missing = sorted({needed for power in powers for needed in power.requires} - ids)
    if missing:
        raise ValueError(f"{where} requires powers {missing}; expected ids from {sorted(ids)}")
    return powers


def _power(fields: Mapping[str, Any], class_where: str) -> ClassPower:
    power_id = require_str(require_key(fields, "id", class_where), f"{class_where}[].id")
    where = f"{class_where}.{power_id}"
    needs = require_mapping(fields.get("requires", {}), f"{where}.requires")
    extra = sorted(set(needs) - REQUIREMENT_KEYS)
    if extra:
        raise ValueError(
            f"{where}.requires has {extra}; expected some of {sorted(REQUIREMENT_KEYS)}"
        )
    from_nex = require_int(needs.get("nex", 0), f"{where}.requires.nex")
    effects = require_list(require_key(fields, "effects", where), f"{where}.effects")
    attributes = require_mapping(needs.get("attributes", {}), f"{where}.requires.attributes")
    return ClassPower(
        power_id,
        tuple(
            parse_effect(require_mapping(e, f"{where}.effects[]"), from_nex, where) for e in effects
        ),
        from_nex,
        {
            name: require_int(low, f"{where}.requires.attributes.{name}")
            for name, low in attributes.items()
        },
        text_list(needs.get("trained", []), f"{where}.requires.trained"),
        text_list(needs.get("powers", []), f"{where}.requires.powers"),
    )
