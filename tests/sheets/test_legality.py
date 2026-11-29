from dataclasses import replace

import pytest

from ordem_tpk.rules.agents import ProtectionSpec, StatOverrides
from ordem_tpk.sheets.legality import (
    build_from_sheet,
    override_problems,
    sheet_field_problems,
    sheet_problems,
    skill_grade_problems,
    stat_overrides,
)
from ordem_tpk.sheets.sheet import Adjustment, AgentSheet, SheetOverrides
from tests.tiny_catalog import CHARACTER_RULES, tiny_catalog, tiny_settings

# Light protection with its real item category (rulebook p. 62), so rank limits apply.
CATALOG = replace(
    tiny_catalog(),
    protections={"light": ProtectionSpec("light", 5, "light_protection", {}, category=1)},
)
SETTINGS = tiny_settings()
CREATION = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}
SHEET = AgentSheet("Ana", "combatant", 5, CREATION, "sword", "light", {"melee": "trained"})


def test_legal_sheet_has_no_problems_and_builds() -> None:
    assert sheet_problems(CATALOG, SETTINGS, SHEET) == []
    build = build_from_sheet(CATALOG, SETTINGS, SHEET)
    assert build.name == "Ana"
    assert build.grades == {"melee": 5}
    assert build.protection == CATALOG.protections["light"]
    assert build.overrides == StatOverrides()


def test_sheet_without_protection_builds_without_it() -> None:
    build = build_from_sheet(CATALOG, SETTINGS, replace(SHEET, protection=None))
    assert build.protection is None


def test_overrides_reach_the_build_without_notes() -> None:
    overrides = SheetOverrides(
        max_hit_points=Adjustment(40, "Trilha"), resistances=Adjustment({"fire": 5})
    )
    build = build_from_sheet(CATALOG, SETTINGS, replace(SHEET, overrides=overrides))
    assert build.overrides == StatOverrides(max_hit_points=40, resistances={"fire": 5})


def test_illegal_sheet_does_not_build() -> None:
    with pytest.raises(ValueError, match="sheet 'Ana' is illegal"):
        build_from_sheet(CATALOG, SETTINGS, replace(SHEET, nex=12))


def test_problems_are_prefixed_with_the_agent_name() -> None:
    problems = sheet_problems(CATALOG, SETTINGS, replace(SHEET, class_name="wizard", nex=12))
    assert problems[0].startswith("Ana: Classe 'wizard' não existe")
    assert any("NEX 12% não existe" in problem for problem in problems)


def test_attribute_problems_come_from_the_party_form_rules() -> None:
    problems = sheet_problems(CATALOG, SETTINGS, replace(SHEET, attributes=CREATION | {"vigor": 3}))
    assert any("somam 10" in problem for problem in problems)


def test_veteran_grade_needs_nex_35() -> None:
    assert skill_grade_problems(CHARACTER_RULES, {"melee": "veteran"}, 20) == [
        "Grau de Luta 'Veterano' exige NEX ≥ 35%; a ficha tem NEX 20%."
    ]
    assert skill_grade_problems(CHARACTER_RULES, {"melee": "veteran"}, 35) == []
    assert skill_grade_problems(CHARACTER_RULES, {"fortitude": "expert"}, 70) == []


def test_unknown_skills_and_grades_are_named() -> None:
    problems = skill_grade_problems(CHARACTER_RULES, {"stealth": "trained", "ranged": "master"}, 5)
    assert problems[0].startswith("Perícia 'stealth' não é de combate")
    assert problems[-1].startswith("Grau de Pontaria 'master' não existe")


def test_unknown_gear_is_named() -> None:
    sheet = replace(SHEET, weapon="lightsaber", protection="force_field")
    problems = sheet_problems(CATALOG, SETTINGS, sheet)
    assert any("Arma 'lightsaber' não existe" in problem for problem in problems)
    assert any("Proteção 'force_field' não existe" in problem for problem in problems)


def test_class_without_proficiency_is_refused() -> None:
    sheet = replace(SHEET, class_name="occultist")
    assert sheet_problems(CATALOG, SETTINGS, sheet) == [
        "Ana: Ocultista não sabe usar Espada.",
        "Ana: Ocultista não sabe usar Proteção leve.",
    ]


def test_unknown_class_skips_gear_proficiency() -> None:
    problems = sheet_problems(CATALOG, SETTINGS, replace(SHEET, class_name="wizard"))
    assert not any("não sabe usar" in problem for problem in problems)


def test_rank_limits_items_per_category() -> None:
    # A recruit takes 2 category-I items; operator rank (NEX 15) still takes no category II.
    catalog = replace(
        CATALOG, weapons={**CATALOG.weapons, "sword": replace(CATALOG.weapons["sword"], category=2)}
    )
    assert sheet_problems(catalog, SETTINGS, SHEET) == [
        "Ana: Arma e proteção somam 1 item(ns) de categoria II, mas no NEX 5% a patente permite "
        "0 (livro p. 52)."
    ]


def test_impossible_overrides_are_refused() -> None:
    overrides = SheetOverrides(
        max_hit_points=Adjustment(0),
        defense=Adjustment(-1),
        resistances=Adjustment({"fire": -2, "cold": 1}),
    )
    assert override_problems(overrides) == [
        "Ajuste de PV máximo deve ser ≥ 1; veio 0.",
        "Ajuste de Defesa deve ser ≥ 0; veio -1.",
        "Ajuste de resistência a 'fire' deve ser ≥ 0; veio -2.",
    ]
    assert override_problems(SheetOverrides(defense=Adjustment(15))) == []


def test_stat_overrides_drop_unset_fields() -> None:
    assert stat_overrides(SheetOverrides(defense=Adjustment(20, "Escudo"))) == StatOverrides(
        defense=20
    )


def test_field_problems_name_the_sheet_field_to_fix() -> None:
    sheet = replace(SHEET, class_name="pilot", nex=7, weapon="lasergun", protection="cape")
    fields = [field for field, _ in sheet_field_problems(CATALOG, SETTINGS, sheet)]
    assert fields == ["class", "nex", "weapon", "protection"]
    assert sheet_problems(CATALOG, SETTINGS, sheet)[0].startswith("Ana: Classe 'pilot'")
