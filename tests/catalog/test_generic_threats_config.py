"""The versioned generic threats load as a full catalog and carry only generic entries."""

from pathlib import Path

from ordem_tpk.catalog.files import load_catalog
from ordem_tpk.catalog.generic import GENERIC_TIERS

CONFIGS = Path(__file__).parents[2] / "configs"


def test_generic_threats_load_with_project_configs() -> None:
    catalog = load_catalog(
        CONFIGS / "rules.yaml", CONFIGS / "generic_threats.yaml", CONFIGS / "encounters.yaml"
    )
    expected = [f"generic_vd_{tier}" for tier in GENERIC_TIERS]
    assert list(catalog.threats) == expected
    assert list(catalog.sampleable_threats) == expected
    assert all(len(spec.attacks) == 1 for spec in catalog.threats.values())
