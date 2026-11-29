"""Check, in under a minute, that this machine can run the presentation (RF04.a).

Prints OK or FALHA per item and exits non-zero if any fails. Run before a demo:
    make demo-check
"""

import importlib
import json
import sys
import time
from pathlib import Path

from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.encounter_form import assess_encounter
from ordem_tpk.demo.files import load_demo_context
from ordem_tpk.demo.formatting import format_probability
from ordem_tpk.demo.simulation import estimate_by_simulation
from ordem_tpk.demo.sources import DemoContext, catalog_source
from ordem_tpk.presentation.checks import Check, exit_status, report_line, run_checks
from ordem_tpk.presentation.scoreboard import build_scoreboard
from ordem_tpk.presentation.script import (
    PresentationScript,
    catalog_kind,
    encounter_spec,
    parse_presentation_script,
)
from ordem_tpk.presentation.wording import seconds_text

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_FILE = REPO_ROOT / "configs/presentation.yaml"
BUDGET_SECONDS = 60.0
SMALL_SIMULATIONS = 200
LIBRARIES = (
    "fastapi",
    "uvicorn",
    "streamlit",
    "pandas",
    "pyarrow",
    "sklearn",
    "shap",
    "matplotlib",
    "yaml",
)


def check_imports() -> str:
    for name in LIBRARIES:
        importlib.import_module(name)
    importlib.import_module("ordem_tpk.model.predictor")
    return f"{len(LIBRARIES)} bibliotecas e o pacote ordem_tpk"


class PresentationChecks:
    """The checks share the catalog and the script; each loads what it needs on first use."""

    def __init__(self) -> None:
        self._context: DemoContext | None = None

    @property
    def context(self) -> DemoContext:
        if self._context is None:
            self._context = load_demo_context(catalog_source(REPO_ROOT))
        return self._context

    def script(self) -> PresentationScript:
        text = SCRIPT_FILE.read_text(encoding="utf-8")
        return parse_presentation_script(text, catalog_kind(self.context.source.is_real))

    def catalog(self) -> str:
        count = len(self.context.catalog.sampleable_threats)
        return f"{self.context.source.description}: {count} ameaças sorteáveis"

    def presentation(self) -> str:
        script = self.script()
        rules = self.context.settings.character_rules
        for encounter in script.encounters:
            encounter_spec(
                self.context.catalog, rules, encounter, self.context.settings.max_threats
            )
        kind = catalog_kind(self.context.source.is_real)
        return f"{len(script.encounters)} encontros do roteiro resolvidos (catálogo {kind})"

    def model(self) -> str:
        from ordem_tpk.model.predictor import TpkPredictor  # noqa: PLC0415

        # The model of the active catalog only: the other catalog's model would mislead.
        source = self.context.source
        path = source.model_path
        if not path.exists():
            raise FileNotFoundError(
                f"{path} não existe; a apresentação segue só com o simulador "
                f"(rode {source.train_command})"
            )
        predictor = TpkPredictor.load(path)
        features = assess_encounter(self.context.catalog, self._first_spec()).features
        started = time.perf_counter()
        prediction = predictor.predict(features)
        elapsed = seconds_text(time.perf_counter() - started)
        return f"P(TPK) {format_probability(prediction.p_tpk)} no 1º encontro, em {elapsed}"

    def monte_carlo(self) -> str:
        estimate = estimate_by_simulation(
            self.context.catalog, self._first_spec(), SMALL_SIMULATIONS, self.script().seed
        )
        return f"P(TPK) {format_probability(estimate.p_tpk)} em {seconds_text(estimate.seconds)}"

    def closing(self) -> str:
        # The closing screen: the scoreboard of this catalog's model and its calibration figure.
        source = self.context.source
        metrics = source.reports_path / "metrics.json"
        figure = source.reports_path / "figures/calibration_curves.png"
        missing = [str(path) for path in (metrics, figure) if not path.exists()]
        if missing:
            raise FileNotFoundError(f"faltam {', '.join(missing)}; rode {source.train_command}")
        board = build_scoreboard(json.loads(metrics.read_text(encoding="utf-8")))
        return f"{len(board.rows)} linhas no placar e a figura de calibração ({board.caption})"

    def _first_spec(self) -> EncounterSpec:
        encounter = self.script().encounters[0]
        settings = self.context.settings
        return encounter_spec(
            self.context.catalog, settings.character_rules, encounter, settings.max_threats
        )

    def all(self) -> list[tuple[str, Check]]:
        return [
            ("importações", check_imports),
            ("catálogo", self.catalog),
            ("roteiro da apresentação", self.presentation),
            ("modelo e uma previsão", self.model),
            (f"Monte Carlo ({SMALL_SIMULATIONS} simulações)", self.monte_carlo),
            ("fechamento", self.closing),
        ]


def main() -> int:
    started = time.perf_counter()
    results = run_checks(PresentationChecks().all())
    for result in results:
        print(report_line(result))
    total = time.perf_counter() - started
    within = total < BUDGET_SECONDS
    print(f"{'OK' if within else 'FALHA':<6} tempo total: {seconds_text(total)} (limite 60 s)")
    return max(exit_status(results), 0 if within else 1)


if __name__ == "__main__":
    sys.exit(main())
