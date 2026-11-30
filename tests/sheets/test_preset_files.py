"""The committed preset and training-region files parse, and every preset sheet is legal."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from ordem_tpk.api.sheets import from_build
from ordem_tpk.catalog.parsing import build_catalog
from ordem_tpk.dataset.characters import outfit
from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.dataset.settings import item_limits_at, parse_sampling_settings
from ordem_tpk.sheets.legality import build_from_sheet, sheet_problems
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


LARGEST_PARTY = max(SETTINGS.party_size_weights)


def test_every_party_is_iconic_inside_the_training_nex() -> None:
    assert all(party.iconic for party in PARTIES)
    for party in PARTIES:
        assert 3 <= len(party.agents) <= LARGEST_PARTY
        # Campaign NEX may differ (Calamidade: Joui returns at 99 beside 50-55).
        assert all(5 <= sheet.nex <= 99 for sheet in party.agents)
    assert PARTIES[0].preset_id == "iconic_calamidade"


def test_each_class_has_agents_for_a_draw_of_one_class() -> None:
    # A random draw names each agent after a distinct canon agent of its class.
    classes = {(sheet.name, sheet.class_name) for party in PARTIES for sheet in party.agents}
    for class_name in CATALOG.classes:
        assert sum(cls == class_name for _, cls in classes) >= LARGEST_PARTY


def test_every_agent_has_a_portrait_path() -> None:
    for party in PARTIES:
        assert len(party.portraits) == len(party.agents)
        assert all(
            portrait and portrait.startswith("/art/agents/") and portrait.endswith(".webp")
            for portrait in party.portraits
        )


def test_every_agent_plays_a_trail() -> None:
    assert all(sheet.trail for party in PARTIES for sheet in party.agents)


@pytest.mark.parametrize("party", PARTIES, ids=lambda party: party.preset_id)
def test_every_sheet_carries_the_gear_and_powers_its_nex_allows(party: PartyPreset) -> None:
    # Regression: every sheet had trails but no class power, modification or curse, so a
    # NEX 99 Joui fought a VD 200 ghoul with a plain katana (rulebook p. 25, 52, 144).
    for sheet in party.agents:
        build = build_from_sheet(CATALOG, SETTINGS, sheet)
        best = outfit(CATALOG, build, item_limits_at(SETTINGS, sheet.nex))
        expected = from_build(best)
        assert list(sheet.powers) == (expected.powers or [])
        assert list(sheet.modifications) == (expected.modifications or [])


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
