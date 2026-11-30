"""The rituals part of configs/powers.yaml as DamageRitual specs (pure: no file I/O)."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from typing import Any

from ordem_tpk.catalog.fields import (
    require_int,
    require_key,
    require_list,
    require_mapping,
    require_str,
)
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.powers import BuffRitual, DamageRitual, HealingRitual, Hex, HexRitual

SAVES = ("fortitude", "reflexes", "will", "none")
# partial = a passed save takes the row's pass_damage instead (Inexistir, p. 134).
SAVE_EFFECTS = ("half", "none", "partial")
ELEMENTS = ("blood", "death", "energy", "knowledge", "fear")
FORMS = ("discente", "verdadeiro")
# What a form row may change; everything else stays the base ritual's (p. 121).
FORM_OVERRIDES = frozenset(
    {"damage", "damage_type", "save", "save_effect", "pass_damage", "targets", "area_hits_allies"}
)
FORM_KEYS = FORM_OVERRIDES | {"form", "extra_cost", "requires_circle"}
# Both fit the simulator's single action per turn; a full action only rules out moving.
ACTIONS = ("standard", "full")
AREA_TARGETS = "all_in_area"
BUFF_TARGETS = ("self", "any")
BUFF_NUMBERS = (
    "attack_bonus",
    "damage_bonus",
    "threat_range_bonus",
    "attribute_bonus",
    "defense_bonus",
    "physical_resistance",
    "images",
)
BUFF_FLAGS = ("melee_only", "extra_melee_attack", "bars_casting")
# Row keys besides the effects; element and action document the row.
BUFF_KEYS = frozenset({"id", "form", "circle", "from_nex", "cost", "to", "element", "action"})
HEX_NUMBERS = ("attack_dice", "physical_save_dice", "defense")
HEX_KEYS = frozenset(
    {"id", "form", "circle", "from_nex", "cost", "element", "action", "save", "on_fail", "on_pass"}
)


@dataclass(frozen=True)
class RitualRules:
    """Occultist rituals and the DC to resist them (rulebook p. 78, 119-132)."""

    rituals: tuple[DamageRitual, ...] = ()
    buff_rituals: tuple[BuffRitual, ...] = ()
    hex_rituals: tuple[HexRitual, ...] = ()
    healing_rituals: tuple[HealingRitual, ...] = ()
    dc_base: int = 0
    dc_terms: tuple[str, ...] = ()


def parse_ritual_rules(powers: Mapping[str, Any]) -> RitualRules:
    """Rituals and their advanced forms, checked against the circle each NEX unlocks and the
    PE cost of each circle, with their element relation, plus the ritual DC.

    ``parse_ritual_rules(yaml.safe_load(powers_text)).rituals[0].ritual_id == "electrocution"``
    """
    unlocks = {
        _int(step, "circle", "ritual_circle_by_nex"): _int(step, "from_nex", "ritual_circle_by_nex")
        for step in _mappings(powers, "ritual_circle_by_nex")
    }
    costs = require_mapping(require_key(powers, "ritual_cost_by_circle", "powers"), "costs")
    elements = _element_relation(powers)
    rituals = tuple(
        replace(ritual, **elements(ritual.element))
        for entry in _mappings(powers, "rituals")
        for ritual in (_checked(parse_ritual(entry), unlocks, costs), *_forms(entry, unlocks))
    )
    dc = require_mapping(require_key(powers, "ritual_dc", "powers"), "ritual_dc")
    terms = require_list(require_key(dc, "add", "ritual_dc"), "ritual_dc.add")
    healing = tuple(
        _checked(parse_healing_ritual(require_mapping(entry, "healing_rituals[]")), unlocks, costs)
        for entry in require_list(powers.get("healing_rituals", []), "healing_rituals")
    )
    return RitualRules(
        rituals=rituals,
        buff_rituals=tuple(
            parse_buff_ritual(entry) for entry in _mappings(powers, "buff_rituals", optional=True)
        ),
        hex_rituals=tuple(
            _checked(replace(hex_ritual, **elements(hex_ritual.element)), unlocks, costs)
            for entry in _mappings(powers, "hex_rituals", optional=True)
            for hex_ritual in (parse_hex_ritual(entry),)
        ),
        healing_rituals=healing,
        dc_base=_int(dc, "base", "ritual_dc"),
        dc_terms=tuple(require_str(term, "ritual_dc.add[]") for term in terms),
    )


def parse_ritual(fields: Mapping[str, Any]) -> DamageRitual:
    """One ritual row, or a base row merged with one of its forms (rulebook p. 129-145).

    ``parse_ritual({"id": "flay", "circle": 2, ..., "save_effect": "half"}).half_on_save``
    """
    where = f"ritual {require_str(require_key(fields, 'id', 'ritual'), 'ritual.id')!r}"
    targets = require_key(fields, "targets", where)
    if targets not in (1, AREA_TARGETS):
        raise ValueError(f"{where}.targets is {targets!r}; expected 1 or {AREA_TARGETS!r}")
    _require_choice(fields, "action", ACTIONS, where)
    save_effect = _require_choice(fields, "save_effect", SAVE_EFFECTS, where)
    damage = require_mapping(require_key(fields, "damage", where), f"{where}.damage")
    return DamageRitual(
        ritual_id=fields["id"],
        circle=_int(fields, "circle", where),
        from_nex=_int(fields, "from_nex", where),
        cost=_int(fields, "cost", where),
        damage=_damage(fields, "damage", where),
        save=_require_choice(fields, "save", SAVES, where),
        times=_int(damage, "times", where),
        half_on_save=save_effect == "half",
        area=targets == AREA_TARGETS,
        hits_allies=_flag(fields, "area_hits_allies", where),
        sustained=_flag(fields, "sustained", where),
        form=fields.get("form", "basic"),
        pass_damage=_damage(fields, "pass_damage", where) if save_effect == "partial" else None,
        element=_require_choice(fields, "element", ELEMENTS, where),
    )


def parse_buff_ritual(fields: Mapping[str, Any]) -> BuffRitual:
    """One buff ritual row (rulebook p. 125, 136); absent numbers are 0, absent flags false.

    ``parse_buff_ritual({"id": "blood_armor", "to": "self", ..., "defense_bonus": 5}).to``
    """
    where = f"buff ritual {require_str(require_key(fields, 'id', 'buff ritual'), 'id')!r}"
    defaults = {key: False for key in BUFF_FLAGS} | {key: 0 for key in BUFF_NUMBERS}
    unknown = sorted(set(fields) - set(defaults) - BUFF_KEYS)
    if unknown:
        raise ValueError(f"{where} has keys {unknown}; expected some of {sorted(defaults)}")
    effects = defaults | {key: fields[key] for key in defaults if key in fields}
    for key in BUFF_FLAGS:
        if not isinstance(effects[key], bool):
            raise ValueError(f"{where}.{key} must be true or false, got {effects[key]!r}")
    for key in BUFF_NUMBERS:
        require_int(effects[key], f"{where}.{key}")
    buff = BuffRitual(
        ritual_id=fields["id"],
        form=_require_choice(fields, "form", ("basic", *FORMS), where),
        circle=_int(fields, "circle", where),
        from_nex=_int(fields, "from_nex", where),
        cost=_int(fields, "cost", where),
        to=_require_choice(fields, "to", BUFF_TARGETS, where),
    )
    return replace(buff, **effects)


def parse_hex_ritual(fields: Mapping[str, Any]) -> HexRitual:
    """One hex ritual row (rulebook p. 129, 132): what a failed and a passed save leave on
    the target; absent numbers are 0, an absent ``on_pass`` leaves nothing.

    ``parse_hex_ritual({"id": "wither", ..., "on_fail": {"defense": -2}}).on_fail.defense``
    """
    where = f"hex ritual {require_str(require_key(fields, 'id', 'hex ritual'), 'id')!r}"
    unknown = sorted(set(fields) - HEX_KEYS)
    if unknown:
        raise ValueError(f"{where} has keys {unknown}; expected some of {sorted(HEX_KEYS)}")
    _require_choice(fields, "action", ACTIONS, where)
    return HexRitual(
        ritual_id=fields["id"],
        form=_require_choice(fields, "form", ("basic", *FORMS), where),
        circle=_int(fields, "circle", where),
        from_nex=_int(fields, "from_nex", where),
        cost=_int(fields, "cost", where),
        save=_require_choice(fields, "save", SAVES, where),
        on_fail=_hex(fields, "on_fail", where),
        on_pass=_hex(fields, "on_pass", where) if "on_pass" in fields else Hex(),
        element=_require_choice(fields, "element", ELEMENTS, where),
    )


def _hex(fields: Mapping[str, Any], key: str, where: str) -> Hex:
    numbers = require_mapping(require_key(fields, key, where), f"{where}.{key}")
    unknown = sorted(set(numbers) - set(HEX_NUMBERS))
    if unknown:
        raise ValueError(f"{where}.{key} has keys {unknown}; expected some of {list(HEX_NUMBERS)}")
    return Hex(
        **{name: require_int(numbers.get(name, 0), f"{where}.{key}.{name}") for name in HEX_NUMBERS}
    )


def _damage(fields: Mapping[str, Any], key: str, where: str) -> DamageComponent:
    damage = require_mapping(require_key(fields, key, where), f"{where}.{key}")
    return DamageComponent(
        _int(damage, "dice", where),
        _int(damage, "sides", where),
        _int(damage, "bonus", where),
        require_str(require_key(fields, "damage_type", where), f"{where}.damage_type"),
    )


def _forms(entry: Mapping[str, Any], unlocks: Mapping[int, int]) -> list[DamageRitual]:
    """The advanced forms of one ritual row, each a ritual of its own: the base cost plus
    the form's extra PE, from the NEX that unlocks the circle it requires (p. 121)."""
    name = entry["id"]
    raw_forms = require_list(entry.get("forms", []), f"ritual {name!r}.forms")
    return [
        parse_ritual(_merged_form(entry, require_mapping(raw, f"ritual {name!r}.forms[]"), unlocks))
        for raw in raw_forms
    ]


