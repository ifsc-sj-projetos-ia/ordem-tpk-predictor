"""Streamlit adapter for the game-master demo: widgets and layout only.

Every decision (legality, encounter features, rulebook balance, Monte Carlo, text) lives in
``ordem_tpk.demo`` and is tested there. Run with ``make demo``.
"""

from pathlib import Path

import streamlit as st

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.answer import MainAnswer, main_answer
from ordem_tpk.demo.encounter_form import (
    EncounterAssessment,
    ThreatOption,
    assess_encounter,
    encounter_from_form,
    form_problems,
    threat_lineup,
    threat_options,
)
from ordem_tpk.demo.files import load_demo_context
from ordem_tpk.demo.formatting import format_count, format_decimal, format_probability
from ordem_tpk.demo.labels import (
    ATTRIBUTE_LABELS,
    BALANCE_LABELS,
    CLASS_LABELS,
    GRADE_LABELS,
    PROTECTION_LABELS,
    WEAPON_LABELS,
    label,
)
from ordem_tpk.demo.messages import (
    OUTSIDE_TRAINING_NOTICE,
    VERDICT_BANDS_TEXT,
    book_disagreement,
    death_frequency_text,
    limitation_effects,
    limitations_notice,
    model_disagreement,
    monte_carlo_text,
    rulebook_sum_text,
    tpk_frequency_text,
    verdict_for,
)
from ordem_tpk.demo.party_form import (
    AgentChoice,
    attack_grade_options,
    expected_attribute_total,
    protection_options,
    suggested_attributes,
    weapon_options,
)
from ordem_tpk.demo.presentation import comparison_table, timing_caption
from ordem_tpk.demo.risk import (
    PredictorStatus,
    RiskEstimate,
    RiskPredictor,
    describe_factor,
    load_catalog_predictor,
    predict_or_notice,
)
from ordem_tpk.demo.simulation import (
    DEFAULT_SEED,
    DEFAULT_SIMULATIONS,
    MonteCarloEstimate,
    estimate_by_simulation,
)
from ordem_tpk.demo.sources import DemoContext, catalog_source
from ordem_tpk.demo.training_range import TrainingLimits, outside_training_reasons
from ordem_tpk.sheets.files import load_training_maxima

REPO_ROOT = Path(__file__).resolve().parents[1]


@st.cache_resource
def demo_context() -> DemoContext:
    return load_demo_context(catalog_source(REPO_ROOT))


def load_tpk_predictor(path: Path) -> RiskPredictor:
    # Imported here: pandas, sklearn and SHAP take seconds to import, and only matter
    # when there is a model file to load.
    from ordem_tpk.model.predictor import TpkPredictor  # noqa: PLC0415

    return TpkPredictor.load(path)


@st.cache_resource
def predictor_status() -> PredictorStatus:
    return load_catalog_predictor(demo_context().source, load_tpk_predictor)


@st.cache_resource
def training_limits() -> TrainingLimits:
    context = demo_context()
    max_threats_seen = int(load_training_maxima(REPO_ROOT)["threat_count"])
    return TrainingLimits(context.settings, context.catalog.nex_levels, max_threats_seen)


