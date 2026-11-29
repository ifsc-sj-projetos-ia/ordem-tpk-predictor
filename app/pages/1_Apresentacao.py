"""Streamlit adapter for the presentation mode: session state, buttons and caching only.

What each screen says lives in ``ordem_tpk.presentation`` and is tested there. Opens as the
"Apresentacao" page of ``make demo``; the presenter moves with Anterior/Próximo.
"""

import json
from pathlib import Path

import streamlit as st

from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.encounter_form import assess_encounter
from ordem_tpk.demo.files import load_demo_context
from ordem_tpk.demo.risk import PredictorStatus, RiskEstimate, RiskPredictor, load_catalog_predictor
from ordem_tpk.demo.simulation import MonteCarloEstimate, estimate_by_simulation
from ordem_tpk.demo.sources import DemoContext, catalog_source
from ordem_tpk.presentation.scoreboard import Scoreboard, build_scoreboard
from ordem_tpk.presentation.screen import PAGE_CSS, stage_title, strip, top_bar
from ordem_tpk.presentation.script import (
    PresentationScript,
    catalog_kind,
    encounter_spec,
    parse_presentation_script,
)
from ordem_tpk.presentation.slides import (
    MISSING_MODEL,
    EncounterResults,
    build_view,
    closing_screen,
    encounter_screen,
    summary_items,
)
from ordem_tpk.presentation.steps import (
    Step,
    build_steps,
    clamp_step,
    simulation_due,
    stages_revealed,
    step_counter,
)
from ordem_tpk.presentation.threads import predict_on_one_thread

REPO_ROOT = Path(__file__).resolve().parents[2]
SCRIPT_FILE = REPO_ROOT / "configs/presentation.yaml"
STEP_KEY = "presentation_step"
RUNS_KEY = "presentation_runs"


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
def presentation_script(is_real: bool) -> PresentationScript:
    text = SCRIPT_FILE.read_text(encoding="utf-8")
    return parse_presentation_script(text, catalog_kind(is_real))


def metrics_file() -> Path:
    # Each catalog's model has its own report (make train / make train-generic).
    return demo_context().source.reports_path / "metrics.json"


def scoreboard() -> Scoreboard | None:
    try:
        return build_scoreboard(json.loads(metrics_file().read_text(encoding="utf-8")))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def move(delta: int, total: int) -> None:
    st.session_state[STEP_KEY] = clamp_step(st.session_state.get(STEP_KEY, 0) + delta, total)


def restart() -> None:
    st.session_state[STEP_KEY] = 0


def simulated(
    context: DemoContext, script: PresentationScript, encounter: int, spec: EncounterSpec
) -> MonteCarloEstimate:
    # Run once per encounter and session: going back and forth replays the measured run.
    runs: dict[int, MonteCarloEstimate] = st.session_state.setdefault(RUNS_KEY, {})
    if encounter not in runs:
        with st.spinner("Simulando combates..."):
            runs[encounter] = estimate_by_simulation(
                context.catalog, spec, script.simulations, script.seed
            )
    return runs[encounter]


def encounter_results(
    context: DemoContext, script: PresentationScript, step: Step, spec: EncounterSpec
) -> EncounterResults:
    assessment = assess_encounter(context.catalog, spec)
    predictor = predictor_status().predictor
    prediction: RiskEstimate | None = (
        predict_on_one_thread(predictor, assessment.features) if predictor else None
    )
    encounter = step.encounter if step.encounter is not None else 0
    simulation = simulated(context, script, encounter, spec) if simulation_due(step.stage) else None
    return EncounterResults(assessment, prediction, simulation)


def render_encounter(
    context: DemoContext, script: PresentationScript, steps: tuple[Step, ...], index: int
) -> None:
    step = steps[index]
    number = step.encounter if step.encounter is not None else 0
    encounter = script.encounters[number]
    spec = encounter_spec(
        context.catalog, context.settings.character_rules, encounter, context.settings.max_threats
    )
    results = encounter_results(context, script, step, spec)
    view = build_view(context.catalog, encounter, spec, context.display_names, results)
    heading = f"Encontro {number + 1} de {len(script.encounters)}: {encounter.title}"
    st.html(top_bar(heading, step_counter(index, len(steps))))
    st.html(stage_title(step.title))
    summary = strip(summary_items(view, stages_revealed(steps, index), step.stage))
    if summary:
        st.html(summary)
    st.html(encounter_screen(view, step.stage, MISSING_MODEL))


def render_closing(steps: tuple[Step, ...], index: int) -> None:
    st.html(top_bar("Fechamento", step_counter(index, len(steps))))
    st.html(stage_title(steps[index].title))
    st.html(closing_screen(scoreboard()))
    figure = demo_context().source.reports_path / "figures/calibration_curves.png"
    if figure.exists():
        st.image(str(figure), width=900)


def navigation(index: int, total: int) -> None:
    back, forward, again = st.columns([1, 1, 1])
    back.button("◀ Anterior", disabled=index == 0, on_click=move, args=(-1, total), key="previous")
    forward.button(
        "Próximo ▶", disabled=index == total - 1, on_click=move, args=(1, total), key="next"
    )
    if index == total - 1:
        again.button("Recomeçar", on_click=restart, key="restart")


def main() -> None:
    st.set_page_config(
        page_title="Apresentação — Preditor de TPK",
        page_icon="🎲",
        layout="wide",
        initial_sidebar_state="collapsed",
    )
    st.html(PAGE_CSS)
    context = demo_context()
    script = presentation_script(context.source.is_real)
    steps = build_steps(len(script.encounters))
    index = clamp_step(st.session_state.get(STEP_KEY, 0), len(steps))
    if steps[index].encounter is None:
        render_closing(steps, index)
    else:
        render_encounter(context, script, steps, index)
    navigation(index, len(steps))


main()
