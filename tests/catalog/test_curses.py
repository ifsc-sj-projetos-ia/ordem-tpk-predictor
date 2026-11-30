"""The curses block of configs/powers.yaml (rulebook p. 144-147)."""

from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
import yaml

from ordem_tpk.catalog.curses import parse_curses
from ordem_tpk.catalog.parsing import build_catalog

CONFIGS = Path(__file__).parents[2] / "configs"
POWERS = yaml.safe_load((CONFIGS / "powers.yaml").read_text(encoding="utf-8"))


def curses_doc() -> dict[str, Any]:
    return deepcopy(POWERS["curses"])


def test_project_curses_parse_as_modifications_with_an_element() -> None:
    curses = parse_curses(curses_doc())
    energetic = curses.weapon["energetic"]
    costs = (energetic.element, energetic.category_increase, energetic.curse_surcharge)
    assert costs == ("energy", 1, 1)
    assert energetic.effects[0].kind == "energize"
    lancinating = curses.weapon["lancinating"]
    assert (lancinating.extra_damage_type, lancinating.extra_damage_multiplies) == ("blood", True)
    assert curses.protection["kinetic"].general_resistance == {"light": 2, "shield": 2, "heavy": 5}
    assert curses.accessory["vitality"].hit_points_bonus == 15
    assert curses.rules.allowed_at(30)
    assert not curses.rules.allowed_at(25)
    assert curses.rules.oppresses["death"] == "blood"


def test_the_catalog_keeps_curses_beside_the_modifications() -> None:
    rules, threats, encounters = (
        yaml.safe_load((CONFIGS / name).read_text(encoding="utf-8"))
        for name in ("rules.yaml", "generic_threats.yaml", "encounters.yaml")
    )
    catalog = build_catalog(rules, threats, encounters, POWERS)
    assert {"accurate", "energetic"} <= set(catalog.weapon_modifications)
    assert "kinetic" in catalog.protection_modifications
    assert "defense" in catalog.accessory_curses
    without = build_catalog(
        rules, threats, encounters, {key: v for key, v in POWERS.items() if key != "curses"}
    )
    assert without.accessory_curses == {}
    assert not without.curse_rules.allowed_at(99)


def test_unknown_element_is_rejected() -> None:
    doc = curses_doc()
    doc["accessory"][0]["element"] = "plasma"
    with pytest.raises(ValueError, match="plasma"):
        parse_curses(doc)


def test_extra_damage_multiplies_must_be_a_flag() -> None:
    doc = curses_doc()
    lancinating = next(row for row in doc["weapon"] if row["id"] == "lancinating")
    lancinating["extra_damage"]["multiplies"] = "yes"
    with pytest.raises(ValueError, match="multiplies"):
        parse_curses(doc)
