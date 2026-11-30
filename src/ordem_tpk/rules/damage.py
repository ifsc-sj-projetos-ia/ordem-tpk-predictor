"""Damage rolls and how resistance, vulnerability and immunity change them."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from random import Random

from ordem_tpk.rules.dice import roll_dice_sum


@dataclass(frozen=True)
class DamageComponent:
    """One damage term of an attack, e.g. ``1d6+5 slashing``."""

    dice: int
    sides: int
    bonus: int
    damage_type: str
    # Extra dice from outside the weapon do not multiply on a critical (rulebook p. 82).
    multiplies: bool = True

    @property
    def average(self) -> float:
        """Expected value of the roll.

        >>> DamageComponent(1, 6, 5, "slashing").average
        8.5
        """
        return self.dice * (self.sides + 1) / 2 + self.bonus


@dataclass(frozen=True)
class DamageDefenses:
    """A being's damage modifiers by damage type."""

    resistances: Mapping[str, int] = field(default_factory=dict)
    vulnerabilities: frozenset[str] = frozenset()
    immunities: frozenset[str] = frozenset()
    # Immunities an aimed shot ignores (Corpo Fechado, rulebook p. 211).
    aimed_ignores: frozenset[str] = frozenset()


def roll_component(rng: Random, component: DamageComponent, critical_multiplier: int = 1) -> int:
    """Roll one damage component; a critical multiplies only its dice (rulebook p. 82).

    >>> 5 <= roll_component(Random(1), DamageComponent(1, 8, 3, "slashing"), 2) <= 19
    True
    """
    multiplier = critical_multiplier if component.multiplies else 1
    dice_total = roll_dice_sum(rng, component.dice * multiplier, component.sides)
    return dice_total + component.bonus


def total_damage_taken(amounts: Iterable[tuple[str, float]], defenses: DamageDefenses) -> float:
    """Damage suffered from several rolled parts: parts of one type add up before the
    defenses, so a resistance counts once per type, not once per part (rulebook p. 180).

    >>> total_damage_taken([("slashing", 6), ("slashing", 4)], DamageDefenses({"slashing": 5}))
    5.0
    """
    by_type: dict[str, float] = {}
    for damage_type, amount in amounts:
        by_type[damage_type] = by_type.get(damage_type, 0) + amount
    return sum(average_damage_taken(amount, kind, defenses) for kind, amount in by_type.items())


def damage_taken(amount: int, damage_type: str, defenses: DamageDefenses) -> int:
    """Final damage after immunity, vulnerability and resistance (rulebook p. 180).

    The rulebook does not order vulnerability and resistance; vulnerability doubles the
    incoming damage first, then resistance reduces what is suffered.

    >>> damage_taken(8, "slashing", DamageDefenses(resistances={"slashing": 5}))
    3
    """
    return int(average_damage_taken(amount, damage_type, defenses))


def average_damage_taken(amount: float, damage_type: str, defenses: DamageDefenses) -> float:
    """Same rule as ``damage_taken`` for a fractional amount, such as an average roll.

    >>> average_damage_taken(8.5, "slashing", DamageDefenses(resistances={"slashing": 5}))
    3.5
    """
    if damage_type in defenses.immunities:
        return 0.0
    if damage_type in defenses.vulnerabilities:
        amount *= 2
    return max(amount - defenses.resistances.get(damage_type, 0), 0.0)
