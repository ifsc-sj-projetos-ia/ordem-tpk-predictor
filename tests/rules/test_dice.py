from random import Random

import pytest

from ordem_tpk.rules.dice import DicePool, dice_pool, roll_dice_sum, roll_test
from tests.fakes import ScriptedRandom


@pytest.mark.parametrize(
    ("attribute", "modifier", "expected"),
    [
        (3, 0, DicePool(3, keep_highest=True)),  # p. 9: one die per point
        (1, 0, DicePool(1, keep_highest=True)),
        (0, 0, DicePool(2, keep_highest=False)),  # p. 14: attribute 0 rolls 2, keeps lowest
        (2, 1, DicePool(3, keep_highest=True)),  # p. 11: +O adds a die
        (1, -2, DicePool(3, keep_highest=False)),  # p. 11: below 1 die flips to lowest
        (2, -1, DicePool(1, keep_highest=True)),
        (0, -1, DicePool(3, keep_highest=False)),
    ],
)
def test_dice_pool_follows_rulebook(attribute: int, modifier: int, expected: DicePool) -> None:
    assert dice_pool(attribute, modifier) == expected


def test_roll_test_keeps_highest_face_and_adds_bonus() -> None:
    # Bianca's example, p. 10: Agility 2 rolls 9 and 16, trained +5 -> 21.
    roll = roll_test(ScriptedRandom([9, 16]), attribute=2, bonus=5)
    assert (roll.kept_face, roll.total) == (16, 21)


def test_roll_test_with_zero_attribute_keeps_lowest_face() -> None:
    roll = roll_test(ScriptedRandom([18, 4]), attribute=0, bonus=0)
    assert roll.kept_face == 4


@pytest.mark.parametrize("attribute", [-1, -2])
def test_dice_pool_rejects_negative_attribute(attribute: int) -> None:
    # Regression: printed -2O was read as 4d20 keep lowest; it is attribute 0 (p. 14) and the
    # catalog parser normalises it, so a negative attribute reaching the dice is a bug.
    with pytest.raises(ValueError, match=rf"attribute must be an int >= 0.*got {attribute}"):
        dice_pool(attribute)


def test_roll_dice_sum_adds_every_die() -> None:
    assert roll_dice_sum(ScriptedRandom([3, 5, 6]), count=3, sides=6) == 14


def test_roll_test_is_repeatable_with_same_seed() -> None:
    first = [roll_test(Random(7), 3, 5) for _ in range(5)]
    second = [roll_test(Random(7), 3, 5) for _ in range(5)]
    assert first == second
