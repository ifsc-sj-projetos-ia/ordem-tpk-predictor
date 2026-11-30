import pytest

from ordem_tpk.rules.damage import (
    DamageComponent,
    DamageDefenses,
    damage_taken,
    roll_component,
    total_damage_taken,
)
from tests.fakes import ScriptedRandom


def test_extra_dice_do_not_multiply_on_a_critical() -> None:
    # p. 82: only the weapon's dice multiply; an explosive round's 2d6 stays 2d6.
    explosive = DamageComponent(2, 6, 0, "ballistic", multiplies=False)
    assert roll_component(ScriptedRandom([3, 4]), explosive, critical_multiplier=3) == 7


def test_resistance_counts_once_per_damage_type() -> None:
    defenses = DamageDefenses(resistances={"ballistic": 5})
    parts = [("ballistic", 6.0), ("ballistic", 4.0), ("fire", 3.0)]
    assert total_damage_taken(parts, defenses) == 5 + 3


SWORD_STR_2 = DamageComponent(dice=1, sides=8, bonus=2, damage_type="slashing")


def test_roll_component_adds_flat_bonus() -> None:
    # p. 82: Strength 2 with a sword deals 1d8+2.
    assert roll_component(ScriptedRandom([5]), SWORD_STR_2) == 7


def test_critical_multiplies_only_the_dice() -> None:
    # p. 64: 1d8+3 becomes 2d8+3 on a x2 critical.
    component = DamageComponent(dice=1, sides=8, bonus=3, damage_type="slashing")
    assert roll_component(ScriptedRandom([6, 2]), component, critical_multiplier=2) == 11


def test_average_of_multi_dice_component() -> None:
    assert DamageComponent(2, 6, 5, "impact").average == 12.0


@pytest.mark.parametrize(
    ("amount", "damage_type", "defenses", "expected"),
    [
        (8, "slashing", DamageDefenses(resistances={"slashing": 5}), 3),  # p. 180 RD example
        (3, "slashing", DamageDefenses(resistances={"slashing": 5}), 0),  # no negative damage
        (8, "fire", DamageDefenses(resistances={"slashing": 5}), 8),  # other types unaffected
        (15, "energy", DamageDefenses(vulnerabilities=frozenset({"energy"})), 30),  # p. 180
        (15, "fire", DamageDefenses(immunities=frozenset({"fire"})), 0),  # p. 180
        (10, "death", DamageDefenses({"death": 4}, frozenset({"death"})), 16),
    ],
)
def test_damage_taken_applies_defenses(
    amount: int, damage_type: str, defenses: DamageDefenses, expected: int
) -> None:
    assert damage_taken(amount, damage_type, defenses) == expected
