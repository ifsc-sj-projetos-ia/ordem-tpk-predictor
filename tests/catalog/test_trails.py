"""configs/trails.yaml parses into typed trails, and bad entries name the offending value."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from ordem_tpk.catalog.parsing import build_catalog
from ordem_tpk.catalog.trails import parse_effect, parse_trails
from ordem_tpk.rules.trails import category_reduction

CONFIGS = Path(__file__).parents[2] / "configs"


def read(name: str) -> Any:
    return yaml.safe_load((CONFIGS / name).read_text(encoding="utf-8"))


def power(nex: int, **overrides: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {"nex": nex, "id": f"p{nex}", "modeled": False, "gist": "x"}
    return entry | overrides


def trails_doc(first: dict[str, Any] | None = None, **root: Any) -> dict[str, Any]:
    powers = [first or power(10), power(40), power(65), power(99)]
    return {"trails": {"combatant": {"brute": powers}}} | root


def test_project_trails_file_parses_every_class_and_trail() -> None:
    trails = parse_trails(read("trails.yaml"))
    assert {name: len(by_id) for name, by_id in trails.items()} == {
        "combatant": 5,
        "specialist": 5,
        "occultist": 5,
    }
    annihilator = trails["combatant"]["annihilator"]
    assert category_reduction(annihilator, 10) == 1
    assert category_reduction(annihilator, 99) == 3
    assert category_reduction(None, 99) == 0
    assert not trails["specialist"]["technician"].playable
    blade = trails["occultist"]["paranormal_blade"]
    assert [ritual.extra_damage for ritual in blade.rituals][:2] == [(1, 6), (2, 6)]


def test_effects_start_at_their_own_nex() -> None:
    medic = parse_trails(read("trails.yaml"))["combatant"]["shock_trooper"]
    halves = [effect for effect in medic.effects_at(99) if effect.kind == "halve_damage"]
    assert [effect.from_nex for effect in halves] == [65, 85]
    assert [effect.kind for effect in medic.effects_at(65) if effect.from_nex > 65] == []


def test_catalog_carries_trails_only_with_the_file() -> None:
    docs = (read("rules.yaml"), read("generic_threats.yaml"), read("encounters.yaml"))
    assert build_catalog(*docs).trails == {}
    assert "sniper" in build_catalog(*docs, None, read("trails.yaml")).trails["specialist"]


def test_effect_keeps_kind_fields_and_shared_choices() -> None:
    effect = parse_effect(
        {"kind": "extra_attack", "id": "wide", "cost": 2, "frequency": "once_per_round"}, 40, "x"
    )
    assert (effect.effect_id, effect.cost, effect.frequency, effect.from_nex) == (
        "wide",
        2,
        "once_per_round",
        40,
    )
    sneak = parse_effect({"kind": "extra_damage_dice", "dice_at_nex": {40: 2}}, 10, "x")
    assert sneak.params["dice_at_nex"] == {40: 2}
    rd = parse_effect({"kind": "damage_resistance", "types": ["fear"], "value": 10}, 65, "x")
    assert rd.params["types"] == ("fear",)
    heal = parse_effect({"kind": "heal", "extra_dice_at_nex": [40], "dice": 2}, 10, "x")
    assert heal.params["extra_dice_at_nex"] == (40,)


@pytest.mark.parametrize(
    ("fields", "message"),
    [
        ({"kind": "laser"}, "'laser'; expected one of"),
        ({"kind": "revive", "value": 3}, "has fields ['value']"),
        ({"kind": "revive", "action": "dance"}, "action is 'dance'"),
        ({"kind": "max_damage_on_critical", "condition": "rain"}, "condition is 'rain'"),
        ({"kind": "multiplier_bonus", "value": "2"}, "value must be an int, got '2'"),
        ({"kind": "extra_attack", "same_attack_roll": "yes"}, "must be true or false"),
        ({"kind": "remove_condition", "excludes": "dying"}, "must be a list, got 'dying'"),
        ({"kind": "damage_resistance", "types": [1]}, "types[] must be a non-empty string"),
        ({"kind": "extra_damage_dice", "dice_at_nex": [2]}, "must be a mapping, got [2]"),
    ],
)
def test_bad_effect_names_the_value(fields: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message.replace("[", r"\[").replace("]", r"\]")):
        parse_effect(fields, 10, "trail.power")


def test_unknown_class_is_rejected() -> None:
    with pytest.raises(ValueError, match="classes \\['bard'\\]"):
        parse_trails({"trails": {"bard": {}}})


def test_powers_must_sit_at_the_four_trail_nex() -> None:
    doc = trails_doc()
    doc["trails"]["combatant"]["brute"].pop()
    with pytest.raises(ValueError, match="NEX \\[10, 40, 65\\]"):
        parse_trails(doc)


def test_modeled_flag_must_match_effects() -> None:
    with pytest.raises(ValueError, match="modeled=True with 0 effects"):
        parse_trails(trails_doc(power(10, modeled=True)))


def test_taught_ritual_must_exist() -> None:
    teaches = power(10, modeled=True, effects=[{"kind": "learn_ritual", "ritual": "zap"}])
    with pytest.raises(ValueError, match="teaches rituals \\['zap'\\]"):
        parse_trails(trails_doc(teaches))


def test_taught_ritual_forms_ride_on_the_trail() -> None:
    teaches = power(10, modeled=True, effects=[{"kind": "learn_ritual", "ritual": "zap"}])
    rituals = [
        {"id": "zap", "circle": 1, "cost": 1, "extra_damage": {"dice": 1, "sides": 6}},
        {"id": "zap", "circle": 2, "cost": 3, "form": "discente"},
        {"id": "other", "circle": 1, "cost": 1},
    ]
    trail = parse_trails(trails_doc(teaches, trail_rituals=rituals))["combatant"]["brute"]
    assert [(r.circle, r.form, r.extra_damage) for r in trail.rituals] == [
        (1, None, (1, 6)),
        (2, "discente", None),
    ]
    assert trail.playable
