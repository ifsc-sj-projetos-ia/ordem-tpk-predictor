"""The project's configs (rules, powers, trails), parsed once for the tests that play trails."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml

from ordem_tpk.catalog.care import parse_care_rules
from ordem_tpk.catalog.parsing import build_catalog
from ordem_tpk.catalog.trails import parse_trails
from ordem_tpk.rules.agents import AgentBuild, build_agent
from ordem_tpk.rules.being import Attack, Being, CheckBonus
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from ordem_tpk.rules.threats import ThreatSpec, spawn_threat
from ordem_tpk.rules.trails import Trail

CONFIGS = Path(__file__).parents[1] / "configs"


def _read(name: str) -> Any:
    return yaml.safe_load((CONFIGS / name).read_text(encoding="utf-8"))


TRAILS = parse_trails(_read("trails.yaml"))
CATALOG = build_catalog(
    _read("rules.yaml"),
    _read("generic_threats.yaml"),
    _read("encounters.yaml"),
    _read("powers.yaml"),
    _read("trails.yaml"),
)
# SAN and healing of configs/sanity.yaml and configs/rules.yaml first_aid.
CARE = parse_care_rules(_read("rules.yaml"), _read("sanity.yaml"))
ATTRIBUTES = {"agility": 3, "strength": 5, "intellect": 2, "presence": 4, "vigor": 3}
HARMLESS = Attack("nibble", 1, CheckBonus(1, -100), (DamageComponent(1, 1, 0, "blood"),))
# Kerberos's printed defenses (rulebook p. 194), a harmless attack and HP that never run out.
KERBEROS_LIKE = ThreatSpec(
    "kerberos_like",
    340,
    46,
    100_000,
    CheckBonus(4, 15),
    CheckBonus(5, 25),
    (HARMLESS,),
    DamageDefenses(resistances={"ballistic": 20, "impact": 20, "piercing": 20, "blood": 20}),
    reflexes=CheckBonus(4, 20),
    will=CheckBonus(3, 15),
)


def trail(class_name: str, trail_id: str) -> Trail:
    """One project trail: ``trail("combatant", "annihilator").powers[0].power_id``."""
    return TRAILS[class_name][trail_id]


def trail_agent(
    class_name: str, trail_id: str | None, nex: int, weapon: str, **build: Any
) -> Being:
    """A fresh agent of the project rules with that trail (None = no trail).

    ``trail_agent("combatant", "annihilator", 99, "katana", grades={"melee": 15})``
    """
    chosen = None if trail_id is None else trail(class_name, trail_id)
    fields: dict[str, Any] = {"attributes": ATTRIBUTES, "protection": None, "grades": {}}
    fields.update(build)
    spec = AgentBuild(
        name=f"{trail_id}",
        class_rules=CATALOG.classes[class_name],
        nex=nex,
        weapon=CATALOG.weapons[weapon],
        trail=chosen,
        **fields,
    )
    return build_agent(spec, CATALOG.nex_levels)


def dummy(defense: int = 0, hit_points: int = 100_000, instance: int = 1) -> Being:
    """A harmless threat that any attack hits at Defense 0 and that never falls.

    ``dummy().hit_points == 100_000``
    """
    spec = replace(KERBEROS_LIKE, defense=defense, hit_points=hit_points, defenses=DamageDefenses())
    return spawn_threat(spec, instance)
