"""File adapter: read the three YAML configs from disk and hand them to the pure parser."""

from pathlib import Path
from typing import Any

import yaml

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.catalog.parsing import build_catalog

POWERS_FILE = "powers.yaml"


def read_yaml(path: Path) -> Any:
    """A YAML file parsed with the safe loader.

    ``read_yaml(Path("configs/encounters.yaml"))["excluded_threats"]``
    """
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def read_powers(rules_path: Path) -> Any:
    """configs/powers.yaml, read from beside configs/rules.yaml; None when the file is missing.

    ``read_powers(Path("configs/rules.yaml"))["ritual_dc"]["base"]``
    """
    path = rules_path.with_name(POWERS_FILE)
    return read_yaml(path) if path.exists() else None


def load_catalog(rules_path: Path, threats_path: Path, encounters_path: Path) -> Catalog:
    """The Catalog from configs/rules.yaml (plus configs/powers.yaml beside it), a creatures
    file and configs/encounters.yaml.

    ``load_catalog(Path("configs/rules.yaml"), Path("configs/generic_threats.yaml"),
    Path("configs/encounters.yaml"))``
    """
    return build_catalog(
        read_yaml(rules_path),
        read_yaml(threats_path),
        read_yaml(encounters_path),
        read_powers(rules_path),
    )
