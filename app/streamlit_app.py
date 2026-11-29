"""Streamlit adapter for the game-master demo: widgets and layout only.

Every decision (legality, encounter features, rulebook balance, Monte Carlo, text) lives in
``ordem_tpk.demo`` and is tested there. Run with ``make demo``.
"""

from pathlib import Path

import streamlit as st

from ordem_tpk.dataset.sampling import EncounterSpec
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
from ordem_tpk.demo.formatting import format_decimal, format_probability
from ordem_tpk.demo.labels import (
    ATTRIBUTE_LABELS,
    BALANCE_LABELS,
    CLASS_LABELS,
    GRADE_LABELS,
    PROTECTION_LABELS,
    WEAPON_LABELS,
    label,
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
    load_predictor,
    predict_or_notice,
)
from ordem_tpk.demo.simulation import (
    DEFAULT_SEED,
    DEFAULT_SIMULATIONS,
    estimate_by_simulation,
)
from ordem_tpk.demo.sources import MODEL_FILE, DemoContext, catalog_source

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
    return load_predictor(REPO_ROOT / MODEL_FILE, load_tpk_predictor)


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


def show_assessment(assessment: EncounterAssessment, prediction: RiskEstimate | None) -> None:
    balance = assessment.balance
    tpk, death, rulebook = st.columns(3)
    if prediction is not None:
        tpk.metric("P(TPK) — modelo", format_probability(prediction.p_tpk))
        death.metric("P(pelo menos uma morte) — modelo", format_probability(prediction.p_any_death))
    rulebook.metric(
        "Livro p. 177 (VD/NEX)",
        label(BALANCE_LABELS, balance.category),
        f"razão {format_decimal(balance.ratio)}",
        delta_color="off",
    )
    if prediction is not None:
        st.markdown("**Principais fatores (SHAP)**")
        for feature, contribution in prediction.top_factors:
            st.markdown(f"- {describe_factor(feature, contribution)}")


def show_monte_carlo(
    context: DemoContext, spec: EncounterSpec, prediction: RiskEstimate | None, seed: int
) -> None:
    if not st.button(f"Confirmar com Monte Carlo ({DEFAULT_SIMULATIONS} simulações)"):
        return
    with st.spinner("Simulando combates..."):
        estimate = estimate_by_simulation(context.catalog, spec, DEFAULT_SIMULATIONS, seed)
    st.table(comparison_table(prediction, estimate))
    st.caption(timing_caption(estimate))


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
    prediction = None
    if status.predictor is not None:
        outcome = predict_or_notice(status.predictor, assessment.features)
        prediction = outcome.estimate
        if outcome.notice:
            st.warning(outcome.notice)
    st.header("Risco")
    show_assessment(assessment, prediction)
    show_monte_carlo(context, spec, prediction, seed)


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
