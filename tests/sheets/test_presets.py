import pytest

from ordem_tpk.sheets.presets import (
    PartyPreset,
    ScenarioPreset,
    catalog_version,
    parse_party_presets,
    parse_scenario_presets,
    scenario_lineup,
)
from ordem_tpk.sheets.sheet import AgentSheet, SheetError
from tests.sheets.preset_docs import CREATION, SHEET_DOC, party_doc, scenario_doc
from tests.tiny_catalog import tiny_catalog

CATALOG = tiny_catalog()
scenario_preset = parse_scenario_presets({"scenarios": [scenario_doc()]})[0]


def test_party_presets_are_sheets() -> None:
    assert parse_party_presets({"parties": [party_doc()]}) == (
        PartyPreset(
            "solo",
            "Solo, NEX 5%",
            (AgentSheet("Ana", "combatant", 5, CREATION, "sword", None, {"melee": "trained"}),),
        ),
    )


def test_party_preset_with_bad_sheet_raises_sheet_error() -> None:
    with pytest.raises(SheetError):
        parse_party_presets({"parties": [party_doc(agents=[{"name": "Ana"}])]})


@pytest.mark.parametrize("document", [None, {"parties": "x"}, {"parties": ["x"]}])
def test_party_file_needs_a_list(document: object) -> None:
    with pytest.raises(ValueError, match="'parties' list"):
        parse_party_presets(document)


def test_iconic_party_keeps_portraits_out_of_the_sheets() -> None:
    portrayed = SHEET_DOC | {"portrait": "/art/agents/ana.webp"}
    unportrayed = SHEET_DOC | {"name": "Beto"}
    (party,) = parse_party_presets(
        {"parties": [party_doc(agents=[portrayed, unportrayed]) | {"iconic": True}]}
    )
    assert party.iconic
    assert party.portraits == ("/art/agents/ana.webp", None)
    assert [sheet.name for sheet in party.agents] == ["Ana", "Beto"]


def test_party_without_portraits_has_none() -> None:
    (party,) = parse_party_presets({"parties": [party_doc()]})
    assert (party.iconic, party.portraits) == (False, ())


def test_portrait_must_be_a_path() -> None:
    with pytest.raises(ValueError, match="portraits must be text paths"):
        parse_party_presets({"parties": [party_doc(agents=[SHEET_DOC | {"portrait": 3}])]})


@pytest.mark.parametrize("agents", [["x"], "x"])
def test_malformed_agents_still_raise_sheet_errors(agents: object) -> None:
    with pytest.raises(SheetError):
        parse_party_presets({"parties": [{"id": "x", "label": "X", "agents": agents}]})


def test_preset_needs_a_label() -> None:
    with pytest.raises(ValueError, match="non-empty text 'label'"):
        parse_party_presets({"parties": [party_doc() | {"label": ""}]})


def test_scenarios_keep_both_versions() -> None:
    assert scenario_preset == ScenarioPreset(
        "pack", "Matilha", "Dois zumbis.", {"generic": {"zombie": 2}, "real": {"caiman": 1}}
    )


@pytest.mark.parametrize(
    "threats",
    [{"generic": {"zombie": 1}}, None, {"generic": {"zombie": 0}, "real": {"caiman": 1}}],
)
def test_scenario_threats_are_validated(threats: object) -> None:
    with pytest.raises(ValueError, match="scenario 'pack'"):
        parse_scenario_presets({"scenarios": [scenario_doc(threats=threats)]})


def test_version_follows_the_catalog() -> None:
    assert (catalog_version(False), catalog_version(True)) == ("generic", "real")


def test_lineup_repeats_ids_by_count() -> None:
    assert scenario_lineup(CATALOG, scenario_preset, "generic") == ("zombie", "zombie")
    assert scenario_lineup(CATALOG, scenario_preset, "real") == ("caiman",)
    with pytest.raises(ValueError, match="unknown scenario version 'homebrew'"):
        scenario_lineup(CATALOG, scenario_preset, "homebrew")