def agent_form(context: DemoContext, index: int) -> AgentChoice:
    catalog, rules = context.catalog, context.settings.character_rules
    with st.expander(f"Agente {index}", expanded=index == 1):
        left, right = st.columns(2)
        class_name = left.selectbox(
            "Classe",
            sorted(catalog.classes),
            format_func=lambda name: label(CLASS_LABELS, name),
            key=f"class_{index}",
        )
        nex = right.selectbox(
            "NEX", catalog.nex_levels, format_func=lambda n: f"{n}%", key=f"nex_{index}"
        )
        attributes = attribute_inputs(context, index, nex)
        st.caption(
            f"Total de atributos esperado no NEX {nex}%: {expected_attribute_total(rules, nex)}"
        )
        weapons = weapon_options(catalog, class_name, context.settings.excluded_weapons)
        weapon = st.selectbox(
            "Arma (só as que a classe sabe usar)",
            [spec.name for spec in weapons],
            format_func=lambda name: label(WEAPON_LABELS, name),
            key=f"weapon_{index}_{class_name}",
        )
        protections: list[str | None] = [None]
        protections += [spec.name for spec in protection_options(catalog, class_name)]
        protection = st.selectbox(
            "Proteção",
            protections,
            format_func=lambda name: "Nenhuma" if name is None else label(PROTECTION_LABELS, name),
            key=f"protection_{index}_{class_name}",
        )
        grades = attack_grade_options(class_name)
        grade = st.selectbox(
            "Grau na perícia de ataque",
            grades,
            index=grades.index("trained"),
            format_func=lambda name: label(GRADE_LABELS, name),
            key=f"grade_{index}_{class_name}",
        )
    return AgentChoice(class_name, nex, attributes, weapon, protection, grade)


def attribute_inputs(context: DemoContext, index: int, nex: int) -> dict[str, int]:
    rules = context.settings.character_rules
    suggested = suggested_attributes(rules, nex)
    columns = st.columns(len(rules.attribute_names))
    # Keyed by NEX so a new NEX prefills a set that is legal at it.
    return {
        name: int(
            column.number_input(
                label(ATTRIBUTE_LABELS, name),
                min_value=0,
                max_value=rules.max_value,
                value=suggested[name],
                key=f"attr_{index}_{name}_{nex}",
            )
        )
        for column, name in zip(columns, rules.attribute_names, strict=True)
    }


def threat_form(context: DemoContext) -> dict[str, int]:
    options = threat_options(context.catalog, context.display_names)
    by_id: dict[str, ThreatOption] = {option.threat_id: option for option in options}
    chosen = st.multiselect(
        "Ameaças", list(by_id), format_func=lambda threat_id: by_id[threat_id].option_label
    )
    return {
        threat_id: int(
            st.number_input(
                f"Quantidade: {by_id[threat_id].option_label}",
                min_value=1,
                max_value=context.settings.max_threats,
                value=1,
                key=f"count_{threat_id}",
            )
        )
        for threat_id in chosen
    }


def party_form(context: DemoContext) -> list[AgentChoice]:
    st.header("Grupo")
    party_size = st.number_input(
        "Agentes", min_value=1, max_value=max(context.settings.party_size_weights), value=4
    )
    return [agent_form(context, index) for index in range(1, int(party_size) + 1)]


def show_risk(
    context: DemoContext, spec: EncounterSpec, status: PredictorStatus, seed: int
) -> None:
    assessment = assess_encounter(context.catalog, spec)
    st.header("Risco estimado")
    headline = st.container()
    reasons = outside_training_reasons(training_limits(), spec, assessment.balance.ratio)
    if reasons:
        st.warning(OUTSIDE_TRAINING_NOTICE)
        st.markdown("\n".join(f"- {reason}" for reason in reasons))
    prediction = model_prediction(status, assessment, outside_training=bool(reasons))
    estimate = monte_carlo(context, spec, seed, automatic=prediction is None)
    with headline:
        show_headline(assessment, prediction, estimate)
    show_details(assessment, prediction, estimate)


def model_prediction(
    status: PredictorStatus, assessment: EncounterAssessment, outside_training: bool
) -> RiskEstimate | None:
    # Outside the training region the model extrapolates, so its numbers are not shown.
    if status.predictor is None or outside_training:
        return None
    outcome = predict_or_notice(status.predictor, assessment.features)
    if outcome.notice:
        st.warning(outcome.notice)
    return outcome.estimate


@st.cache_data(show_spinner=False, max_entries=64)
def cached_simulation(_catalog: Catalog, spec: EncounterSpec, seed: int) -> MonteCarloEstimate:
    # The catalog is the same for the whole session, so only spec and seed key the cache.
    return estimate_by_simulation(_catalog, spec, DEFAULT_SIMULATIONS, seed)


