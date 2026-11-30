from dataclasses import replace

import pytest

from ordem_tpk.rules.agents import ProtectionSpec, StatOverrides
from ordem_tpk.sheets.legality import (
    attack_training_problems,
    build_from_sheet,
    grade_raise_count_problems,
    override_problems,
    sheet_field_problems,
    sheet_problems,
    skill_grade_problems,
    stat_overrides,
)
from ordem_tpk.sheets.sheet import Adjustment, AgentSheet, SheetOverrides
from tests.project_trails import TRAILS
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


def test_reflexes_is_a_graded_combat_skill() -> None:
    attributes = {**CREATION, "strength": 4}
    grades = {"melee": "veteran", "reflexes": "veteran"}
    sheet = replace(SHEET, nex=35, attributes=attributes, grades=grades)
    assert sheet_problems(CATALOG, SETTINGS, sheet) == []
    assert build_from_sheet(CATALOG, SETTINGS, sheet).grades["reflexes"] == 10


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


def test_combatant_wears_heavy_protection_from_its_power_nex() -> None:
    combatant = CATALOG.classes["combatant"]
    unlocked = replace(combatant.powers, proficiency_unlocks={"heavy_protection": 30})
    heavy = ProtectionSpec("heavy", 10, "heavy_protection", {}, category=2)
    catalog = replace(
        CATALOG,
        classes={**CATALOG.classes, "combatant": replace(combatant, powers=unlocked)},
        protections={**CATALOG.protections, "heavy": heavy},
    )

    def protection_problems(nex: int) -> list[tuple[str, str]]:
        sheet = replace(SHEET, nex=nex, protection="heavy")
        problems = sheet_field_problems(catalog, SETTINGS, sheet)
        return [problem for problem in problems if problem[0] == "protection"]

    assert protection_problems(25) == [("protection", "Combatente não sabe usar Proteção pesada.")]
    assert protection_problems(30) == []


def test_unknown_class_skips_gear_proficiency() -> None:
    problems = sheet_problems(CATALOG, SETTINGS, replace(SHEET, class_name="wizard"))
    assert not any("não sabe usar" in problem for problem in problems)


