"""The scripted encounters of the presentation, read from configs/presentation.yaml.

The config keeps one list per catalog ("real" and "generic") so the page always has a story
for the catalog that is active: the real one on the author's machine, the generic one anywhere
else (docs/adr/0004). Real threats are referenced by id only (docs/adr/0001).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import yaml

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.dataset.settings import CharacterRules
from ordem_tpk.demo.encounter_form import encounter_from_form, threat_lineup
from ordem_tpk.demo.party_form import AgentChoice

CATALOG_KINDS = ("real", "generic")
AGENT_FIELDS = ("class", "nex", "attributes", "weapon", "protection", "attack_grade")


@dataclass(frozen=True)
class ScriptedEncounter:
    """One scripted encounter: title, opening and closing lines, party and threat counts."""

    key: str
    title: str
    story: str
    takeaway: str
    party: tuple[AgentChoice, ...]
    threats: tuple[tuple[str, int], ...]


@dataclass(frozen=True)
class PresentationScript:
    """The encounters for the active catalog plus the live Monte Carlo settings."""

    simulations: int
    seed: int
    encounters: tuple[ScriptedEncounter, ...]


def catalog_kind(is_real: bool) -> str:
    """Which encounter list of the config applies.

    >>> catalog_kind(True), catalog_kind(False)
    ('real', 'generic')
    """
    return "real" if is_real else "generic"


def parse_presentation_script(text: str, kind: str) -> PresentationScript:
    """Parse the config text and keep the encounters of catalog ``kind``.

    ``parse_presentation_script(Path("configs/presentation.yaml").read_text(), "generic")``
    """
    if kind not in CATALOG_KINDS:
        raise ValueError(f"catalog kind {kind!r} is unknown; expected one of {CATALOG_KINDS}")
    document = yaml.safe_load(text)
    if not isinstance(document, dict):
        raise ValueError(f"presentation config must be a mapping, got {document!r}")
    entries = _mapping(document, "encounters").get(kind)
    if not isinstance(entries, list) or not entries:
        raise ValueError(f"encounters.{kind} must be a non-empty list, got {entries!r}")
    return PresentationScript(
        simulations=_positive_int(document, "simulations"),
        seed=_positive_int(document, "seed"),
        encounters=tuple(_encounter(entry) for entry in entries),
    )


def encounter_spec(
    catalog: Catalog, rules: CharacterRules, encounter: ScriptedEncounter, max_threats: int
) -> EncounterSpec:
    """The simulator's encounter; ValueError when an agent is illegal or a threat unknown.

    ``encounter_spec(context.catalog, rules, script.encounters[0], settings.max_threats)``
    """
    lineup = threat_lineup(catalog, dict(encounter.threats))
    return encounter_from_form(catalog, rules, encounter.party, lineup, max_threats)


def _encounter(entry: object) -> ScriptedEncounter:
    if not isinstance(entry, dict):
        raise ValueError(f"each scripted encounter must be a mapping, got {entry!r}")
    party = entry.get("party")
    if not isinstance(party, list) or not party:
        raise ValueError(f"encounter party must be a non-empty list of agents, got {party!r}")
    threats = _mapping(entry, "threats")
    return ScriptedEncounter(
        key=str(entry.get("key", "")),
        title=str(entry.get("title", "")),
        story=str(entry.get("story", "")),
        takeaway=str(entry.get("takeaway", "")),
        party=tuple(_agent(agent) for agent in party),
        threats=tuple((str(threat_id), int(count)) for threat_id, count in threats.items()),
    )


def _agent(agent: object) -> AgentChoice:
    if not isinstance(agent, dict) or set(agent) != set(AGENT_FIELDS):
        raise ValueError(f"agent must be a mapping with exactly {AGENT_FIELDS}, got {agent!r}")
    protection = agent["protection"]
    return AgentChoice(
        class_name=str(agent["class"]),
        nex=int(agent["nex"]),
        attributes={str(name): int(value) for name, value in _mapping(agent, "attributes").items()},
        weapon_name=str(agent["weapon"]),
        protection_name=None if protection is None else str(protection),
        attack_grade=str(agent["attack_grade"]),
    )


def _mapping(section: Mapping[str, Any], key: str) -> Mapping[Any, Any]:
    value = section.get(key)
    if not isinstance(value, dict):
        raise ValueError(f"{key} must be a mapping, got {value!r}")
    return value


def _positive_int(section: Mapping[str, Any], key: str) -> int:
    value = section.get(key)
    if not isinstance(value, int) or isinstance(value, bool) or value < 1:
        raise ValueError(f"{key} must be an int >= 1, got {value!r}")
    return value
