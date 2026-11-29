"""The HTML of each presentation screen, from what was computed for one scripted encounter.

The page only decides when to run the model and the simulator; what each screen says is here.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.encounter_form import EncounterAssessment
from ordem_tpk.demo.labels import BALANCE_LABELS, label
from ordem_tpk.demo.presentation import format_probability
from ordem_tpk.demo.risk import RiskEstimate
from ordem_tpk.demo.simulation import MonteCarloEstimate
from ordem_tpk.presentation.cards import Card, agent_card, threat_cards
from ordem_tpk.presentation.factors import why_lines
from ordem_tpk.presentation.rulebook import (
    LIMITATIONS,
    RULE_SENTENCE,
    band_anchors,
    disagreement,
    rulebook_arithmetic,
)
from ordem_tpk.presentation.scoreboard import Scoreboard
from ordem_tpk.presentation.screen import (
    big_figure,
    bullet_list,
    card,
    notice,
    row,
    table,
    text_block,
)
from ordem_tpk.presentation.script import ScriptedEncounter
from ordem_tpk.presentation.wording import (
    decimal_text,
    interval_text,
    natural_frequency,
    seconds_text,
    verdict_for,
    verdict_legend,
)

MISSING_MODEL = (
    "Modelo treinado não encontrado neste computador. "
    "A apresentação segue com o simulador, que roda ao vivo no próximo passo."
)
MISSING_METRICS = (
    "Relatório de métricas não encontrado em reports/metrics.json. "
    "Gere com make train para mostrar a comparação aqui."
)


@dataclass(frozen=True)
class EncounterView:
    """Everything one encounter's screens show; prediction and simulation may be missing yet."""

    title: str
    story: str
    takeaway: str
    agents: Sequence[Card]
    threats: Sequence[Card]
    assessment: EncounterAssessment
    balance_bands: Mapping[str, float]
    prediction: RiskEstimate | None
    simulated: MonteCarloEstimate | None


@dataclass(frozen=True)
class EncounterResults:
    """What was computed for one encounter so far: the p. 177 reading, model and simulator."""

    assessment: EncounterAssessment
    prediction: RiskEstimate | None
    simulated: MonteCarloEstimate | None


def build_view(
    catalog: Catalog,
    encounter: ScriptedEncounter,
    spec: EncounterSpec,
    display_names: Mapping[str, str],
    results: EncounterResults,
) -> EncounterView:
    """Cards and texts of one scripted encounter, ready for its screens.

    ``build_view(catalog, encounter, spec, names, EncounterResults(assessment, None, None))``
    """
    return EncounterView(
        title=encounter.title,
        story=encounter.story,
        takeaway=encounter.takeaway,
        agents=[agent_card(catalog, build) for build in spec.party],
        threats=threat_cards(catalog, encounter.threats, display_names),
        assessment=results.assessment,
        balance_bands=catalog.encounter_balance,
        prediction=results.prediction,
        simulated=results.simulated,
    )


def party_screen(view: EncounterView) -> str:
    """The story line, then agent cards and threat cards.

    ``party_screen(view)``
    """
    return (
        text_block(view.story)
        + text_block("Agentes")
        + row([card(agent) for agent in view.agents])
        + text_block("Ameaças")
        + row([card(threat) for threat in view.threats])
    )


def rulebook_screen(view: EncounterView) -> str:
    """The p. 177 band in large type with the sum that produced it.

    ``rulebook_screen(view)``
    """
    balance, features = view.assessment.balance, view.assessment.features
    arithmetic = rulebook_arithmetic(
        features["challenge_value_sum"], features["nex_sum"], balance.ratio
    )
    return (
        row([big_figure(label(BALANCE_LABELS, balance.category), arithmetic)])
        + text_block(RULE_SENTENCE)
        + text_block(f"Referências do livro: {band_anchors(view.balance_bands)}", small=True)
    )


def model_screen(view: EncounterView, missing_notice: str) -> str:
    """Verdict word, P(TPK) and P(morte) as percent and as "x em 100 combates".

    Without a model the screen says so and the presentation moves on to the simulator.
    ``model_screen(view, status.notice or "")``
    """
    if view.prediction is None:
        return notice(missing_notice)
    p_tpk, p_death = view.prediction.p_tpk, view.prediction.p_any_death
    verdict = verdict_for(p_tpk)
    figures = [
        big_figure(verdict.word.upper(), "Veredito", verdict.color),
        big_figure(
            format_probability(p_tpk),
            f"Grupo inteiro cai: {natural_frequency(p_tpk)} combates",
            verdict.color,
        ),
        big_figure(
            format_probability(p_death),
            f"Pelo menos um agente morre: {natural_frequency(p_death)} combates",
        ),
    ]
    return row(figures) + text_block(f"Faixas de P(TPK): {verdict_legend()}", small=True)


