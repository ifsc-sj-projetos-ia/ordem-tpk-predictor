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
MODEL_FILE = Path("models/tpk_predictor.joblib")


@dataclass(frozen=True)
class CatalogSource:
    """The config files of one demo run and the Portuguese name of the active catalog."""

    rules_path: Path
    threats_path: Path
    encounters_path: Path
    is_real: bool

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
    )
