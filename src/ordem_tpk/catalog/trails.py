"""Turn the parsed configs/trails.yaml into rules-domain trails (pure: no file I/O).

Every effect is checked against the vocabulary at the top of that file: a known ``kind``,
only that kind's fields with the right types, and shared fields from their closed lists.
"""

from collections.abc import Callable, Mapping
from typing import Any

from ordem_tpk.catalog.fields import (
    require_int,
    require_key,
    require_list,
    require_mapping,
    require_str,
)
from ordem_tpk.rules.trails import Trail, TrailEffect, TrailPower, TrailRitual

Check = Callable[[object, str], object]


def _flag(value: object, where: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f"{where} must be true or false, got {value!r}")
    return value


def _int_map(value: object, where: str) -> dict[int, int]:
    entries = require_mapping(value, where)
    return {
        require_int(k, f"{where} key"): require_int(v, f"{where}[{k}]") for k, v in entries.items()
    }


def _int_list(value: object, where: str) -> tuple[int, ...]:
    return tuple(require_int(item, f"{where}[]") for item in require_list(value, where))


def _text_or_list(value: object, where: str) -> str | tuple[str, ...]:
    if isinstance(value, list):
        return tuple(require_str(item, f"{where}[]") for item in value)
    return require_str(value, where)


def text_list(value: object, where: str) -> tuple[str, ...]:
    """A list of texts, each checked: ``text_list(["dying"], "excludes") == ("dying",)``."""
    return tuple(require_str(item, f"{where}[]") for item in require_list(value, where))


INT, TEXT = require_int, require_str
# Each kind's own fields and their readers (the vocabulary in configs/trails.yaml).
KIND_FIELDS: Mapping[str, Mapping[str, Check]] = {
    "damage_bonus": {"value": INT, "attribute": TEXT},
    "extra_damage_dice": {
        "dice": INT,
        "sides": INT,
        "weapon_die": _flag,
        "dice_at_nex": _int_map,
        "multiply_sneak_attack_dice": INT,
    },
    "dice_bonus": {"dice": INT, "applies_to": TEXT},
    "threat_range_bonus": {"value": INT},
    "multiplier_bonus": {"value": INT},
    "ignore_resistance": {"value": INT},
    "energize": {"attack_bonus": INT, "damage_type": TEXT},
    "element_bane": {"dice": INT, "sides": INT, "element": TEXT},
    "max_damage_on_critical": {},
    "defense_bonus": {"value": INT},
    "save_bonus": {"value": INT},
    "damage_resistance": {"value": INT, "attribute": TEXT, "types": _text_or_list},
    "halve_damage": {},
    "no_damage_on_save": {"save": TEXT},
    "hit_points_bonus": {"per_nex": INT, "value": INT},
    "sanity_bonus": {"value": INT},
    "initiative_bonus": {"value": INT},
    "extra_attack": {"same_attack_roll": _flag, "by": TEXT, "target": TEXT, "attack_kind": TEXT},
    "extra_action": {"grant": TEXT},
    "reroll": {},
    "taunt": {"save": TEXT, "dc_attribute": TEXT, "immune_after_pass": TEXT},
    "special_attack_multiplier": {"value": INT},
    "effort_from_hit_points": {"hit_points_per_effort": INT},
    "effort_limit_bonus": {"attribute": TEXT, "only": TEXT},
    "temporary_effort": {"value": INT, "circle": _flag, "cap": TEXT},
    "ritual_dc_bonus": {"value": INT},
    "ritual_damage_bonus": {"value": INT, "attribute": TEXT},
    "ritual_as_free_action": {"extra_cost": INT},
    "attack_skill_swap": {"use": TEXT},
    "heal": {
        "dice": INT,
        "sides": INT,
        "targets": TEXT,
        "extra_dice_at_nex": _int_list,
        "extra_die_cost": INT,
    },
    "remove_condition": {"excludes": text_list},
    "revive": {"excludes": TEXT, "returns_at_hit_points": INT},
    "act_while_dying": {},
    "learn_ritual": {"ritual": TEXT, "faster_cast": require_mapping},
    "category_reduction": {"value": INT, "item": TEXT},
    "proficiency": {"with": TEXT},
    "on_hit_effect": {"save": TEXT, "dc_attribute": TEXT, "fail": TEXT},
}
SHARED_CHOICES: Mapping[str, frozenset[str]] = {
    "action": frozenset({"standard", "move", "full", "free", "reaction", "passive"}),
    "frequency": frozenset({"once_per_round", "once_per_scene", "combat_start", "always"}),
    "to": frozenset(
        {"self", "ally", "self_or_ally", "self_and_allies", "self_and_healed_ally", "each_ally"}
    ),
    "lasts": frozenset({"instant", "scene", "until_end_of_next_turn", "until_start_of_next_turn"}),
    "condition": frozenset(
        {
            "melee",
            "firing",
            "firearm",
            "long_bullet_firearm",
            "bow",
            "heavy_protection",
            "favorite_weapon",
            "cursed_weapon",
            "target_flat_footed",
            "hurt",
            "dying",
            "blocking",
            "non_paranormal_damage",
            "paranormal_effect",
            "standard_action_ritual",
            "ally_damaged_enemy",
            "ally_attacked_by_enemy",
            "killed_with_ritual",
            "after_heal",
            "after_aim",
            "analyzed_target",
        }
    ),
}
SHARED_INTS = ("cost", "from_nex")
CLASS_NAMES = frozenset({"combatant", "specialist", "occultist"})
RITUAL_TYPED_KEYS = frozenset({"id", "circle", "cost", "form", "extra_damage"})
TRAIL_NEX = (10, 40, 65, 99)  # rulebook p. 24, 28, 33


