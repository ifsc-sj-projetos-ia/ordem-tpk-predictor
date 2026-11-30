from dataclasses import replace

import pytest

from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.demo.encounter_form import (
    ThreatOption,
    assess_encounter,
    classify_balance,
    encounter_from_form,
    form_problems,
    threat_display_names,
    threat_lineup,
    threat_options,
)
from ordem_tpk.demo.party_form import AgentChoice, build_from_choice
from tests.tiny_catalog import CHARACTER_RULES, tiny_catalog

CATALOG = tiny_catalog()
BALANCE = CATALOG.encounter_balance
CREATION = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}
CHOICE = AgentChoice("combatant", 20, CREATION | {"vigor": 3}, "sword", "light", "trained")
AGENT = build_from_choice(CATALOG, CHARACTER_RULES, CHOICE, "agent1")


def test_display_names_fall_back_to_id() -> None:
    doc = {"creatures": [{"id": "zombie", "display_name": "Zumbi"}, {"id": "caiman"}, "junk"]}
    assert threat_display_names(doc) == {"zombie": "Zumbi", "caiman": "caiman"}
    assert threat_display_names(None) == {}


def test_options_skip_excluded_and_sort_by_vd() -> None:
    options = threat_options(CATALOG, {"zombie": "Zumbi"})
    assert options == [ThreatOption("zombie", "Zumbi", 20), ThreatOption("caiman", "caiman", 40)]


def test_option_label_does_not_repeat_vd() -> None:
    assert ThreatOption("zombie", "Zumbi", 20).option_label == "Zumbi (VD 20)"
    generic = ThreatOption("generic_vd_40", "Ameaça genérica VD 40", 40)
    assert generic.option_label == "Ameaça genérica VD 40"


def test_lineup_repeats_and_drops_zero() -> None:
    assert threat_lineup(CATALOG, {"caiman": 1, "zombie": 2}) == ("caiman", "zombie", "zombie")
    assert threat_lineup(CATALOG, {"zombie": 0}) == ()


def test_lineup_rejects_excluded_threat() -> None:
    with pytest.raises(ValueError, match=r"threats \['ghost'\] are not selectable"):
        threat_lineup(CATALOG, {"ghost": 1})


def test_calculator_only_threat_is_offered_but_never_sampled() -> None:
    catalog = replace(CATALOG, calculator_only_threats=frozenset({"caiman"}))
    assert [option.threat_id for option in threat_options(catalog, {})] == ["zombie", "caiman"]
    assert threat_lineup(catalog, {"caiman": 1}) == ("caiman",)
    assert list(catalog.sampleable_threats) == ["zombie"]


def test_lineup_rejects_negative_count() -> None:
    with pytest.raises(ValueError, match=r"\{'zombie': -1\} are negative"):
        threat_lineup(CATALOG, {"zombie": -1})


def test_problems_name_each_missing_side() -> None:
    assert form_problems(CATALOG, CHARACTER_RULES, [], (), 12) == [
        "Adicione pelo menos um agente.",
        "Adicione pelo menos uma ameaça.",
    ]
    assert form_problems(CATALOG, CHARACTER_RULES, [CHOICE], ("zombie",), 12) == []


def test_agent_problems_carry_agent_number() -> None:
    illegal = replace(CHOICE, nex=5)
    (problem,) = form_problems(CATALOG, CHARACTER_RULES, [CHOICE, illegal], ("zombie",), 12)
    assert problem.startswith("Agente 2: Os atributos somam 10")


def test_too_many_threats_is_a_problem() -> None:
    # Regression: per-threat counts were capped, but their total was not.
    (problem,) = form_problems(CATALOG, CHARACTER_RULES, [CHOICE], ("zombie",) * 13, 12)
    assert problem == (
        "O encontro tem 13 ameaças; o limite é 12, para a simulação terminar a tempo."
    )
    assert form_problems(CATALOG, CHARACTER_RULES, [CHOICE], ("zombie",) * 12, 12) == []


def test_encounter_from_valid_form() -> None:
    spec = encounter_from_form(CATALOG, CHARACTER_RULES, [CHOICE, CHOICE], ("zombie",), 12)
    assert spec.party == (AGENT, replace(AGENT, name="agent2"))
    assert spec.threat_ids == ("zombie",)


def test_encounter_from_invalid_form_raises() -> None:
    with pytest.raises(ValueError, match="demo form is incomplete or illegal"):
        encounter_from_form(CATALOG, CHARACTER_RULES, [CHOICE], (), 12)


@pytest.mark.parametrize(
    ("ratio", "category"),
    [
        (0.3, "very_easy"),
        (0.5, "easy"),
        (0.74, "easy"),
        (1.1, "balanced"),
        (1.3, "hard"),
        (1.5, "hard"),
        (2.0, "very_hard"),
    ],
)
def test_balance_bands(ratio: float, category: str) -> None:
    assert classify_balance(BALANCE, ratio) == category


def test_assessment_has_features_and_verdict() -> None:
    assessment = assess_encounter(CATALOG, EncounterSpec((AGENT,), ("zombie",)))
    assert list(assessment.features) == list(FEATURE_COLUMNS)
    assert assessment.balance.ratio == pytest.approx(20 / 20)
    assert assessment.balance.category == "balanced"
