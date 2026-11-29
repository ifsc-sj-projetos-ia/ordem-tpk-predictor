"""File adapter: read the three YAML configs from disk and hand them to the pure parser."""

from pathlib import Path

import yaml

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.catalog.parsing import build_catalog


def load_catalog(rules_path: Path, threats_path: Path, encounters_path: Path) -> Catalog:
    """The Catalog from configs/rules.yaml, a creatures file and configs/encounters.yaml.

    ``load_catalog(Path("configs/rules.yaml"), Path("configs/generic_threats.yaml"),
    Path("configs/encounters.yaml"))``
    """
    return build_catalog(
        yaml.safe_load(rules_path.read_text(encoding="utf-8")),
        yaml.safe_load(threats_path.read_text(encoding="utf-8")),
        yaml.safe_load(encounters_path.read_text(encoding="utf-8")),
    )