def parse_trails(doc: object) -> dict[str, dict[str, Trail]]:
    """Trails by class and id, each power checked against the effect vocabulary.

    ``parse_trails(yaml.safe_load(trails_text))["combatant"]["annihilator"].powers[0].nex``
    """
    root = require_mapping(doc, "trails document")
    rituals = _parse_rituals(root.get("trail_rituals", []))
    by_class = require_mapping(require_key(root, "trails", "trails document"), "trails")
    unknown = sorted(set(by_class) - CLASS_NAMES)
    if unknown:
        raise ValueError(f"trails has classes {unknown}; expected only {sorted(CLASS_NAMES)}")
    return {
        class_name: {
            trail_id: _parse_trail(class_name, trail_id, powers, rituals)
            for trail_id, powers in require_mapping(trails, f"trails.{class_name}").items()
        }
        for class_name, trails in by_class.items()
    }


def _parse_trail(
    class_name: str, trail_id: str, entries: object, rituals: tuple[TrailRitual, ...]
) -> Trail:
    where = f"trails.{class_name}.{trail_id}"
    powers = tuple(
        _parse_power(require_mapping(entry, f"{where}[]"), where)
        for entry in require_list(entries, where)
    )
    nex = tuple(power.nex for power in powers)
    if nex != TRAIL_NEX:
        raise ValueError(f"{where} has powers at NEX {list(nex)}; expected {list(TRAIL_NEX)}")
    taught = {
        str(effect.params["ritual"])
        for power in powers
        for effect in power.effects
        if effect.kind == "learn_ritual"
    }
    missing = sorted(taught - {ritual.ritual_id for ritual in rituals})
    if missing:
        raise ValueError(f"{where} teaches rituals {missing} missing from trail_rituals")
    return Trail(trail_id, class_name, powers, tuple(r for r in rituals if r.ritual_id in taught))


def _parse_power(fields: Mapping[str, Any], trail_where: str) -> TrailPower:
    power_id = require_str(require_key(fields, "id", trail_where), f"{trail_where}[].id")
    where = f"{trail_where}.{power_id}"
    nex = require_int(require_key(fields, "nex", where), f"{where}.nex")
    modeled = _flag(require_key(fields, "modeled", where), f"{where}.modeled")
    effects = tuple(
        parse_effect(require_mapping(entry, f"{where}.effects[]"), nex, f"{where}.effects")
        for entry in require_list(fields.get("effects", []), f"{where}.effects")
    )
    if modeled != bool(effects):
        raise ValueError(
            f"{where} has modeled={modeled} with {len(effects)} effects; expected effects "
            f"exactly when modeled is true"
        )
    return TrailPower(power_id, nex, modeled, effects)


def parse_effect(fields: Mapping[str, Any], power_nex: int, where: str) -> TrailEffect:
    """One effect, its kind's fields read by type and shared fields from their lists.

    ``parse_effect({"kind": "defense_bonus", "value": 5}, 99, "unbreakable").number("value")``
    """
    kind = require_str(require_key(fields, "kind", where), f"{where}.kind")
    if kind not in KIND_FIELDS:
        raise ValueError(f"{where}.kind is {kind!r}; expected one of {sorted(KIND_FIELDS)}")
    own = KIND_FIELDS[kind]
    allowed = {"kind", "id", *SHARED_INTS, *SHARED_CHOICES, *own}
    extra = sorted(set(fields) - allowed)
    if extra:
        raise ValueError(f"{where} ({kind}) has fields {extra}; expected some of {sorted(allowed)}")
    shared = {key: _choice(fields[key], key, where) for key in SHARED_CHOICES if key in fields}
    return TrailEffect(
        kind=kind,
        from_nex=require_int(fields.get("from_nex", power_nex), f"{where}.from_nex"),
        params={
            key: read(fields[key], f"{where}.{key}") for key, read in own.items() if key in fields
        },
        cost=require_int(fields.get("cost", 0), f"{where}.cost"),
        effect_id=require_str(fields["id"], f"{where}.id") if "id" in fields else None,
        **shared,
    )


def _choice(value: object, key: str, where: str) -> str:
    text = require_str(value, f"{where}.{key}")
    if text not in SHARED_CHOICES[key]:
        raise ValueError(
            f"{where}.{key} is {text!r}; expected one of {sorted(SHARED_CHOICES[key])}"
        )
    return text


def _parse_rituals(entries: object) -> tuple[TrailRitual, ...]:
    rituals = []
    for entry in require_list(entries, "trail_rituals"):
        fields = require_mapping(entry, "trail_rituals[]")
        ritual_id = require_str(require_key(fields, "id", "trail_rituals[]"), "trail_rituals[].id")
        where = f"trail_rituals.{ritual_id}"
        form, extra = fields.get("form"), fields.get("extra_damage")
        rituals.append(
            TrailRitual(
                ritual_id,
                require_int(require_key(fields, "circle", where), f"{where}.circle"),
                require_int(require_key(fields, "cost", where), f"{where}.cost"),
                None if form is None else require_str(form, f"{where}.form"),
                None if extra is None else _dice(extra, f"{where}.extra_damage"),
                {k: v for k, v in fields.items() if k not in RITUAL_TYPED_KEYS},
            )
        )
    return tuple(rituals)


def _dice(value: object, where: str) -> tuple[int, int]:
    fields = require_mapping(value, where)
    return (
        require_int(require_key(fields, "dice", where), f"{where}.dice"),
        require_int(require_key(fields, "sides", where), f"{where}.sides"),
    )
