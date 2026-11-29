"""File adapter: read and write the sheets configs and hand them to the pure parsers."""

from pathlib import Path
from typing import Any

import yaml

from ordem_tpk.sheets.training_region import parse_training_region

TRAINING_REGION = Path("configs/training_region.yaml")


def load_training_region(repo_root: Path) -> dict[str, tuple[float, float]]:
    """The committed training-region bounds under ``repo_root``.

    ``load_training_region(Path("."))["threat_count"]``
    """
    return parse_training_region(_read_yaml(repo_root / TRAINING_REGION))


def write_training_region(path: Path, document: dict[str, Any], header: str) -> None:
    """Write a training-region document under a comment header."""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = yaml.safe_dump(document, allow_unicode=True, sort_keys=False)
    path.write_text(header + body, encoding="utf-8")


def _read_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))
