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

    One die per attribute point, keep the highest (rulebook p. 9). A penalty that would leave
    fewer than 1 die rolls that many dice as a bonus instead and keeps the lowest (p. 11).
    Attribute 0 rolls 2d20 and keeps the lowest (p. 14), which equals 1 die with a -1 die
    penalty under the p. 11 rule.

    Stat blocks also print negative dice, such as a "-2O" save (p. 257, p. 268). The rulebook
    gives no explicit rule for them, so this extends p. 14 the same way: any attribute below
    1 is 1 die with a ``1 - attribute`` die penalty. One formula covers every case: with
    ``n = attribute + dice_modifier``, roll ``n`` and keep the highest when ``n >= 1``,
    otherwise roll ``2 - n`` and keep the lowest. So -1O rolls 3d20 and -2O rolls 4d20, both
    keeping the lowest; each step down stays strictly worse than the one above.

    >>> dice_pool(3)
    DicePool(count=3, keep_highest=True)
    >>> dice_pool(0)
    DicePool(count=2, keep_highest=False)
    >>> dice_pool(-2)
    DicePool(count=4, keep_highest=False)
    """
    count = attribute + dice_modifier
    if count >= 1:
        return DicePool(count=count, keep_highest=True)
    return DicePool(count=2 - count, keep_highest=False)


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
