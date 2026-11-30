"""The suggested agent of /api/agents/suggest on the project's configs (rulebook p. 24-35)."""

from pathlib import Path

import pytest

from ordem_tpk.api.sheets import suggested_grades, suggested_sheet, to_sheet
from ordem_tpk.demo.sources import DemoContext, catalog_source
from ordem_tpk.sheets.legality import sheet_problems
from tests.project_trails import CATALOG
from tests.sheets.test_preset_files import SETTINGS

DEMO = DemoContext(catalog_source(Path(), lambda _: False), CATALOG, SETTINGS, {})
RULES = SETTINGS.character_rules
CLASSES = ("combatant", "specialist", "occultist")


@pytest.mark.parametrize("class_name", CLASSES)
@pytest.mark.parametrize("nex", [5, 50, 99])
def test_suggestion_is_legal(class_name: str, nex: int) -> None:
    sheet, problems = to_sheet(suggested_sheet(DEMO, class_name, nex), RULES, "")
    assert problems == []
    assert sheet_problems(CATALOG, SETTINGS, sheet) == []


@pytest.mark.parametrize("class_name", CLASSES)
def test_nex_99_suggestion_is_a_full_build(class_name: str) -> None:
    # Regression: the suggestion trained only its attack skill and carried no trail, class
    # power, modification or curse, so a NEX 99 agent fought like a NEX 99 recruit.
    sheet = suggested_sheet(DEMO, class_name, 99)
    assert sheet.trail is not None
    assert sheet.powers
    assert "energetic" in (sheet.modifications or [])
    assert sheet.grades["fortitude"] == sheet.grades["reflexes"] == 15


def test_suggestion_before_the_trail_and_curses_is_plain() -> None:
    sheet = suggested_sheet(DEMO, "combatant", 5)
    assert (sheet.trail, sheet.powers, sheet.weapon) == (None, None, "chainsaw")
    assert sheet.grades == {"melee": 5, "fortitude": 5, "reflexes": 5}


def test_specialist_suggestion_shoots_with_agility() -> None:
    sheet = suggested_sheet(DEMO, "specialist", 50)
    assert (sheet.trail, sheet.grades.get("ranged")) == ("sniper", 10)
    assert sheet.attributes["agility"] == max(sheet.attributes.values())


def test_suggested_grades_raise_only_what_the_raises_allow() -> None:
    # p. 26: each raise moves up 2 + Intellect skills; the rest stay trained.
    grades = suggested_grades(RULES, ("melee", "fortitude", "reflexes"), 70, {"intellect": 0})
    assert grades == {"melee": 15, "fortitude": 15, "reflexes": 5}
