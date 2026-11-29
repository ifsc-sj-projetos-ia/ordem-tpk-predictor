"""Dice rolls: d20 tests (keep highest/lowest) and damage dice sums."""

from dataclasses import dataclass
from random import Random

D20_SIDES = 20


@dataclass(frozen=True)
class DicePool:
    """How many d20 a test rolls and which one it keeps."""

    count: int
    keep_highest: bool


@dataclass(frozen=True)
class RollResult:
    """A resolved test: the kept d20 face and the final total with bonus."""

    kept_face: int
    total: int


def dice_pool(attribute: int, dice_modifier: int = 0) -> DicePool:
    """Resolve how many d20 a test rolls.

    One die per attribute point, keep the highest (rulebook p. 9). Attribute 0 rolls 2d20 and
    keeps the lowest (p. 14), which equals 1 die with a -1 die penalty. A penalty that would
    leave fewer than 1 die rolls that many dice as a bonus instead and keeps the lowest (p. 11).

    Attributes go from 0 up (p. 14); the "-2O" printed in stat blocks is how the book writes
    an attribute of 0 and is normalised when the catalog is parsed (catalog.parsing), so a
    negative attribute here is a bug and raises.

    >>> dice_pool(3)
    DicePool(count=3, keep_highest=True)
    >>> dice_pool(0)
    DicePool(count=2, keep_highest=False)
    """
    if attribute < 0:
        raise ValueError(
            f"attribute must be an int >= 0 (rulebook p. 14), got {attribute!r}; printed -2O "
            "dice mean attribute 0 and are normalised by catalog.parsing.parse_check"
        )
    base = max(attribute, 1)
    modifier = dice_modifier - (1 if attribute == 0 else 0)
    if base + modifier >= 1:
        return DicePool(count=base + modifier, keep_highest=True)
    return DicePool(count=base - modifier, keep_highest=False)


def roll_test(rng: Random, attribute: int, bonus: int, dice_modifier: int = 0) -> RollResult:
    """Roll a d20 test and return the kept face and the total.

    >>> roll_test(Random(1), attribute=2, bonus=5).total >= 6
    True
    """
    pool = dice_pool(attribute, dice_modifier)
    faces = [rng.randint(1, D20_SIDES) for _ in range(pool.count)]
    kept = max(faces) if pool.keep_highest else min(faces)
    return RollResult(kept_face=kept, total=kept + bonus)


def roll_dice_sum(rng: Random, count: int, sides: int) -> int:
    """Sum ``count`` dice of ``sides`` faces.

    >>> 2 <= roll_dice_sum(Random(1), count=2, sides=6) <= 12
    True
    """
    return sum(rng.randint(1, sides) for _ in range(count))
