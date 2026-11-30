"""Ready-made parties and threat scenarios (configs/presets/), in the adventure sheet format.

Parties are the publisher's characters with the wiki portrait of each agent (docs/adr/0006),
marked iconic; the parser still reads a party without the mark or portraits. Each scenario
has a generic version (generic_vd_* ids, publishable) and a real version (real threat ids only;
the stat blocks stay in the local catalog, docs/adr/0001).
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.demo.encounter_form import threat_lineup
from ordem_tpk.sheets.sheet import AgentSheet, parse_party

GENERIC_VERSION, REAL_VERSION = "generic", "real"
SCENARIO_VERSIONS = (GENERIC_VERSION, REAL_VERSION)


@dataclass(frozen=True)
class PartyPreset:
    """A ready-made party: id, Portuguese label, its sheets and, for an iconic party, the
    portrait path of each agent (None where it has none)."""

    preset_id: str
    label: str
    agents: tuple[AgentSheet, ...]
    iconic: bool = False
    portraits: tuple[str | None, ...] = ()


@dataclass(frozen=True)
class ScenarioPreset:
    """A ready-made threat line-up per catalog version: ``version -> threat id -> count``."""

    scenario_id: str
    label: str
    description: str
    threats: Mapping[str, Mapping[str, int]]


def _entries(document: object, key: str) -> list[dict[str, Any]]:
    entries = document.get(key) if isinstance(document, dict) else None
    if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
        raise ValueError(f"preset file must have a '{key}' list of mappings, got {document!r}")
    return entries


def _text(entry: Mapping[str, Any], key: str) -> str:
    value = entry.get(key)
    if not isinstance(value, str) or not value:
        raise ValueError(
            f"preset {entry.get('id')!r} needs a non-empty text {key!r}, got {value!r}"
        )
    return value


def parse_party_presets(document: object) -> tuple[PartyPreset, ...]:
    """Every party of configs/presets/parties.yaml; sheets are parsed like a party file.

    ``parse_party_presets(yaml.safe_load(text))[0].agents[0].class_name``
    """
    return tuple(_party_preset(entry) for entry in _entries(document, "parties"))


def _party_preset(entry: Mapping[str, Any]) -> PartyPreset:
    agents = entry.get("agents")
    rows = agents if isinstance(agents, list) else []
    # A portrait is preset display data, not part of the adventure sheet format.
    portraits = tuple(row.get("portrait") if isinstance(row, dict) else None for row in rows)
    if not all(portrait is None or isinstance(portrait, str) for portrait in portraits):
        raise ValueError(
            f"preset {entry.get('id')!r} portraits must be text paths, got {portraits!r}"
        )
    sheets = [_without_portrait(row) for row in rows] if isinstance(agents, list) else agents
    return PartyPreset(
        _text(entry, "id"),
        _text(entry, "label"),
        parse_party(sheets),
        iconic=entry.get("iconic") is True,
        portraits=portraits if any(portraits) else (),
    )


def _without_portrait(row: object) -> object:
    if not isinstance(row, dict):
        return row
    return {key: value for key, value in row.items() if key != "portrait"}


def parse_scenario_presets(document: object) -> tuple[ScenarioPreset, ...]:
    """Every scenario of configs/presets/scenarios.yaml, with both catalog versions.

    ``parse_scenario_presets(yaml.safe_load(text))[0].threats["generic"]``
    """
    return tuple(
        ScenarioPreset(
            _text(entry, "id"),
            _text(entry, "label"),
            _text(entry, "description"),
            _scenario_threats(entry),
        )
        for entry in _entries(document, "scenarios")
    )


def _scenario_threats(entry: Mapping[str, Any]) -> dict[str, dict[str, int]]:
    threats = entry.get("threats")
    if not isinstance(threats, dict) or set(threats) != set(SCENARIO_VERSIONS):
        raise ValueError(
            f"scenario {entry.get('id')!r} needs threats for exactly {list(SCENARIO_VERSIONS)}, "
            f"got {threats!r}"
        )
    return {version: _counts(entry, threats[version]) for version in SCENARIO_VERSIONS}


def _counts(entry: Mapping[str, Any], counts: object) -> dict[str, int]:
    if (
        not isinstance(counts, dict)
        or not counts
        or not all(isinstance(count, int) and count >= 1 for count in counts.values())
    ):
        raise ValueError(
            f"scenario {entry.get('id')!r} threats must map ids to counts >= 1, got {counts!r}"
        )
    return {str(threat_id): count for threat_id, count in counts.items()}


def catalog_version(is_real: bool) -> str:
    """The scenario version that matches the active catalog.

    >>> catalog_version(False)
    'generic'
    """
    return REAL_VERSION if is_real else GENERIC_VERSION


def scenario_lineup(catalog: Catalog, scenario: ScenarioPreset, version: str) -> tuple[str, ...]:
    """The threat ids of ``scenario`` in ``version``, each repeated by its count.

    ``scenario_lineup(catalog, horde, "generic") == ("generic_vd_10",) * 6``
    """
    if version not in scenario.threats:
        raise ValueError(
            f"unknown scenario version {version!r}; expected one of {SCENARIO_VERSIONS}"
        )
    return threat_lineup(catalog, scenario.threats[version])
