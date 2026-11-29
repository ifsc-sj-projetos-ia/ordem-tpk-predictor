import pytest

from ordem_tpk.presentation.steps import (
    CLOSING_STAGE,
    ENCOUNTER_STAGES,
    Step,
    build_steps,
    clamp_step,
    simulation_due,
    stages_revealed,
    step_counter,
)


def test_each_encounter_reveals_every_stage_then_closes() -> None:
    steps = build_steps(3)
    assert len(steps) == 3 * len(ENCOUNTER_STAGES) + 1
    assert steps[0] == Step(0, "party")
    assert steps[6] == Step(1, "party")
    assert steps[-1] == Step(None, CLOSING_STAGE)


def test_every_stage_has_a_portuguese_title() -> None:
    assert [step.title for step in build_steps(1)] == [
        "Agentes e ameaças",
        "O livro diz",
        "O modelo treinado estima",
        "O simulador confirma",
        "Por quê",
        "O que o simulador não vê",
        "Modelo treinado contra a regra do livro",
    ]


def test_needs_an_encounter() -> None:
    with pytest.raises(ValueError, match="encounter_count must be an int >= 1, got 0"):
        build_steps(0)


def test_clamp_keeps_index_in_range() -> None:
    assert (clamp_step(-3, 19), clamp_step(5, 19), clamp_step(40, 19)) == (0, 5, 18)
    with pytest.raises(ValueError, match="total must be an int >= 1, got 0"):
        clamp_step(0, 0)


def test_counter_is_one_based() -> None:
    assert step_counter(18, 19) == "Passo 19 de 19"


def test_revealed_stages_stay_within_the_current_encounter() -> None:
    steps = build_steps(2)
    assert stages_revealed(steps, 6) == ("party",)
    assert stages_revealed(steps, 9) == ("party", "rulebook", "model", "simulation")
    assert stages_revealed(steps, 12) == (CLOSING_STAGE,)


def test_simulation_runs_from_its_stage_on() -> None:
    assert [simulation_due(stage) for stage in ENCOUNTER_STAGES] == [
        False,
        False,
        False,
        True,
        True,
        True,
    ]
