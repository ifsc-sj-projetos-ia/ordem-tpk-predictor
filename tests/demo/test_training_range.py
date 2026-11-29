from dataclasses import replace

import pytest

from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.party_form import AgentChoice, build_from_choice
from ordem_tpk.demo.training_range import (
    LOW_RATIO_SLACK,
    TrainingLimits,
    outside_training_reasons,
)
from tests.tiny_catalog import CHARACTER_RULES, NEX_LEVELS, tiny_catalog, tiny_settings

CREATION = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 3}
CHOICE = AgentChoice("combatant", 20, CREATION, "sword", "light", "trained")
AGENT = build_from_choice(tiny_catalog(), CHARACTER_RULES, CHOICE, "agent1")
# Ratio range (0.25, 2.25) at every NEX; party sizes 1-4; max NEX 50; at most 10 threats seen.
SETTINGS = TrainingLimits(tiny_settings(), NEX_LEVELS, max_threats_seen=10)


def spec_of(*nex_levels: int, threats: int = 1) -> EncounterSpec:
    party = tuple(replace(AGENT, name=f"agent{i}", nex=nex) for i, nex in enumerate(nex_levels))
    return EncounterSpec(party, ("zombie",) * threats)


def test_encounter_inside_training_has_no_reason() -> None:
    assert outside_training_reasons(SETTINGS, spec_of(20, 20), 1.0) == []


def test_nex_above_training_is_named() -> None:
    # Regression: the NEX picker offered 55-99 although the model only saw NEX <= 50.
    (reason,) = outside_training_reasons(SETTINGS, spec_of(60, 65, 65, 60), 1.0)
    assert reason == "NEX 60%, 65%: o treino só teve agentes até NEX 50%."


def test_party_size_outside_training_is_named() -> None:
    (reason,) = outside_training_reasons(SETTINGS, spec_of(*[20] * 5), 1.0)
    assert reason == "Grupo de 5 agentes: o treino só teve grupos de 1 a 4 agentes."


def test_ratio_above_range_is_named() -> None:
    (reason,) = outside_training_reasons(SETTINGS, spec_of(20), 3.0)
    assert reason == (
        "Razão VD/NEX 3,00 acima da faixa do treino para NEX médio 20% (0,12 a 2,25)."
    )


@pytest.mark.parametrize(
    ("ratio", "outside"), [(0.25 * LOW_RATIO_SLACK, False), (2.25, False), (0.1, True)]
)
def test_ratio_bounds(ratio: float, outside: bool) -> None:
    reasons = outside_training_reasons(SETTINGS, spec_of(20), ratio)
    assert bool(reasons) is outside
    assert all("abaixo" in reason for reason in reasons)


@pytest.mark.parametrize(("nex_levels", "outside"), [((10, 15, 20), False), ((5, 50), True)])
def test_mixed_nex_party_beyond_one_level_off_is_outside(
    nex_levels: tuple[int, ...], outside: bool
) -> None:
    # Regression: the sampler moves each agent at most one level off a shared NEX, so a NEX
    # [5, 50] party was never in the training set but passed as inside it.
    reasons = outside_training_reasons(SETTINGS, spec_of(*nex_levels), 1.0)
    assert bool(reasons) is outside
    assert all(reason.startswith("NEX de 5% a 50% no mesmo grupo") for reason in reasons)


@pytest.mark.parametrize(("threats", "outside"), [(10, False), (11, True)])
def test_threat_count_beyond_the_most_seen_is_outside(threats: int, outside: bool) -> None:
    # Regression: the form claimed 12 threats were seen in training, but no training
    # encounter had more than 10.
    reasons = outside_training_reasons(SETTINGS, spec_of(20, 20, threats=threats), 1.0)
    assert bool(reasons) is outside
    assert all(
        reason == "11 ameaças: o treino teve no máximo 10 ameaças por encontro."
        for reason in reasons
    )
