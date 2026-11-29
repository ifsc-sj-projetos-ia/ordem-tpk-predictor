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
        (-1, 0, DicePool(3, keep_highest=False)),  # printed -1O: 1 die with a -2 die penalty
        (-2, 0, DicePool(4, keep_highest=False)),  # printed -2O: 1 die with a -3 die penalty
        (-2, 1, DicePool(3, keep_highest=False)),
        (-2, 4, DicePool(2, keep_highest=True)),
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


def test_roll_test_with_negative_printed_dice_keeps_lowest_of_four() -> None:
    # Regression: -2O used to roll a single die kept high, better than attribute 0.
    roll = roll_test(ScriptedRandom([18, 15, 3, 12]), attribute=-2, bonus=0)
    assert roll.kept_face == 3


def test_roll_dice_sum_adds_every_die() -> None:
    assert roll_dice_sum(ScriptedRandom([3, 5, 6]), count=3, sides=6) == 14


def test_roll_test_is_repeatable_with_same_seed() -> None:
    first = [roll_test(Random(7), 3, 5) for _ in range(5)]
    second = [roll_test(Random(7), 3, 5) for _ in range(5)]
    assert first == second
