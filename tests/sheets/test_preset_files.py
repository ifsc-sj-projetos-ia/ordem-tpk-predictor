"""The committed preset and training-region files parse, and every preset sheet is legal."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from ordem_tpk.catalog.parsing import build_catalog
from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.dataset.settings import parse_sampling_settings
from ordem_tpk.sheets.legality import sheet_problems
from ordem_tpk.sheets.presets import (
    PartyPreset,
    parse_party_presets,
    parse_scenario_presets,
    scenario_lineup,
)
from ordem_tpk.sheets.training_region import parse_training_region

ROOT = Path(__file__).parents[2]


def read(relative: str) -> Any:
    return yaml.safe_load((ROOT / relative).read_text(encoding="utf-8"))


RULES = read("configs/rules.yaml")
ENCOUNTERS = read("configs/encounters.yaml")
CATALOG = build_catalog(RULES, read("configs/generic_threats.yaml"), ENCOUNTERS)
SETTINGS = parse_sampling_settings(ENCOUNTERS["sampling"], RULES)
PARTIES = parse_party_presets(read("configs/presets/parties.yaml"))
SCENARIOS = parse_scenario_presets(read("configs/presets/scenarios.yaml"))


def test_three_compositions_at_four_nex_levels_of_four_agents() -> None:
    assert len(PARTIES) == 12
    assert all(len(party.agents) == 4 for party in PARTIES)
    assert {sheet.nex for party in PARTIES for sheet in party.agents} == {5, 10, 20, 35}


@pytest.mark.parametrize("party", PARTIES, ids=lambda party: party.preset_id)
def test_every_preset_sheet_is_legal(party: PartyPreset) -> None:
    agents = party.agents
    assert [
        problem for sheet in agents for problem in sheet_problems(CATALOG, SETTINGS, sheet)
    ] == []


def test_scenarios_cover_the_four_profiles() -> None:
    assert [scenario.scenario_id for scenario in SCENARIOS] == [
        "weak_horde",
        "single_boss",
        "armed_humans",
        "mixed",
    ]


def test_generic_versions_use_only_generic_threats() -> None:
    for scenario in SCENARIOS:
        assert scenario_lineup(CATALOG, scenario, "generic")
        assert all(threat.startswith("generic_vd_") for threat in scenario.threats["generic"])


def test_real_versions_never_use_generic_or_excluded_threats() -> None:
    excluded = set(ENCOUNTERS["excluded_threats"])
    for scenario in SCENARIOS:
        real = set(scenario.threats["real"])
        assert not any(threat.startswith("generic_") for threat in real)
        assert not real & excluded


def test_training_region_bounds_every_feature() -> None:
    region = parse_training_region(read("configs/training_region.yaml"))
    assert set(region) == set(FEATURE_COLUMNS)
