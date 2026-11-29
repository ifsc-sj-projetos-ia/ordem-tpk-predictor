from dataclasses import replace

import pytest

from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.encounter_form import assess_encounter
from ordem_tpk.demo.party_form import AgentChoice, build_from_choice
from ordem_tpk.demo.simulation import MonteCarloEstimate
from ordem_tpk.model.predictor import Prediction
from ordem_tpk.presentation.scoreboard import Scoreboard
from ordem_tpk.presentation.script import ScriptedEncounter
from ordem_tpk.presentation.slides import (
    MISSING_METRICS,
    EncounterResults,
    EncounterView,
    build_view,
    closing_screen,
    encounter_screen,
    summary_items,
)
from tests.tiny_catalog import CHARACTER_RULES, tiny_catalog

CATALOG = tiny_catalog()
CREATION = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}
CHOICE = AgentChoice("combatant", 5, CREATION, "sword", "light", "trained")
ENCOUNTER = ScriptedEncounter(
    "duel", "Duelo", "Um contra dois.", "Lição.", (CHOICE,), (("zombie", 1),)
)
SPEC = EncounterSpec((build_from_choice(CATALOG, CHARACTER_RULES, CHOICE, "agent1"),), ("zombie",))
PREDICTION = Prediction(0.85, 0.95, [("rounds_for_party_to_drop_threats", 1.4)])
SIMULATED = MonteCarloEstimate(p_tpk=0.82, p_any_death=0.9, simulations=1000, seconds=0.43)
NOTICE = "Sem modelo treinado."


def view(**changes: object) -> EncounterView:
    results = EncounterResults(assess_encounter(CATALOG, SPEC), PREDICTION, SIMULATED)
    built = build_view(CATALOG, ENCOUNTER, SPEC, {"zombie": "Zumbi"}, results)
    return replace(built, **changes)  # type: ignore[arg-type]


def screen(stage: str, **changes: object) -> str:
    return encounter_screen(view(**changes), stage, NOTICE)


def test_party_screen_shows_story_and_cards() -> None:
    html = screen("party")
    assert "Um contra dois." in html
    assert "Combatente · NEX 5%" in html
    assert "1× Zumbi" in html


def test_rulebook_screen_shows_band_and_sum() -> None:
    html = screen("rulebook")
    assert "VD 20 ÷ NEX 5 = 4,00" in html
    assert "Muito difícil" in html
    assert "livro p. 177" in html


def test_model_screen_shows_verdict_percent_and_frequency() -> None:
    html = screen("model")
    assert "MORTAL" in html
    assert "85,0%" in html
    assert "cerca de 85 em 100 combates" in html
    assert "cerca de 95 em 100 combates" in html


def test_model_screen_without_model_shows_the_notice() -> None:
    assert NOTICE in screen("model", prediction=None)


def test_simulation_screen_shows_counts_interval_time_and_gap() -> None:
    html = screen("simulation")
    assert "820 de 1000 combates" in html
    assert "entre 79,5% e 84,3%" in html
    assert "1000 combates simulados agora, em 0,43 s" in html
    assert "diferença de 3,0 pontos percentuais" in html


def test_simulation_screen_flags_a_book_clash() -> None:
    gentle = replace(
        view().assessment, balance=replace(view().assessment.balance, category="balanced")
    )
    html = screen("simulation", assessment=gentle, prediction=None)
    assert "O livro chama de Equilibrado" in html
    assert "O modelo treinado tinha estimado" not in html


def test_simulation_screen_needs_the_run() -> None:
    with pytest.raises(ValueError, match="encounter 'Duelo' has no simulation yet"):
        screen("simulation", simulated=None)


def test_why_screen_with_and_without_model() -> None:
    assert "aumenta muito o perigo" in screen("why")
    without = screen("why", prediction=None)
    assert "Sem o modelo treinado" in without
    assert "rodadas" in without


def test_limits_screen_has_takeaway_and_limitations() -> None:
    html = screen("limits")
    assert "Lição." in html
    assert "rituais" in html


def test_unknown_stage_is_rejected() -> None:
    with pytest.raises(ValueError, match="stage 'epilogue' is unknown"):
        screen("epilogue")


def test_summary_repeats_only_earlier_answers() -> None:
    assert summary_items(view(), ("party", "rulebook"), "rulebook") == []
    items = summary_items(view(), ("party", "rulebook", "model", "simulation"), "why")
    assert items == [
        "Livro: Muito difícil (4,00)",
        "Modelo treinado: 85,0% (mortal)",
        "Simulador: 82,0%",
    ]


def test_summary_without_model() -> None:
    items = summary_items(view(prediction=None), ("rulebook", "model"), "simulation")
    assert items[-1] == "Modelo treinado: indisponível"


def test_closing_screen_with_and_without_report() -> None:
    board = Scoreboard(("A", "B", "C"), (("x", "1", "2"),), "Medido em 5 combates.")
    assert "Medido em 5 combates." in closing_screen(board)
    assert MISSING_METRICS in closing_screen(None)
