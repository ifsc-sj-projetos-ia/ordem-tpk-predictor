"""Compact cards for the party and the threats: the few numbers a GM checks at a glance."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.demo.labels import CLASS_LABELS, PROTECTION_LABELS, WEAPON_LABELS, label
from ordem_tpk.rules.agents import AgentBuild, build_agent


@dataclass(frozen=True)
class Card:
    """A heading and up to a few short lines."""

    heading: str
    lines: tuple[str, ...]


def agent_card(catalog: Catalog, build: AgentBuild) -> Card:
    """Class and NEX, then PV and Defesa as the simulator computes them, then the gear.

    ``agent_card(catalog, spec.party[0]).heading == "Combatente · NEX 15%"``
    """
    agent = build_agent(build, catalog.nex_levels, catalog.defense_base)
    gear = label(WEAPON_LABELS, build.weapon.name)
    if build.protection is not None:
        gear += f" + {label(PROTECTION_LABELS, build.protection.name).lower()}"
    return Card(
        f"{label(CLASS_LABELS, build.class_rules.name)} · NEX {build.nex}%",
        (f"PV {agent.max_hit_points} · Defesa {agent.defense}", gear),
    )


def threat_cards(
    catalog: Catalog, threats: Sequence[tuple[str, int]], display_names: Mapping[str, str]
) -> list[Card]:
    """One card per threat kind with its count and VD; never a stat block (docs/adr/0001).

    ``threat_cards(catalog, (("generic_vd_60", 1),), names)[0].heading``
    """
    return [
        Card(
            f"{count}× {display_names.get(threat_id, threat_id)}",
            (f"VD {catalog.threats[threat_id].challenge_value}",),
        )
        for threat_id, count in threats
    ]
