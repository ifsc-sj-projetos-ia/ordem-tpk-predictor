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
CATALOG = build_catalog(
    RULES,
    read("configs/generic_threats.yaml"),
    ENCOUNTERS,
    read("configs/powers.yaml"),
    read("configs/trails.yaml"),
)
SETTINGS = parse_sampling_settings(ENCOUNTERS["sampling"], RULES)
PARTIES = parse_party_presets(read("configs/presets/parties.yaml"))
SCENARIOS = parse_scenario_presets(read("configs/presets/scenarios.yaml"))


ICONIC = [party for party in PARTIES if party.iconic]
GENERIC = [party for party in PARTIES if not party.iconic]


def test_three_compositions_at_four_nex_levels_of_four_agents() -> None:
    assert len(GENERIC) == 12
    assert all(len(party.agents) == 4 for party in GENERIC)
    assert {sheet.nex for party in GENERIC for sheet in party.agents} == {5, 10, 20, 35}


def test_iconic_parties_come_first_inside_the_training_nex() -> None:
    assert PARTIES[: len(ICONIC)] == tuple(ICONIC)
    assert 2 <= len(ICONIC) <= 3
    for party in ICONIC:
        assert 3 <= len(party.agents) <= 4
        # Campaign NEX may differ (Calamidade: Joui returns at 99 beside 50-55).
        assert all(5 <= sheet.nex <= 99 for sheet in party.agents)
    assert "Joui Jouki" in {sheet.name for party in ICONIC for sheet in party.agents}


def test_every_iconic_agent_has_a_portrait_path() -> None:
    for party in ICONIC:
        assert len(party.portraits) == len(party.agents)
        assert all(
            portrait and portrait.startswith("/art/agents/") and portrait.endswith(".webp")
            for portrait in party.portraits
        )


def test_every_iconic_agent_plays_a_trail() -> None:
    assert all(sheet.trail for party in ICONIC for sheet in party.agents)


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