def _merged_form(
    entry: Mapping[str, Any], form: Mapping[str, Any], unlocks: Mapping[int, int]
) -> dict[str, Any]:
    where = f"ritual {entry['id']!r} form {form.get('form')!r}"
    unknown = sorted(set(form) - FORM_KEYS)
    if unknown:
        raise ValueError(f"{where} has keys {unknown}; expected some of {sorted(FORM_KEYS)}")
    _require_choice(form, "form", FORMS, where)
    circle = max(_int(entry, "circle", where), require_int(form.get("requires_circle", 0), where))
    if circle not in unlocks:
        raise ValueError(f"{where} requires circle {circle}; expected one of {sorted(unlocks)}")
    base = {key: value for key, value in entry.items() if key != "forms"}
    changed = {key: form[key] for key in FORM_OVERRIDES | {"form"} if key in form}
    cost = _int(entry, "cost", where) + _int(form, "extra_cost", where)
    return base | changed | {"cost": cost, "from_nex": unlocks[circle]}


def _element_relation(powers: Mapping[str, Any]) -> Callable[[str], dict[str, Any]]:
    """For a ritual's element, the creature element it oppresses and the save dice (p. 118)."""
    relation = require_mapping(require_key(powers, "ritual_elements", "powers"), "ritual_elements")
    dice = _int(relation, "save_dice", "ritual_elements")
    oppresses = require_mapping(require_key(relation, "oppresses", "ritual_elements"), "oppresses")
    for element, victim in oppresses.items():
        if element not in ELEMENTS or victim not in ELEMENTS:
            raise ValueError(
                f"ritual_elements.oppresses has {element!r}: {victim!r}; expected elements of "
                f"{list(ELEMENTS)}"
            )
    return lambda element: {"oppresses": oppresses.get(element, ""), "element_save_dice": dice}


