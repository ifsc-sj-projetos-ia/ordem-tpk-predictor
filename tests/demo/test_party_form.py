from dataclasses import replace

import pytest

from ordem_tpk.demo.labels import CLASS_LABELS, label
from ordem_tpk.demo.party_form import (
    AgentChoice,
    attack_grade_bonus,
    attack_grade_options,
    attribute_problems,
    build_from_choice,
    choice_problems,
    class_rules_of,
    expected_attribute_total,
    grade_problems,
    protection_options,
    suggested_attributes,
    weapon_options,
)
from tests.tiny_catalog import CHARACTER_RULES, LIGHT, NEX_LEVELS, tiny_catalog

CATALOG = tiny_catalog()
CREATION = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}
CHOICE = AgentChoice("combatant", 5, CREATION, "sword", "light", "trained")


def test_labels_fall_back_to_code_name() -> None:
    assert label(CLASS_LABELS, "combatant") == "Combatente"
    assert label(CLASS_LABELS, "paladin") == "paladin"


def test_expected_total_grows_with_increases() -> None:
    assert expected_attribute_total(CHARACTER_RULES, 5) == 9
    assert expected_attribute_total(CHARACTER_RULES, 50) == 11


def test_creation_attributes_are_legal() -> None:
    assert attribute_problems(CHARACTER_RULES, CREATION, 5) == []


def test_one_attribute_at_zero_is_legal() -> None:
    lowered = CREATION | {"presence": 0, "intellect": 2}
    assert attribute_problems(CHARACTER_RULES, lowered, 5) == []


def test_missing_attribute_is_named() -> None:
    (problem,) = attribute_problems(CHARACTER_RULES, {"agility": 9}, 5)
    assert "Agilidade, Força, Intelecto, Presença, Vigor" in problem


def test_wrong_total_states_expected_sum() -> None:
    (problem,) = attribute_problems(CHARACTER_RULES, CREATION, 20)
    assert "somam 9" in problem
    assert "devem somar 10" in problem


def test_two_zeros_are_rejected() -> None:
    zeros = {"agility": 0, "strength": 3, "intellect": 0, "presence": 3, "vigor": 3}
    (problem,) = attribute_problems(CHARACTER_RULES, zeros, 5)
    assert "Agilidade, Intelecto" in problem


def test_no_zero_when_rules_forbid_lowering() -> None:
    rules = replace(CHARACTER_RULES, may_lower_one_to_zero=False)
    lowered = CREATION | {"presence": 0, "intellect": 2}
    (problem,) = attribute_problems(rules, lowered, 5)
    assert "No máximo 0" in problem


def test_value_out_of_range_is_named() -> None:
    problems = attribute_problems(CHARACTER_RULES, CREATION | {"strength": 6}, 5)
    assert "Força 6 está fora do intervalo 0 a 5." in problems


def test_above_creation_cap_needs_increases() -> None:
    capped = {"agility": 1, "strength": 4, "intellect": 1, "presence": 1, "vigor": 2}
    (problem,) = attribute_problems(CHARACTER_RULES, capped, 5)
    assert "precisam de 1 aumento(s), mas no NEX 5% há 0" in problem
    assert attribute_problems(CHARACTER_RULES, capped | {"vigor": 3}, 20) == []


@pytest.mark.parametrize(("grade", "nex"), [("untrained", 5), ("trained", 5), ("veteran", 35)])
def test_reachable_grades(grade: str, nex: int) -> None:
    assert grade_problems(CHARACTER_RULES, grade, nex) == []


def test_expert_needs_second_raise() -> None:
    (problem,) = grade_problems(CHARACTER_RULES, "expert", 40)
    assert "NEX 70%" in problem


def test_unknown_grade_is_a_problem() -> None:
    (problem,) = grade_problems(CHARACTER_RULES, "master", 5)
    assert "'master'" in problem


def test_grade_bonuses() -> None:
    bonuses = [attack_grade_bonus(CHARACTER_RULES, g) for g in ("untrained", "trained", "expert")]
    assert bonuses == [0, 5, 15]
    with pytest.raises(ValueError, match="unknown attack grade 'master'"):
        attack_grade_bonus(CHARACTER_RULES, "master")


