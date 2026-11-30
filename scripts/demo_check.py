"""Check, in under a minute, that this machine can run the demo (RF04.a).

Prints OK or FALHA per item and exits non-zero if any fails. Run before a demo:
    make demo-check
"""

import importlib
import json
import sys
import time
from pathlib import Path

from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.checks import Check, exit_status, report_line, run_checks
from ordem_tpk.demo.encounter_form import assess_encounter
from ordem_tpk.demo.files import load_demo_context
from ordem_tpk.demo.formatting import format_probability, format_seconds
from ordem_tpk.demo.simulation import estimate_by_simulation
from ordem_tpk.demo.sources import DemoContext, catalog_source
from ordem_tpk.presentation.scoreboard import build_scoreboard
from ordem_tpk.sheets.files import load_party_presets, load_scenario_presets
from ordem_tpk.sheets.legality import build_from_sheet
from ordem_tpk.sheets.presets import catalog_version, scenario_lineup

REPO_ROOT = Path(__file__).resolve().parents[1]
BUDGET_SECONDS = 60.0
SMALL_SIMULATIONS = 200
SEED = 2026
LIBRARIES = (
    "fastapi",
    "uvicorn",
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


class DemoChecks:
    """The checks share the catalog; each loads what it needs on first use."""

    def __init__(self) -> None:
        self._context: DemoContext | None = None

    @property
    def context(self) -> DemoContext:
        if self._context is None:
            self._context = load_demo_context(catalog_source(REPO_ROOT))
        return self._context

    def catalog(self) -> str:
        count = len(self.context.catalog.sampleable_threats)
        return f"{self.context.source.description}: {count} ameaças sorteáveis"

    def model(self) -> str:
        from ordem_tpk.model.predictor import TpkPredictor  # noqa: PLC0415

        # The model of the active catalog only: the other catalog's model would mislead.
        source = self.context.source
        path = source.model_path
        if not path.exists():
            raise FileNotFoundError(
                f"{path} não existe; a demonstração segue só com o simulador "
                f"(rode {source.train_command})"
            )
        predictor = TpkPredictor.load(path)
        features = assess_encounter(self.context.catalog, self._first_spec()).features
        started = time.perf_counter()
        prediction = predictor.predict(features)
        elapsed = format_seconds(time.perf_counter() - started)
        return f"P(TPK) {format_probability(prediction.p_tpk)} no 1º preset, em {elapsed}"

    def monte_carlo(self) -> str:
        estimate = estimate_by_simulation(
            self.context.catalog, self._first_spec(), SMALL_SIMULATIONS, SEED
        )
        return f"P(TPK) {format_probability(estimate.p_tpk)} em {format_seconds(estimate.seconds)}"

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
        # The first ready-made party against the first scenario, as the form opens them.
        catalog, settings = self.context.catalog, self.context.settings
        party = load_party_presets(REPO_ROOT)[0].agents
        scenario = load_scenario_presets(REPO_ROOT)[0]
        version = catalog_version(self.context.source.is_real)
        return EncounterSpec(
            tuple(build_from_sheet(catalog, settings, sheet) for sheet in party),
            scenario_lineup(catalog, scenario, version),
        )

    def all(self) -> list[tuple[str, Check]]:
        return [
            ("importações", check_imports),
            ("catálogo", self.catalog),
            ("modelo e uma previsão", self.model),
            (f"Monte Carlo ({SMALL_SIMULATIONS} simulações)", self.monte_carlo),
            ("fechamento", self.closing),
        ]


def main() -> int:
    started = time.perf_counter()
    results = run_checks(DemoChecks().all())
    for result in results:
        print(report_line(result))
    total = time.perf_counter() - started
    within = total < BUDGET_SECONDS
    print(f"{'OK' if within else 'FALHA':<6} tempo total: {format_seconds(total)} (limite 60 s)")
    return max(exit_status(results), 0 if within else 1)


if __name__ == "__main__":
    sys.exit(main())