def parse_healing_ritual(fields: Mapping[str, Any]) -> HealingRitual:
    """One healing ritual row (rulebook p. 126, 142): ``heal`` is dice + bonus HP or
    ``transfer_max``, HP moved from the caster.

    ``parse_healing_ritual({"id": "scarring", "circle": 1, ..., "heal": {"dice": 3, "sides":
    8, "bonus": 3}}).heal.average == 16.5``
    """
    where = f"healing ritual {require_str(require_key(fields, 'id', 'ritual'), 'ritual.id')!r}"
    _require_choice(fields, "action", ACTIONS, where)
    if require_key(fields, "targets", where) != 1:
        raise ValueError(f"{where}.targets is {fields['targets']!r}; expected 1")
    heal = require_mapping(require_key(fields, "heal", where), f"{where}.heal")
    transfer = "transfer_max" in heal
    return HealingRitual(
        ritual_id=fields["id"],
        circle=_int(fields, "circle", where),
        from_nex=_int(fields, "from_nex", where),
        cost=_int(fields, "cost", where),
        heal=None if transfer else _heal_roll(heal, where),
        transfer_max=_int(heal, "transfer_max", where) if transfer else 0,
    )


def _heal_roll(heal: Mapping[str, Any], where: str) -> DamageComponent:
    return DamageComponent(
        _int(heal, "dice", where), _int(heal, "sides", where), _int(heal, "bonus", where), "heal"
    )


def _checked[R: (DamageRitual, HealingRitual, HexRitual)](
    ritual: R, unlocks: Mapping[int, int], costs: Mapping[Any, Any]
) -> R:
    expected = (unlocks.get(ritual.circle), costs.get(ritual.circle))
    if (ritual.from_nex, ritual.cost) != expected:
        raise ValueError(
            f"ritual {ritual.ritual_id!r} has from_nex {ritual.from_nex} and cost {ritual.cost}; "
            f"expected {expected} for circle {ritual.circle}"
        )
    return ritual


def _mappings(
    powers: Mapping[str, Any], key: str, *, optional: bool = False
) -> list[Mapping[str, Any]]:
    raw = powers.get(key, []) if optional else require_key(powers, key, "powers")
    entries = require_list(raw, key)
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
