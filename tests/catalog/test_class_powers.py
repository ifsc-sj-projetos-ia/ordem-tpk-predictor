"""The class_powers block of configs/powers.yaml (rulebook p. 25-26, 29-30, 33-34)."""

from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
import yaml

from ordem_tpk.catalog.class_powers import parse_class_powers

CONFIGS = Path(__file__).parents[2] / "configs"
POWERS = yaml.safe_load((CONFIGS / "powers.yaml").read_text(encoding="utf-8"))


def block() -> dict[str, Any]:
    return deepcopy(POWERS["class_powers"])


def test_project_class_powers_parse_in_priority_order() -> None:
    section = parse_class_powers(block())
    assert section.picks_at_nex == (15, 30, 45, 50, 60, 75, 90)
    combatant = {power.power_id: power for power in section.by_class["combatant"]}
    assert section.by_class["combatant"][0].power_id == "heavy_blow"
    assert combatant["war_tank"].requires == ("heavy_protection",)
    assert combatant["sure_shot"].trained == ("ranged",)
    assert combatant["heavy_weapons"].min_attributes == {"strength": 2}
    trigger = combatant["hold_the_trigger"]
    assert (trigger.from_nex, [e.cost for e in trigger.effects]) == (60, [2, 4, 6])
    assert {e.from_nex for e in trigger.effects} == {60}


def test_unknown_class_is_rejected() -> None:
    doc = block() | {"bard": []}
    with pytest.raises(ValueError, match="bard"):
        parse_class_powers(doc)


def test_a_required_power_must_exist() -> None:
    doc = block()
    doc["occultist"][0]["requires"]["powers"] = ["arcane_mastery"]
    with pytest.raises(ValueError, match="arcane_mastery"):
        parse_class_powers(doc)


def test_unknown_requirement_is_rejected() -> None:
    doc = block()
    doc["specialist"][0]["requires"] = {"origin": "soldier"}
    with pytest.raises(ValueError, match="origin"):
        parse_class_powers(doc)
