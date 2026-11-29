"""File adapter: read and write the sheets configs and hand them to the pure parsers."""

from pathlib import Path
from typing import Any

import yaml

from ordem_tpk.sheets.presets import (
    PartyPreset,
    ScenarioPreset,
    parse_party_presets,
    parse_scenario_presets,
)
from ordem_tpk.sheets.training_region import parse_training_maxima, parse_training_region

PARTY_PRESETS = Path("configs/presets/parties.yaml")
SCENARIO_PRESETS = Path("configs/presets/scenarios.yaml")
TRAINING_REGION = Path("configs/training_region.yaml")


def load_party_presets(repo_root: Path) -> tuple[PartyPreset, ...]:
    """The ready-made parties under ``repo_root``.

    ``load_party_presets(Path("."))[0].label``
    """
    return parse_party_presets(_read_yaml(repo_root / PARTY_PRESETS))


def load_scenario_presets(repo_root: Path) -> tuple[ScenarioPreset, ...]:
    """The ready-made scenarios under ``repo_root``.

    ``load_scenario_presets(Path("."))[0].threats["generic"]``
    """
    return parse_scenario_presets(_read_yaml(repo_root / SCENARIO_PRESETS))


def load_training_region(repo_root: Path) -> dict[str, tuple[float, float]]:
    """The committed training-region bounds under ``repo_root``.

    ``load_training_region(Path("."))["threat_count"]``
    """
    return parse_training_region(_read_yaml(repo_root / TRAINING_REGION))


def load_training_maxima(repo_root: Path) -> dict[str, float]:
    """The untrimmed training maxima under ``repo_root``.

    ``load_training_maxima(Path("."))["threat_count"] == 10.0``
    """
    return parse_training_maxima(_read_yaml(repo_root / TRAINING_REGION))


def write_training_region(path: Path, document: dict[str, Any], header: str) -> None:
    """Write a training-region document under a comment header."""
    path.parent.mkdir(parents=True, exist_ok=True)
    body = yaml.safe_dump(document, allow_unicode=True, sort_keys=False)
    path.write_text(header + body, encoding="utf-8")


def _read_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))
