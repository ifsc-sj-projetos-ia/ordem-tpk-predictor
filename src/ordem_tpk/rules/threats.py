"""Threat stat blocks and fresh combat instances of them (rulebook ch. 7)."""

from dataclasses import dataclass, field

from ordem_tpk.rules.being import Attack, Being, CheckBonus, DisturbingPresence, Side
from ordem_tpk.rules.damage import DamageDefenses


@dataclass(frozen=True)
class ThreatSpec:
    """A threat's printed stat block, reduced to what the simulator models."""

    threat_id: str
    challenge_value: int
    defense: int
    hit_points: int
    initiative: CheckBonus
    fortitude: CheckBonus
    attacks: tuple[Attack, ...]
    defenses: DamageDefenses
    reflexes: CheckBonus = field(kw_only=True)
    will: CheckBonus = field(kw_only=True)
    # The creature's element (rulebook p. 118); None for a person or a generic threat.
    element: str | None = field(default=None, kw_only=True)
    # Paranormal creatures only (rulebook p. 180); people, animals and generic threats: None.
    disturbing_presence: DisturbingPresence | None = field(default=None, kw_only=True)


def spawn_threat(spec: ThreatSpec, instance: int = 1) -> Being:
    """A fresh threat at full HP; ``instance`` tells apart several copies in one encounter.

    ``spawn_threat(blood_zombie, instance=2).name == "blood_zombie#2"``
    """
    return Being(
        name=f"{spec.threat_id}#{instance}",
        side=Side.THREATS,
        defense=spec.defense,
        max_hit_points=spec.hit_points,
        attacks=spec.attacks,
        initiative=spec.initiative,
        fortitude=spec.fortitude,
        defenses=spec.defenses,
        reflexes=spec.reflexes,
        will=spec.will,
        element=spec.element,
        disturbing_presence=spec.disturbing_presence,
    )
