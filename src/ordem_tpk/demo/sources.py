"""Which files the demo reads: the real catalog when it is local, the generic one otherwise.

The real stat blocks never leave the author's machine (docs/adr/0001), so a deployed demo
always falls back to configs/generic_threats.yaml (docs/adr/0004).
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.settings import SamplingSettings

REAL_THREATS = Path("livro/creatures.yaml")
GENERIC_THREATS = Path("configs/generic_threats.yaml")
# One model per catalog: a model trained on the real threats is badly wrong on the generic
# ones (model 16.5% vs Monte Carlo 69.6% on one encounter, review of 2026-11-29).
REAL_MODEL_FILE = Path("models/tpk_predictor.joblib")
GENERIC_MODEL_FILE = Path("models/tpk_predictor_generic.joblib")
REAL_REPORTS = Path("reports")
GENERIC_REPORTS = Path("reports/generic")


@dataclass(frozen=True)
class CatalogSource:
    """The config files of one demo run and the Portuguese name of the active catalog."""

    rules_path: Path
    threats_path: Path
    encounters_path: Path
    is_real: bool
    repo_root: Path = Path()

    @property
    def model_path(self) -> Path:
        """The model trained on this catalog.

        ``catalog_source(Path(".")).model_path.name`` is ``tpk_predictor_generic.joblib`` here
        """
        return self.repo_root / (REAL_MODEL_FILE if self.is_real else GENERIC_MODEL_FILE)

    @property
    def other_model_path(self) -> Path:
        """The model trained on the other catalog, which this one must not use.

        ``catalog_source(Path(".")).other_model_path.name == "tpk_predictor.joblib"``
        """
        return self.repo_root / (GENERIC_MODEL_FILE if self.is_real else REAL_MODEL_FILE)

    @property
    def reports_path(self) -> Path:
        """Where the training of this catalog's model wrote metrics.json and figures/.

        ``catalog_source(Path(".")).reports_path / "metrics.json"``
        """
        return self.repo_root / (REAL_REPORTS if self.is_real else GENERIC_REPORTS)

    @property
    def train_command(self) -> str:
        """The make targets that produce this catalog's model.

        ``catalog_source(Path(".")).train_command == "make data-generic reference-generic ..."``
        """
        if self.is_real:
            return "make data reference train"
        return "make data-generic reference-generic train-generic"

    @property
    def description(self) -> str:
        """What the GM sees as the active catalog.

        ``catalog_source(Path(".")).description``
        """
        if self.is_real:
            return f"Catálogo real do livro ({REAL_THREATS}, só local)"
        return f"Catálogo genérico ({GENERIC_THREATS}, publicado)"


@dataclass(frozen=True)
class DemoContext:
    """Everything the demo form draws from, loaded once per session."""

    source: CatalogSource
    catalog: Catalog
    settings: SamplingSettings
    display_names: Mapping[str, str]


def catalog_source(repo_root: Path, exists: Callable[[Path], bool] = Path.exists) -> CatalogSource:
    """The real catalog under ``repo_root`` if it exists, else the generic one.

    ``catalog_source(Path("/home/me/ordem-tpk-predictor")).is_real``
    """
    real = repo_root / REAL_THREATS
    is_real = exists(real)
    return CatalogSource(
        rules_path=repo_root / "configs/rules.yaml",
        threats_path=real if is_real else repo_root / GENERIC_THREATS,
        encounters_path=repo_root / "configs/encounters.yaml",
        is_real=is_real,
        repo_root=repo_root,
    )