def test_weapons_follow_class_proficiency() -> None:
    names = [w.name for w in weapon_options(CATALOG, "occultist", frozenset({"unarmed"}))]
    assert names == ["bow", "knife", "pistol", "spear"]
    assert "sword" in [w.name for w in weapon_options(CATALOG, "combatant", frozenset())]


def test_protections_follow_class_proficiency() -> None:
    assert protection_options(CATALOG, "specialist") == [LIGHT]
    assert protection_options(CATALOG, "occultist") == []


def test_unknown_class_names_known_ones() -> None:
    with pytest.raises(ValueError, match=r"unknown class 'paladin'; expected one of \['combat"):
        class_rules_of(CATALOG, "paladin")


def test_legal_choice_has_no_problems() -> None:
    assert choice_problems(CATALOG, CHARACTER_RULES, CHOICE) == []


def test_gear_without_proficiency_is_named() -> None:
    occultist = replace(CHOICE, class_name="occultist")
    problems = choice_problems(CATALOG, CHARACTER_RULES, occultist)
    assert problems == [
        "Ocultista não tem proficiência com Espada.",
        "Ocultista não tem proficiência com essa proteção.",
    ]


def test_unknown_class_and_nex_are_problems() -> None:
    problems = choice_problems(CATALOG, CHARACTER_RULES, replace(CHOICE, class_name="x", nex=7))
    assert "NEX 7% não existe." in problems
    assert "Classe 'x' desconhecida." in problems


def test_build_melee_agent() -> None:
    build = build_from_choice(CATALOG, CHARACTER_RULES, CHOICE, "agent1")
    assert build.grades == {"melee": 5}
    assert build.protection == LIGHT
    assert build.class_rules.name == "combatant"


def test_build_ranged_agent_without_protection() -> None:
    choice = replace(
        CHOICE,
        class_name="specialist",
        weapon_name="pistol",
        protection_name=None,
        attack_grade="untrained",
    )
    build = build_from_choice(CATALOG, CHARACTER_RULES, choice, "agent2")
    assert build.grades == {"ranged": 0}
    assert build.protection is None


def test_build_illegal_choice_raises_with_problems() -> None:
    with pytest.raises(ValueError, match="is illegal; expected no problems, got"):
        build_from_choice(CATALOG, CHARACTER_RULES, replace(CHOICE, nex=20), "agent1")


@pytest.mark.parametrize("nex", NEX_LEVELS)
def test_suggested_attributes_are_legal_at_every_nex(nex: int) -> None:
    suggested = suggested_attributes(CHARACTER_RULES, nex)
    assert attribute_problems(CHARACTER_RULES, suggested, nex) == []


@pytest.mark.parametrize("nex", NEX_LEVELS)
def test_suggested_presence_focus_is_legal_at_every_nex(nex: int) -> None:
    suggested = suggested_attributes(CHARACTER_RULES, nex, "presence")
    assert attribute_problems(CHARACTER_RULES, suggested, nex) == []
    assert suggested["presence"] >= suggested["strength"]


def test_presence_focus_takes_the_strength_points() -> None:
    assert suggested_attributes(CHARACTER_RULES, 5, "presence") == CREATION | {
        "strength": 1,
        "presence": 3,
    }
    assert suggested_attributes(CHARACTER_RULES, 20, "presence")["presence"] == 4


def test_suggested_attributes_overflow_to_other_attributes() -> None:
    rules = replace(CHARACTER_RULES, max_value=3, increase_at_nex=(20, 50))
    assert suggested_attributes(rules, 50) == CREATION | {"vigor": 3, "agility": 3}
    capped = replace(CHARACTER_RULES, max_value=3)
    assert suggested_attributes(capped, 99) == CREATION | {
        "vigor": 3,
        "agility": 3,
        "intellect": 2,
        "presence": 2,
    }


def test_combatant_cannot_be_untrained_in_attack() -> None:
    # Regression: the form used to accept an untrained combatant (rulebook p. 25).
    untrained = replace(CHOICE, attack_grade="untrained")
    problems = choice_problems(CATALOG, CHARACTER_RULES, untrained)
    assert problems == ["Combatente é sempre treinado em Luta ou Pontaria (livro p. 25)."]


def test_grade_options_drop_untrained_for_combatant() -> None:
    assert attack_grade_options("combatant") == ("trained", "veteran", "expert")
    assert attack_grade_options("occultist")[0] == "untrained"
