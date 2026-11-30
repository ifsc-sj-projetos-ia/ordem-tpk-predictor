"""Hex rituals: one enemy weakened for the scene (rulebook p. 129, 132, 310-311)."""

from random import Random

import pytest

from ordem_tpk.rules.attack import expected_damage
from ordem_tpk.rules.being import Attack, Being, CheckBonus, Side
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from ordem_tpk.rules.effort_budget import start_turn
from ordem_tpk.rules.powers import DamageRitual, Hex, HexRitual, Powers
from ordem_tpk.rules.ritual_hexes import cast_hex, hex_candidates, hex_gain, hexed_copy

CLAWS = Attack("claws", 2, CheckBonus(3, 15), (DamageComponent(2, 10, 10, "slashing"),))
AXE = Attack("axe", 1, CheckBonus(2, 10), (DamageComponent(1, 12, 4, "slashing"),))
SPIRALS = HexRitual("spirals", "basic", 1, 5, 1, "none", Hex(attack_dice=1), element="death")
DEEP_SPIRALS = HexRitual("spirals", "discente", 2, 25, 3, "none", Hex(attack_dice=2))
FATIGUED = Hex(attack_dice=1, physical_save_dice=1, defense=-2)
WITHER = HexRitual("wither", "basic", 1, 5, 1, "fortitude", FATIGUED, Hex(defense=-2))
POKE = DamageRitual("poke", 1, 5, 1, DamageComponent(1, 4, 0, "energy"), "fortitude")


def being(side: Side, attack: Attack, *, save: int = 0, powers: Powers | None = None) -> Being:
    check = CheckBonus(2, save)
    return Being(
        side.value, side, 20, 300, (attack,), check, check, reflexes=check, will=check,
        powers=powers or Powers(),
    )  # fmt: skip


def caster(*hexes: HexRitual, limit: int = 10) -> Being:
    powers = Powers(50, limit, rituals=(POKE,), hex_rituals=hexes, ritual_dc=20)
    return being(Side.PARTY, AXE, powers=powers)


def test_hexed_copy_takes_attack_and_save_dice_and_defense() -> None:
    brute = being(Side.THREATS, CLAWS)
    hexed = hexed_copy(brute, FATIGUED)
    assert (hexed.attacks[0].check, hexed.fortitude, hexed.reflexes, hexed.will) == (
        CheckBonus(2, 15),
        CheckBonus(1, 0),
        CheckBonus(1, 0),
        CheckBonus(2, 0),
    )
    assert (hexed.defense, brute.defense) == (18, 20)


def test_dice_never_go_below_zero() -> None:
    brute = being(Side.THREATS, Attack("bite", 1, CheckBonus(1, 5), CLAWS.damage))
    assert hexed_copy(brute, Hex(attack_dice=2)).attacks[0].check.dice == 0


def test_gain_without_a_save_is_the_damage_kept_off_the_party() -> None:
    occultist, fighter, brute = caster(SPIRALS), being(Side.PARTY, AXE), being(Side.THREATS, CLAWS)
    weaker = hexed_copy(brute, SPIRALS.on_fail).attacks[0]
    kept = expected_damage(CLAWS, 20, DamageDefenses()) - expected_damage(
        weaker, 20, DamageDefenses()
    )
    assert hex_gain(SPIRALS, 20, brute, [occultist, fighter]) == pytest.approx(kept)


def test_gain_with_a_save_weights_both_outcomes() -> None:
    party = [caster(WITHER), being(Side.PARTY, AXE)]
    sure_pass = being(Side.THREATS, CLAWS, save=100)
    vulnerable = HexRitual("v", "basic", 1, 5, 1, "none", Hex(defense=-2))
    assert hex_gain(WITHER, 20, sure_pass, party) == pytest.approx(
        hex_gain(vulnerable, 20, sure_pass, party)
    )
    sure_fail = being(Side.THREATS, CLAWS, save=-100)
    assert hex_gain(WITHER, 20, sure_fail, party) > hex_gain(WITHER, 20, sure_pass, party)


def test_cast_hex_keeps_the_outcome_once_per_scene() -> None:
    occultist, brute = caster(WITHER, SPIRALS), being(Side.THREATS, CLAWS, save=-100)
    cast_hex(Random(1), occultist, WITHER, brute)
    assert (brute.defense, brute.attacks[0].check.dice) == (18, 2)
    names = {hexed.ritual_id for hexed, _, _ in hex_candidates(occultist, [occultist], [brute])}
    assert names == {"spirals"}


def test_passed_save_takes_the_lighter_outcome() -> None:
    brute = being(Side.THREATS, CLAWS, save=100)
    cast_hex(Random(1), caster(WITHER), WITHER, brute)
    assert (brute.defense, brute.attacks[0].check.dice) == (18, 3)


def test_immune_element_and_advanced_forms_over_the_limit_are_skipped() -> None:
    occultist = caster(SPIRALS, DEEP_SPIRALS, limit=2)
    immune = being(Side.THREATS, CLAWS)
    immune.defenses = DamageDefenses(immunities=frozenset({"death"}))
    assert hex_candidates(occultist, [occultist], [immune]) == []
    plain = being(Side.THREATS, CLAWS)
    assert [h.form for h, _, _ in hex_candidates(occultist, [occultist], [plain])] == ["basic"]


def test_occultist_spends_its_action_hexing_a_brute() -> None:
    # Three rounds of a die off two 2d10+10 claws that need 15 on the d20 beat the axe.
    claws = Attack("claws", 2, CheckBonus(3, 5), CLAWS.damage)
    occultist, fighter, brute = caster(SPIRALS), being(Side.PARTY, AXE), being(Side.THREATS, claws)
    paid: list[int] = []
    order = [occultist, fighter, brute]
    actions = start_turn(occultist, order, lambda who, cost: paid.append(cost), Random(1))
    assert (actions, brute.attacks[0].check.dice, paid) == (0, 2, [1])


def test_no_hex_without_dice_for_the_save() -> None:
    occultist, brute = caster(SPIRALS), being(Side.THREATS, CLAWS)
    assert start_turn(occultist, [occultist, brute]) == 1
    assert brute.attacks[0].check.dice == 3
