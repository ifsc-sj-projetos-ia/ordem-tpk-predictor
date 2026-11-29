from pathlib import Path
from typing import Any

import pytest
import yaml

from ordem_tpk.catalog.parsing import build_catalog
from ordem_tpk.dataset.settings import parse_sampling_settings
from ordem_tpk.presentation.script import (
    catalog_kind,
    encounter_spec,
    parse_presentation_script,
)
from tests.tiny_catalog import CHARACTER_RULES, tiny_catalog

ROOT = Path(__file__).parents[2]
CONFIG_TEXT = (ROOT / "configs/presentation.yaml").read_text(encoding="utf-8")

AGENT = """
        - {class: combatant, nex: 15, weapon: sword, protection: light, attack_grade: trained,
           attributes: {agility: 2, strength: 3, intellect: 1, presence: 1, vigor: 2}}
"""
TINY = f"""
simulations: 50
seed: 7
encounters:
  generic:
    - key: duel
      title: Duelo
      story: Um contra um.
      takeaway: Fim.
      party:{AGENT}
      threats: {{zombie: 2}}
"""

MAX_THREATS = 12


def load_yaml(name: str) -> Any:
    return yaml.safe_load((ROOT / "configs" / name).read_text(encoding="utf-8"))


def test_catalog_kind_follows_the_active_catalog() -> None:
    assert (catalog_kind(True), catalog_kind(False)) == ("real", "generic")


def test_parses_settings_and_encounters() -> None:
    script = parse_presentation_script(TINY, "generic")
    assert (script.simulations, script.seed) == (50, 7)
    (encounter,) = script.encounters
    assert (encounter.key, encounter.title, encounter.story, encounter.takeaway) == (
        "duel",
        "Duelo",
        "Um contra um.",
        "Fim.",
    )
    assert encounter.threats == (("zombie", 2),)
    assert encounter.party[0].weapon_name == "sword"


def test_builds_the_simulator_encounter() -> None:
    encounter = parse_presentation_script(TINY, "generic").encounters[0]
    spec = encounter_spec(tiny_catalog(), CHARACTER_RULES, encounter, MAX_THREATS)
    assert spec.threat_ids == ("zombie", "zombie")
    assert [build.name for build in spec.party] == ["agent1"]


def test_null_protection_means_none() -> None:
    text = TINY.replace("protection: light", "protection: null")
    agent = parse_presentation_script(text, "generic").encounters[0].party[0]
    assert agent.protection_name is None


@pytest.mark.parametrize(
    ("text", "kind", "message"),
    [
        (TINY, "homebrew", "catalog kind 'homebrew' is unknown"),
        ("- just a list", "generic", "presentation config must be a mapping"),
        (TINY.replace("generic:", "real:"), "generic", "encounters.generic must be a non-empty"),
        (TINY.replace("seed: 7", "seed: 0"), "generic", "seed must be an int >= 1, got 0"),
        (TINY.replace("seed: 7", "seed: true"), "generic", "seed must be an int >= 1, got True"),
        (TINY.replace("encounters:", "scenes:"), "generic", "encounters must be a mapping"),
        (
            TINY.replace("    - key: duel", "    - 3\n    - key: duel"),
            "generic",
            "must be a mapping",
        ),
        (TINY.replace(f"party:{AGENT}", "party: []"), "generic", "party must be a non-empty list"),
        (TINY.replace("weapon: sword, ", ""), "generic", "agent must be a mapping with exactly"),
        (TINY.replace("threats: {zombie: 2}", "threats: zombie"), "generic", "threats must be"),
    ],
)
def test_rejects_malformed_config(text: str, kind: str, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_presentation_script(text, kind)


def test_illegal_agent_is_rejected_when_building() -> None:
    text = TINY.replace("attack_grade: trained", "attack_grade: expert")
    encounter = parse_presentation_script(text, "generic").encounters[0]
    with pytest.raises(ValueError, match="illegal"):
        encounter_spec(tiny_catalog(), CHARACTER_RULES, encounter, MAX_THREATS)


def test_shipped_generic_script_resolves_against_generic_catalog() -> None:
    rules, encounters = load_yaml("rules.yaml"), load_yaml("encounters.yaml")
    catalog = build_catalog(rules, load_yaml("generic_threats.yaml"), encounters)
    assert isinstance(encounters, dict)
    character_rules = parse_sampling_settings(encounters["sampling"], rules).character_rules
    script = parse_presentation_script(CONFIG_TEXT, "generic")
    keys = [encounter.key for encounter in script.encounters]
    assert keys == ["balanced_but_deadly", "clearly_easy", "near_certain_tpk"]
    for encounter in script.encounters:
        assert encounter_spec(catalog, character_rules, encounter, MAX_THREATS).party


def test_shipped_real_script_names_only_sampleable_ids() -> None:
    # The real catalog is never in the repo (docs/adr/0001); check the ids against the
    # sampler's exclusion list instead, so a scripted threat is one the model was trained on.
    encounters = load_yaml("encounters.yaml")
    assert isinstance(encounters, dict)
    excluded = set(encounters["excluded_threats"])
    script = parse_presentation_script(CONFIG_TEXT, "real")
    ids = {threat_id for encounter in script.encounters for threat_id, _ in encounter.threats}
    assert ids and not ids & excluded
    assert len(script.encounters) == 3
