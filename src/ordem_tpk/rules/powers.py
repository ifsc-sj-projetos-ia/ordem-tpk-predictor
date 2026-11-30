"""Class powers that grow with NEX: effort points and the combatant's Ataque Especial.

The class-wide numbers come from configs/rules.yaml and configs/powers.yaml (docs/adr/0008);
``agent_powers`` resolves them for one agent at one NEX.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class AttackBoost:
    """One step of the combatant's Ataque Especial: ``cost`` PE for +``bonus`` on the attack
    test or on the damage roll (rulebook p. 24)."""

    from_nex: int
    cost: int
    bonus: int


@dataclass(frozen=True)
class ClassPowers:
    """A class's power progression, before any NEX is chosen; the default has no powers."""

    effort_initial: int = 0
    effort_per_level: int = 0
    special_attack: tuple[AttackBoost, ...] = ()
    # (from_nex, PE limit per turn) in ascending NEX (rulebook p. 23).
    effort_limits: tuple[tuple[int, int], ...] = ()


@dataclass(frozen=True)
class Powers:
    """What one agent can spend in combat; threats keep the empty default."""

    max_effort_points: int = 0
    effort_limit: int = 0
    special_attack: tuple[AttackBoost, ...] = ()


def effort_limit_at(limits: Sequence[tuple[int, int]], nex: int) -> int:
    """The PE limit per turn at ``nex``: the last step whose NEX is reached, else 0.

    >>> effort_limit_at([(5, 1), (10, 2)], 15)
    2
    """
    reached = [limit for from_nex, limit in limits if nex >= from_nex]
    return reached[-1] if reached else 0


def agent_powers(
    powers: ClassPowers, nex: int, levels_after_first: int, attributes: Mapping[str, int]
) -> Powers:
    """The powers of an agent at ``nex``: PE = initial + Presence, then per level + Presence
    (rulebook p. 25, 29, 33), and the Ataque Especial steps already reached.

    >>> agent_powers(ClassPowers(2, 2), 10, 1, {"presence": 1}).max_effort_points
    6
    """
    presence = attributes["presence"]
    effort = powers.effort_initial + presence
    effort += levels_after_first * (powers.effort_per_level + presence)
    return Powers(
        max_effort_points=effort,
        effort_limit=effort_limit_at(powers.effort_limits, nex),
        special_attack=tuple(step for step in powers.special_attack if nex >= step.from_nex),
    )
