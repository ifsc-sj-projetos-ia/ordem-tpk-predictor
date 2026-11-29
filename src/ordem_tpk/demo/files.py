"""File adapter: read the demo's three YAML configs and hand them to the pure parsers."""

from pathlib import Path
from typing import Any

import yaml

from ordem_tpk.catalog.parsing import build_catalog
from ordem_tpk.dataset.settings import parse_sampling_settings
from ordem_tpk.demo.encounter_form import threat_display_names
from ordem_tpk.demo.sources import CatalogSource, DemoContext


def load_demo_context(source: CatalogSource) -> DemoContext:
    """Catalog, sampling settings and threat display names of ``source``.

    ``load_demo_context(catalog_source(Path("."))).catalog.sampleable_threats``
    """
    rules = _read_yaml(source.rules_path)
    threats = _read_yaml(source.threats_path)
    encounters = _read_yaml(source.encounters_path)
    return DemoContext(
        source=source,
        catalog=build_catalog(rules, threats, encounters),
        settings=parse_sampling_settings(encounters["sampling"], rules),
        display_names=threat_display_names(threats),
    )


def _read_yaml(path: Path) -> Any:
    return yaml.safe_load(path.read_text(encoding="utf-8"))
