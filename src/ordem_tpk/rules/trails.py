"""Class trails as typed effects (configs/trails.yaml, docs/adr/0009).

A trail gives powers at NEX 10, 40, 65 and 99; each power is a list of effects of a short
``kind`` vocabulary. These are the plain types; ``trail_build`` applies the passive ones to a
fresh agent and ``effort_budget`` spends PE on the paid ones during a turn.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from ordem_tpk.rules.being import Being

# The weapon an agent carries is its favorite: the simulator gives each agent one weapon.
FAVORITE_WEAPON = "favorite_weapon"
# Skills a trail needs trained to be picked: Médico de Campo needs Medicine (rulebook p. 31).
TRAIL_REQUIRED_SKILLS = {"field_medic": "medicine"}


@dataclass(frozen=True)
class TrailEffect:
    """One typed effect of a trail power, active from ``from_nex`` (rulebook p. 24-35).

    ``params`` holds the kind's own fields (value, dice, attribute...), already validated by
    the catalog parser. ``TrailEffect("threat_range_bonus", 10, {"value": 2}).number("value")``
    """

    kind: str
    from_nex: int
    params: Mapping[str, Any] = field(default_factory=dict)
    cost: int = 0
    action: str = "passive"
    frequency: str = "always"
    to: str = "self"
    lasts: str = "instant"
    condition: str | None = None
    effect_id: str | None = None

    def number(self, key: str) -> int:
        """The int field ``key`` of the kind, 0 when absent.

        >>> TrailEffect("defense_bonus", 99, {"value": 5}).number("value")
        5
        """
        return int(self.params.get(key, 0))


@dataclass(frozen=True)
class TrailPower:
    """A trail power at its NEX; ``modeled`` False = no effect in a mapless simulator."""

    power_id: str
    nex: int
    modeled: bool
    effects: tuple[TrailEffect, ...] = ()


@dataclass(frozen=True)
class TrailRitual:
    """A ritual form a trail teaches (``trail_rituals`` in configs/trails.yaml)."""

    ritual_id: str
    circle: int
    cost: int
    form: str | None = None
    # Weapon buff rituals (Amaldiçoar Arma): (dice, sides) added to the weapon's damage.
    extra_damage: tuple[int, int] | None = None
    params: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class Trail:
    """One class trail: its powers in NEX order and the ritual forms it teaches."""

    trail_id: str
    class_name: str
    powers: tuple[TrailPower, ...]
    rituals: tuple[TrailRitual, ...] = ()

    @property
    def playable(self) -> bool:
        """Whether any power changes combat math, so the sampler may draw the trail.

        >>> Trail("technician", "specialist", (TrailPower("tinker", 10, False),)).playable
        False
        """
        return any(power.modeled and power.effects for power in self.powers)

    def effects_at(self, nex: int) -> tuple[TrailEffect, ...]:
        """Every effect an agent of this trail has at ``nex``.

        ``annihilator.effects_at(40)`` -> the favorite weapon and secret technique effects.
        """
        return tuple(
            effect
            for power in self.powers
            if power.modeled and power.nex <= nex
            for effect in power.effects
            if effect.from_nex <= nex
        )


@dataclass(frozen=True)
class ClassPower:
    """A class power with combat numbers (configs/powers.yaml ``class_powers``), its effects
    in the trails vocabulary and its prerequisites (rulebook p. 25-26, 29-30, 33-34)."""

    power_id: str
    effects: tuple[TrailEffect, ...]
    from_nex: int = 0
    min_attributes: Mapping[str, int] = field(default_factory=dict)
    trained: tuple[str, ...] = ()
    requires: tuple[str, ...] = ()

    def allowed(
        self,
        nex: int,
        attributes: Mapping[str, int],
        trained: Collection[str],
        held: Collection[str],
    ) -> bool:
        """Whether an agent with these numbers, trained skills and other powers may take it.

        >>> ClassPower("heavy_blow", ()).allowed(15, {}, (), ())
        True
        """
        return (
            nex >= self.from_nex
            and all(attributes.get(name, 0) >= low for name, low in self.min_attributes.items())
            and set(self.trained) <= set(trained)
            and set(self.requires) <= set(held)
        )

    def as_trail_power(self) -> TrailPower:
        """The power in the trail shape, so the trail machinery applies and plays it.

        >>> ClassPower("heavy_blow", ()).as_trail_power().modeled
        True
        """
        return TrailPower(self.power_id, self.from_nex, True, self.effects)


@dataclass
class TrailState:
    """What one being's trail tracks during a combat; fresh with every fresh being."""

    # PE spent in the current turn, against the PE limit (rulebook p. 23).
    spent: int = 0
    # Effect keys used this round (once_per_round) or this scene (scene buffs).
    used_this_round: set[str] = field(default_factory=set)
    used_this_scene: set[str] = field(default_factory=set)
    # Extra standard actions an ally granted for this being's next turn (Oficial Comandante).
    granted_actions: int = 0
    turns: int = 0
    temporary_effort: int = 0
    hurt_bonus: bool = False
    # Defense this being lent with Resgate (being, amount), taken back at its next turn.
    lent_defense: list[tuple["Being", int]] = field(default_factory=list)
    # Embaralhar's copies left on this being and the Defense each one is worth (p. 131).
    images: int = 0
    image_defense: int = 0


def category_reduction(trail: "Trail | None", nex: int) -> int:
    """How many categories the favorite weapon drops at ``nex``; a later power replaces the
    earlier one, so the largest counts (rulebook p. 26).

    >>> category_reduction(None, 99)
    0
    """
    if trail is None:
        return 0
    reductions = [
        e.number("value") for e in trail.effects_at(nex) if e.kind == "category_reduction"
    ]
    return max(reductions, default=0)