def test_rank_limits_items_per_category() -> None:
    # A recruit takes 2 category-I items; operator rank (NEX 15) still takes no category II.
    catalog = replace(
        CATALOG, weapons={**CATALOG.weapons, "sword": replace(CATALOG.weapons["sword"], category=2)}
    )
    assert sheet_problems(catalog, SETTINGS, SHEET) == [
        "Ana: Os itens somam 1 item(ns) de categoria II, mas no NEX 5% a patente permite "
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


VETERAN_ALL = {"melee": "veteran", "ranged": "veteran", "fortitude": "veteran"}


@pytest.mark.parametrize(("intellect", "problems"), [(1, 0), (0, 1)])
def test_grade_raise_moves_up_two_plus_intellect_skills(intellect: int, problems: int) -> None:
    # Regression: any number of skills could be veteran at NEX 35%, although the raise moves
    # up only 2 + Intellect of them (rulebook p. 26).
    found = grade_raise_count_problems(CHARACTER_RULES, VETERAN_ALL, {"intellect": intellect})
    assert len(found) == problems
    assert all(
        problem == "3 perícias chegaram a Veterano ou mais (Luta, Pontaria, Fortitude), mas o "
        "aumento de grau do NEX 35% sobe só 2 + Intelecto = 2 perícia(s) (livro p. 26)."
        for problem in found
    )


def test_second_raise_limits_expert_skills_too() -> None:
    grades = {"melee": "expert", "ranged": "expert", "fortitude": "expert"}
    found = grade_raise_count_problems(CHARACTER_RULES, grades, {"intellect": 0})
    assert [problem.split(" (")[0] for problem in found] == [
        "3 perícias chegaram a Veterano ou mais",
        "3 perícias chegaram a Expert ou mais",
    ]


def test_too_many_raised_skills_make_the_sheet_illegal() -> None:
    attributes = {"agility": 2, "strength": 4, "intellect": 0, "presence": 2, "vigor": 2}
    sheet = replace(SHEET, nex=35, attributes=attributes, grades=VETERAN_ALL)
    fields = [field for field, _ in sheet_field_problems(CATALOG, SETTINGS, sheet)]
    assert "grades" in fields


@pytest.mark.parametrize(
    ("class_name", "grades", "problems"),
    [
        ("combatant", {"melee": "trained"}, 0),
        ("combatant", {"ranged": "veteran"}, 0),
        ("combatant", {"fortitude": "trained"}, 1),
        ("combatant", {"melee": "untrained"}, 1),
        ("occultist", {}, 0),
    ],
)
def test_combatant_is_always_trained_in_an_attack_skill(
    class_name: str, grades: dict[str, str], problems: int
) -> None:
    # Regression: only the demo form knew this rule (rulebook p. 25); sheets passed without it.
    sheet = replace(SHEET, class_name=class_name, grades=grades)
    assert len(attack_training_problems(sheet)) == problems


TRAIL_CATALOG = replace(CATALOG, trails=TRAILS)
VETERAN = replace(SHEET, nex=10)


def test_a_trail_of_the_class_reaches_the_build() -> None:
    sheet = replace(VETERAN, trail="annihilator")
    assert sheet_problems(TRAIL_CATALOG, SETTINGS, sheet) == []
    build = build_from_sheet(TRAIL_CATALOG, SETTINGS, sheet)
    assert build.trail == TRAILS["combatant"]["annihilator"]
    assert build_from_sheet(TRAIL_CATALOG, SETTINGS, VETERAN).trail is None


def test_a_trail_must_belong_to_the_class_and_wait_for_nex_10() -> None:
    wrong = sheet_field_problems(TRAIL_CATALOG, SETTINGS, replace(VETERAN, trail="sniper"))
    assert wrong[0][0] == "trail"
    assert "Trilha 'sniper' não é de Combatente" in wrong[0][1]
    early = sheet_problems(TRAIL_CATALOG, SETTINGS, replace(SHEET, trail="annihilator"))
    assert early == ["Ana: A trilha vem no NEX 10%; a ficha tem NEX 5%."]


def test_the_favorite_weapon_counts_categories_lower() -> None:
    heavy_sword = replace(CATALOG.weapons["sword"], category=2)
    catalog = replace(TRAIL_CATALOG, weapons={**CATALOG.weapons, "sword": heavy_sword})
    assert sheet_problems(catalog, SETTINGS, VETERAN) != []
    assert sheet_problems(catalog, SETTINGS, replace(VETERAN, trail="annihilator")) == []


def test_elite_aim_lets_a_specialist_use_a_long_bullet_rifle() -> None:
    rifle = replace(CATALOG.weapons["shotgun"], name="rifle", ammo="long_bullets", ammo_category=0)
    catalog = replace(TRAIL_CATALOG, weapons={**CATALOG.weapons, "rifle": rifle})
    sheet = replace(VETERAN, class_name="specialist", weapon="rifle", grades={})
    assert any("não sabe usar" in p for p in sheet_problems(catalog, SETTINGS, sheet))
    sniper = replace(sheet, trail="sniper")
    assert not any("não sabe usar" in p for p in sheet_problems(catalog, SETTINGS, sniper))


def test_a_field_medic_sheet_needs_trained_medicine() -> None:
    medic = AgentSheet("Bia", "specialist", 10, CREATION, "spear", None, {}, trail="field_medic")
    problems = sheet_problems(TRAIL_CATALOG, SETTINGS, medic)
    assert problems == ["Bia: A trilha 'field_medic' pede Medicina treinada (livro p. 31)."]
    trained = replace(medic, grades={"medicine": "trained", "occultism": "trained"})
    assert sheet_problems(TRAIL_CATALOG, SETTINGS, trained) == []
    assert build_from_sheet(TRAIL_CATALOG, SETTINGS, trained).grades["medicine"] == 5