def monte_carlo(
    context: DemoContext, spec: EncounterSpec, seed: int, automatic: bool
) -> MonteCarloEstimate | None:
    # Without a usable model, Monte Carlo is the answer and runs at once; otherwise it is a
    # confirmation the GM asks for.
    label_text = f"Confirmar com Monte Carlo ({format_count(DEFAULT_SIMULATIONS)} simulações)"
    if not automatic and not st.button(label_text):
        return None
    with st.spinner("Simulando combates..."):
        return cached_simulation(context.catalog, spec, seed)


def show_headline(
    assessment: EncounterAssessment,
    prediction: RiskEstimate | None,
    estimate: MonteCarloEstimate | None,
) -> None:
    if prediction is not None and estimate is not None:
        disagreement = model_disagreement(prediction.p_tpk, estimate.p_tpk)
        if disagreement:
            st.warning(disagreement)
    answer = main_answer(prediction, estimate)
    if answer is not None:
        show_main_answer(answer)
        book = book_disagreement(assessment.balance.category, answer.p_tpk)
        if book:
            st.info(book)
    st.info(limitations_notice())
    st.caption("\n".join(f"- {effect}" for effect in limitation_effects()))


def show_main_answer(answer: MainAnswer) -> None:
    verdict = verdict_for(answer.p_tpk)
    st.markdown(f"## :{verdict.color}[{verdict.label}]")
    st.caption(f"{verdict.band}, nas condições simuladas. {VERDICT_BANDS_TEXT}")
    tpk, death = st.columns(2)
    tpk.metric(f"P(TPK) — {answer.source}", format_probability(answer.p_tpk))
    tpk.markdown(tpk_frequency_text(answer.p_tpk))
    death.metric(
        f"P(pelo menos uma morte) — {answer.source}", format_probability(answer.p_any_death)
    )
    death.markdown(death_frequency_text(answer.p_any_death))
    if answer.interval:
        st.caption(f"P(TPK) simulada com intervalo de confiança de 95%: {answer.interval}")


def show_details(
    assessment: EncounterAssessment,
    prediction: RiskEstimate | None,
    estimate: MonteCarloEstimate | None,
) -> None:
    balance = assessment.balance
    st.metric(
        "Livro p. 177 (VD/NEX)",
        label(BALANCE_LABELS, balance.category),
        f"razão {format_decimal(balance.ratio)}",
        delta_color="off",
    )
    features = assessment.features
    st.caption(rulebook_sum_text(features["challenge_value_sum"], features["nex_sum"]))
    if prediction is not None:
        st.markdown("**Principais fatores (SHAP)**")
        for feature, contribution in prediction.top_factors:
            st.markdown(f"- {describe_factor(feature, contribution)}")
    if estimate is not None:
        st.table(comparison_table(prediction, estimate))
        simulated = monte_carlo_text(estimate.p_tpk, estimate.simulations)
        st.caption(f"P(TPK) simulada: {simulated}. {timing_caption(estimate)}")


def main() -> None:
    st.set_page_config(page_title="Preditor de TPK", page_icon="🎲", layout="wide")
    st.title("Preditor de TPK — Ordem Paranormal")
    context, status = demo_context(), predictor_status()
    st.sidebar.markdown(f"**Catálogo ativo:** {context.source.description}")
    seed = int(st.sidebar.number_input("Semente da simulação", min_value=0, value=DEFAULT_SEED))
    if status.notice:
        st.info(status.notice)
    choices = party_form(context)
    st.header("Encontro")
    lineup = threat_lineup(context.catalog, threat_form(context))
    rules = context.settings.character_rules
    max_threats = context.settings.max_threats
    problems = form_problems(context.catalog, rules, choices, lineup, max_threats)
    for problem in problems:
        st.warning(problem)
    if not problems:
        show_risk(
            context,
            encounter_from_form(context.catalog, rules, choices, lineup, max_threats),
            status,
            seed,
        )


main()
