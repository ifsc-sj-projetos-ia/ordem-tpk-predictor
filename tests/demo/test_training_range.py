from dataclasses import replace

import pytest

from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.party_form import AgentChoice, build_from_choice
from ordem_tpk.demo.training_range import LOW_RATIO_SLACK, outside_training_reasons
from tests.tiny_catalog import CHARACTER_RULES, tiny_catalog, tiny_settings

CREATION = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 3}
CHOICE = AgentChoice("combatant", 20, CREATION, "sword", "light", "trained")
AGENT = build_from_choice(tiny_catalog(), CHARACTER_RULES, CHOICE, "agent1")
# Ratio range (0.25, 2.25) at every NEX; party sizes 1-4; max NEX 50.
SETTINGS = tiny_settings()


def spec_of(*nex_levels: int) -> EncounterSpec:
    party = tuple(replace(AGENT, name=f"agent{i}", nex=nex) for i, nex in enumerate(nex_levels))
    return EncounterSpec(party, ("zombie",))


def test_encounter_inside_training_has_no_reason() -> None:
    assert outside_training_reasons(SETTINGS, spec_of(20, 20), 1.0) == []


def test_nex_above_training_is_named() -> None:
    # Regression: the NEX picker offered 55-99 although the model only saw NEX <= 50.
    (reason,) = outside_training_reasons(SETTINGS, spec_of(20, 60, 99, 60), 1.0)
    assert reason == "NEX 60%, 99%: o treino só teve agentes até NEX 50%."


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