def simulation_screen(view: EncounterView) -> str:
    """The live Monte Carlo: rates, counts, 95% interval, elapsed time, model gap, book clash.

    ``simulation_screen(view)`` once ``view.simulated`` is set.
    """
    simulated = _require_simulation(view)
    runs, verdict = simulated.simulations, verdict_for(simulated.p_tpk)
    figures = [
        big_figure(
            format_probability(simulated.p_tpk),
            f"{round(simulated.p_tpk * runs)} de {runs} combates: grupo inteiro caído",
            verdict.color,
        ),
        big_figure(
            format_probability(simulated.p_any_death),
            f"{round(simulated.p_any_death * runs)} de {runs} combates: pelo menos uma morte",
        ),
    ]
    clash = disagreement(view.assessment.balance.category, simulated.p_tpk)
    return (
        row(figures)
        + text_block(f"TPK com 95% de confiança: {interval_text(simulated.p_tpk, runs)}")
        + text_block(f"{runs} combates simulados agora, em {seconds_text(simulated.seconds)}")
        + _model_gap(view.prediction, simulated)
        + (notice(clash) if clash else "")
    )


def why_screen(view: EncounterView) -> str:
    """Who drops whom first, then the model's other top factors, in table language.

    ``why_screen(view)``
    """
    factors = view.prediction.top_factors if view.prediction else ()
    lines = why_lines(factors, view.assessment.features)
    if view.prediction is None:
        return bullet_list(lines) + text_block(
            "Sem o modelo treinado, só a corrida entre os dois lados.", small=True
        )
    return bullet_list(lines)


def limits_screen(view: EncounterView) -> str:
    """The encounter's takeaway and the short limitations line.

    ``limits_screen(view)``
    """
    return text_block(view.takeaway) + text_block(LIMITATIONS, small=True)


def summary_items(view: EncounterView, revealed: Sequence[str], current: str) -> list[str]:
    """Earlier answers of this encounter, repeated while the next stage is on screen.

    ``summary_items(view, ("party", "rulebook", "model"), "model") == ["Livro: Equilibrado ..."]``
    """
    shown = [stage for stage in revealed if stage != current]
    items: list[str] = []
    if "rulebook" in shown:
        balance = view.assessment.balance
        ratio = decimal_text(balance.ratio)
        items.append(f"Livro: {label(BALANCE_LABELS, balance.category)} ({ratio})")
    if "model" in shown:
        items.append(_model_item(view.prediction))
    if "simulation" in shown and view.simulated is not None:
        items.append(f"Simulador: {format_probability(view.simulated.p_tpk)}")
    return items


def closing_screen(scoreboard: Scoreboard | None) -> str:
    """The rulebook-versus-model table, or a notice when the report is missing.

    ``closing_screen(build_scoreboard(metrics))``
    """
    if scoreboard is None:
        return notice(MISSING_METRICS)
    return table(scoreboard.columns, scoreboard.rows) + text_block(scoreboard.caption, small=True)


ENCOUNTER_SCREENS: Mapping[str, Callable[[EncounterView], str]] = {
    "party": party_screen,
    "rulebook": rulebook_screen,
    "simulation": simulation_screen,
    "why": why_screen,
    "limits": limits_screen,
}


def encounter_screen(view: EncounterView, stage: str, missing_notice: str) -> str:
    """The HTML of ``stage`` for one encounter.

    ``encounter_screen(view, "rulebook", "")``
    """
    if stage == "model":
        return model_screen(view, missing_notice)
    if stage not in ENCOUNTER_SCREENS:
        raise ValueError(f"stage {stage!r} is unknown; expected model or {list(ENCOUNTER_SCREENS)}")
    return ENCOUNTER_SCREENS[stage](view)


def _model_item(prediction: RiskEstimate | None) -> str:
    if prediction is None:
        return "Modelo treinado: indisponível"
    verdict = verdict_for(prediction.p_tpk)
    return f"Modelo treinado: {format_probability(prediction.p_tpk)} ({verdict.word})"


def _model_gap(prediction: RiskEstimate | None, simulated: MonteCarloEstimate) -> str:
    if prediction is None:
        return ""
    gap = decimal_text(abs(prediction.p_tpk - simulated.p_tpk) * 100, 1)
    return text_block(
        f"O modelo treinado tinha estimado {format_probability(prediction.p_tpk)}, "
        f"sem simular nada: diferença de {gap} pontos percentuais"
    )


def _require_simulation(view: EncounterView) -> MonteCarloEstimate:
    if view.simulated is None:
        raise ValueError(f"encounter {view.title!r} has no simulation yet; run it first")
    return view.simulated
