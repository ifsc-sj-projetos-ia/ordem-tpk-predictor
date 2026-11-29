"""Streamlit adapter for adventure sheets and ready-made scenarios: widgets and layout only.

Every decision (sheet format, legality, rulebook vs simulated stats, training region, matrix)
lives in ``ordem_tpk.sheets`` and is tested there. Opens from the demo's sidebar.
"""

from collections.abc import Sequence
from pathlib import Path

import pandas as pd
import streamlit as st

from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.encounter_form import threat_lineup, threat_options
from ordem_tpk.demo.files import load_demo_context
from ordem_tpk.demo.formatting import format_probability
from ordem_tpk.demo.labels import BALANCE_LABELS, CLASS_LABELS, label
from ordem_tpk.demo.presentation import comparison_table, timing_caption
from ordem_tpk.demo.risk import PredictorStatus, RiskPredictor, load_catalog_predictor
from ordem_tpk.demo.simulation import DEFAULT_SIMULATIONS, estimate_by_simulation
from ordem_tpk.demo.sources import DemoContext, catalog_source
from ordem_tpk.sheets.comparison import sheet_notices, stat_rows
from ordem_tpk.sheets.files import (
    load_party_presets,
    load_scenario_presets,
    load_training_region,
)
from ordem_tpk.sheets.legality import build_from_sheet, sheet_problems
from ordem_tpk.sheets.matrix import (
    OUT_OF_TRAINING_MARK,
    MatrixCell,
    SheetRisk,
    danger_verdict,
    matrix_table,
    preset_matrix,
    sheet_encounter,
    sheet_risk,
)
from ordem_tpk.sheets.presets import (
    PartyPreset,
    ScenarioPreset,
    catalog_version,
    scenario_lineup,
)
from ordem_tpk.sheets.sheet import AgentSheet, SheetError, party_from_yaml, party_to_yaml
from ordem_tpk.sheets.training_region import (
    OUT_OF_TRAINING_HEADLINE,
    TrainingRegion,
    out_of_training_lines,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
PRESENTATION_KEY = "presentation_mode"
VERDICT_COLORS = {
    "tranquilo": "#1b7f3b",
    "tenso": "#b7950b",
    "perigoso": "#d35400",
    "mortal": "#a93226",
}
# Big, high-contrast text for a projector or a stream (RF08: >= 24 px, readable at 720p).
PRESENTATION_CSS = """
<style>
html, body, [class*="st-"], .stMarkdown p, .stDataFrame { font-size: 24px !important; }
h1 { font-size: 48px !important; } h2 { font-size: 36px !important; }
[data-testid="stMetricValue"] { font-size: 56px !important; }
</style>
"""


@st.cache_resource
def demo_context() -> DemoContext:
    return load_demo_context(catalog_source(REPO_ROOT))


@st.cache_resource
def presets() -> tuple[tuple[PartyPreset, ...], tuple[ScenarioPreset, ...], TrainingRegion]:
    return (
        load_party_presets(REPO_ROOT),
        load_scenario_presets(REPO_ROOT),
        load_training_region(REPO_ROOT),
    )


def load_tpk_predictor(path: Path) -> RiskPredictor:
    # Imported here: pandas, sklearn and SHAP are slow to import and only matter with a model.
    from ordem_tpk.model.predictor import TpkPredictor  # noqa: PLC0415

    return TpkPredictor.load(path)


@st.cache_resource
def predictor_status() -> PredictorStatus:
    return load_catalog_predictor(demo_context().source, load_tpk_predictor)


@st.cache_resource
def matrix_cells() -> list[MatrixCell]:
    # Presets and model are fixed for a session, and 48 predictions with SHAP take seconds.
    parties, scenarios, region = presets()
    return preset_matrix(demo_context(), region, predictor_status().predictor, parties, scenarios)


def presenting() -> bool:
    return bool(st.session_state.get(PRESENTATION_KEY, False))


def verdict_style(cell: object) -> str:
    verdict = next((word for word in VERDICT_COLORS if f"({word})" in str(cell)), None)
    if verdict is None:
        return ""
    return f"background-color: {VERDICT_COLORS[verdict]}; color: white; font-weight: bold"


def show_matrix(context: DemoContext, status: PredictorStatus, seed: int) -> None:
    parties, scenarios, region = presets()
    st.header("Matriz parties × cenários")
    st.caption(
        "Cada célula é a chance estimada de TPK (todos os agentes caídos) da party contra o "
        "cenário, nas condições simuladas. Faixas: tranquilo < 5%, tenso 5–15%, "
        "perigoso 15–35%, mortal > 35%."
    )
    if status.predictor is None:
        st.info("Sem o modelo, a matriz não tem resposta instantânea; confirme cada célula abaixo.")
    cells = matrix_cells()
    table = pd.DataFrame(matrix_table(cells, parties, scenarios)).set_index("Party")
    st.dataframe(table.style.map(verdict_style), use_container_width=True)
    if any(cell.risk.outside for cell in cells):
        st.caption(
            f"{OUT_OF_TRAINING_MARK.strip()} fora do que o modelo viu no treino: confirme a "
            "célula com a simulação Monte Carlo."
        )
    describe_scenarios(context, scenarios)
    confirm_cell(context, status, parties, scenarios, seed)


def describe_scenarios(context: DemoContext, scenarios: Sequence[ScenarioPreset]) -> None:
    version = catalog_version(context.source.is_real)
    with st.expander("O que tem em cada cenário"):
        for scenario in scenarios:
            threats = ", ".join(
                f"{count}× {context.display_names.get(threat_id, threat_id)}"
                for threat_id, count in scenario.threats[version].items()
            )
            st.markdown(f"**{scenario.label}** — {scenario.description} ({threats})")


def confirm_cell(
    context: DemoContext,
    status: PredictorStatus,
    parties: Sequence[PartyPreset],
    scenarios: Sequence[ScenarioPreset],
    seed: int,
) -> None:
    left, right = st.columns(2)
    party = left.selectbox("Party", parties, format_func=lambda preset: preset.label)
    scenario = right.selectbox("Cenário", scenarios, format_func=lambda preset: preset.label)
    lineup = scenario_lineup(context.catalog, scenario, catalog_version(context.source.is_real))
    spec = sheet_encounter(context, party.agents, lineup)
    if st.button(f"Confirmar a célula com Monte Carlo ({DEFAULT_SIMULATIONS} simulações)"):
        risk = sheet_risk(context, presets()[2], status.predictor, spec)
        run_monte_carlo(context, spec, risk, seed)


def run_monte_carlo(context: DemoContext, spec: EncounterSpec, risk: SheetRisk, seed: int) -> None:
    with st.spinner("Simulando combates..."):
        estimate = estimate_by_simulation(context.catalog, spec, DEFAULT_SIMULATIONS, seed)
    st.metric(
        "P(TPK) pela simulação Monte Carlo",
        format_probability(estimate.p_tpk),
        danger_verdict(estimate.p_tpk),
        delta_color="off",
    )
    st.table(comparison_table(risk.prediction, estimate))
    st.caption(timing_caption(estimate))


def party_source(parties: Sequence[PartyPreset]) -> tuple[str, str]:
    """The starting YAML text and a key that changes when the GM picks another start."""
    labels = [preset.label for preset in parties]
    chosen = st.selectbox("Começar de uma party pronta", labels, key="sheet_preset")
    uploaded = st.file_uploader("…ou carregar uma party salva (YAML)", type=["yaml", "yml"])
    if uploaded is not None:
        return uploaded.getvalue().decode("utf-8"), f"upload_{uploaded.name}"
    preset = parties[labels.index(chosen)]
    return party_to_yaml(preset.agents), f"preset_{preset.preset_id}"


def edit_party(parties: Sequence[PartyPreset]) -> tuple[AgentSheet, ...] | None:
    text, source_key = party_source(parties)
    if not presenting():
        text = st.text_area(
            "Fichas da party (YAML: edite à vontade; 'overrides' guarda os ajustes manuais)",
            text,
            height=360,
            key=f"party_yaml_{source_key}",
        )
    try:
        sheets = party_from_yaml(text)
    except SheetError as error:
        for problem in error.problems:
            st.error(problem)
        return None
    st.download_button("Salvar party (YAML)", party_to_yaml(sheets), "party.yaml")
    return sheets


def legal_party(context: DemoContext, sheets: Sequence[AgentSheet]) -> bool:
    problems = [
        problem
        for sheet in sheets
        for problem in sheet_problems(context.catalog, context.settings, sheet)
    ]
    for problem in problems:
        st.error(problem)
    return not problems


def stat_style(row: pd.Series) -> list[str]:
    highlight = "background-color: #f9e79f; color: #1c1c1c; font-weight: bold"
    return [highlight if row["Ajustado"] == "sim" else "" for _ in row]


def show_sheets(context: DemoContext, sheets: Sequence[AgentSheet]) -> None:
    for sheet in sheets:
        build = build_from_sheet(context.catalog, context.settings, sheet)
        title = f"{sheet.name} — {label(CLASS_LABELS, sheet.class_name)}, NEX {sheet.nex}%"
        with st.expander(title, expanded=not presenting()):
            rows = pd.DataFrame(
                [
                    {
                        "Estatística": row.stat,
                        "Calculado pelas regras": row.rulebook_value,
                        "Usado na simulação": row.simulated_value,
                        "Ajustado": "sim" if row.adjusted else "não",
                        "Origem": row.origin,
                    }
                    for row in stat_rows(context.catalog, sheet, build)
                ]
            )
            st.dataframe(rows.style.apply(stat_style, axis=1), hide_index=True)
            for notice in sheet_notices(sheet):
                st.warning(notice)


def choose_threats(context: DemoContext, scenarios: Sequence[ScenarioPreset]) -> tuple[str, ...]:
    st.subheader("Ameaças")
    mode = st.radio("Ameaças", ["Cenário pronto", "Escolher ameaças"], horizontal=True)
    if mode == "Cenário pronto":
        scenario = st.selectbox(
            "Cenário", scenarios, format_func=lambda preset: preset.label, key="sheet_scenario"
        )
        st.caption(scenario.description)
        version = catalog_version(context.source.is_real)
        return scenario_lineup(context.catalog, scenario, version)
    names = context.display_names
    options = {option.threat_id: option for option in threat_options(context.catalog, names)}
    chosen = st.multiselect(
        "Ameaças do encontro",
        list(options),
        format_func=lambda threat_id: options[threat_id].option_label,
    )
    counts = {
        threat_id: int(
            st.number_input(
                f"Quantidade: {names.get(threat_id, threat_id)}",
                min_value=1,
                max_value=context.settings.max_threats,
                value=1,
                key=f"sheet_count_{threat_id}",
            )
        )
        for threat_id in chosen
    }
    return threat_lineup(context.catalog, counts)


def show_risk_metrics(risk: SheetRisk) -> None:
    balance = risk.assessment.balance
    tpk, death, rulebook = st.columns(3)
    if risk.prediction is not None and not risk.outside:
        tpk.metric(
            "P(TPK) estimada",
            format_probability(risk.prediction.p_tpk),
            danger_verdict(risk.prediction.p_tpk),
            delta_color="off",
        )
        death.metric("P(pelo menos uma morte)", format_probability(risk.prediction.p_any_death))
    rulebook.metric(
        "Livro p. 177 (soma de VD ÷ soma de NEX)",
        label(BALANCE_LABELS, balance.category),
        f"razão {balance.ratio:.2f}".replace(".", ","),
        delta_color="off",
    )


def show_party_risk(context: DemoContext, risk: SheetRisk, spec: EncounterSpec, seed: int) -> None:
    st.subheader("Risco")
    show_risk_metrics(risk)
    if risk.outside:
        st.warning(OUT_OF_TRAINING_HEADLINE)
        for line in out_of_training_lines(risk.outside):
            st.markdown(f"- {line}")
    # Without a model, or outside the training region, the simulation is the main answer.
    confirm = f"Confirmar com Monte Carlo ({DEFAULT_SIMULATIONS} simulações)"
    if risk.monte_carlo_is_main or st.button(confirm):
        run_monte_carlo(context, spec, risk, seed)


def show_party(context: DemoContext, status: PredictorStatus, seed: int) -> None:
    parties, scenarios, region = presets()
    st.header("Minha party")
    sheets = edit_party(parties)
    if sheets is None or not legal_party(context, sheets):
        return
    show_sheets(context, sheets)
    lineup = choose_threats(context, scenarios)
    if not lineup:
        st.warning("Adicione pelo menos uma ameaça.")
        return
    spec = sheet_encounter(context, sheets, lineup)
    show_party_risk(context, sheet_risk(context, region, status.predictor, spec), spec, seed)


def main() -> None:
    st.set_page_config(page_title="Fichas e cenários", page_icon="🎲", layout="wide")
    st.sidebar.toggle("Modo apresentação", key=PRESENTATION_KEY)
    seed = int(st.sidebar.number_input("Semente da simulação", min_value=0, value=42))
    if presenting():
        st.markdown(PRESENTATION_CSS, unsafe_allow_html=True)
    st.title("Fichas e cenários")
    context, status = demo_context(), predictor_status()
    if status.notice and not presenting():
        st.info(status.notice)
    matrix_tab, party_tab = st.tabs(["Matriz parties × cenários", "Minha party"])
    with matrix_tab:
        show_matrix(context, status, seed)
    with party_tab:
        show_party(context, status, seed)


main()
