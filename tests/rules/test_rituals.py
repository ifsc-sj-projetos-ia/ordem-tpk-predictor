"""Damage rituals, sustained rituals and the occultist's ritual policy (rulebook p. 119-132)."""

from dataclasses import replace
from random import Random

import pytest

from ordem_tpk.rules.being import Attack, Being, CheckBonus, Side, Status, SustainedRitual
from ordem_tpk.rules.combat import run_combat
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from ordem_tpk.rules.powers import ClassPowers, DamageRitual, Powers, agent_powers
from ordem_tpk.rules.rituals import (
    cast_ritual,
    element_dice,
    expected_ritual_damage,
    save_chance,
    save_check,
    tick_sustained,
)
from ordem_tpk.rules.tactics import choose_ritual, expected_turn_damage, plan_turn
from tests.fakes import ScriptedRandom

ZAP = DamageRitual("zap", 1, 5, 1, DamageComponent(2, 6, 0, "electricity"), "fortitude")
FLAY = DamageRitual("flay", 2, 25, 3, DamageComponent(6, 8, 0, "blood"), "fortitude")
BOIL = replace(
    FLAY,
    ritual_id="boil",
    circle=3,
    cost=6,
    damage=DamageComponent(4, 8, 0, "blood"),
    sustained=True,
)
BURST = DamageRitual(
    "burst", 4, 85, 10, DamageComponent(3, 10, 0, "energy"), "fortitude", times=10,
    area=True, hits_allies=True,
)  # fmt: skip
PLAIN_SAVE = CheckBonus(1, 0)
STAFF = Attack("staff", 1, CheckBonus(1, 0), (DamageComponent(1, 6, 0, "impact"),))


def make_being(
    side: Side = Side.THREATS,
    *,
    save: CheckBonus = PLAIN_SAVE,
    powers: Powers | None = None,
    defenses: DamageDefenses | None = None,
    max_hit_points: int = 500,
) -> Being:
    return Being(
        "being", side, 15, max_hit_points, (STAFF,), CheckBonus(1, 0), save, reflexes=save,
        will=save, powers=powers or Powers(), defenses=defenses or DamageDefenses(),
    )  # fmt: skip


def occultist(effort: int = 30, rituals: tuple[DamageRitual, ...] = (ZAP, FLAY, BOIL)) -> Being:
    return make_being(Side.PARTY, powers=Powers(effort, 10, rituals=rituals, ritual_dc=20))


def test_ritual_dc_adds_effort_limit_and_presence() -> None:
    # p. 121: Presence 3 at NEX 5 (limit 1) resists at 14.
    powers = ClassPowers(effort_limits=((5, 1),), ritual_dc_base=10)
    powers = replace(powers, ritual_dc_terms=("effort_limit", "presence"), rituals=(ZAP, FLAY))
    resolved = agent_powers(powers, 5, 0, {"presence": 3})
    assert (resolved.ritual_dc, resolved.rituals) == (14, (ZAP,))


def test_unknown_ritual_dc_term_is_rejected() -> None:
    powers = ClassPowers(ritual_dc_terms=("luck",))
    with pytest.raises(ValueError, match="ritual DC term 'luck' is unknown"):
        agent_powers(powers, 5, 0, {"presence": 1})


def test_save_check_reads_each_save() -> None:
    being = replace(make_being(), reflexes=CheckBonus(3, 5))
    assert save_check(being, "reflexes") == CheckBonus(3, 5)
    with pytest.raises(ValueError, match="unknown save 'luck'"):
        save_check(being, "luck")


def test_expected_damage_halves_on_passed_save_before_resistance() -> None:
    # 1d20+10 vs DC 20 passes 55%: 0.45 * (27 - 5) + 0.55 * (13.5 - 5).
    target = make_being(save=CheckBonus(1, 10), defenses=DamageDefenses({"blood": 5}))
    assert expected_ritual_damage(FLAY, 20, target) == pytest.approx(0.45 * 22 + 0.55 * 8.5)
    no_half = replace(FLAY, half_on_save=False)
    assert expected_ritual_damage(no_half, 20, target) == pytest.approx(0.45 * 22)


def test_cast_rolls_once_and_each_target_saves() -> None:
    first, second = make_being(), make_being()
    # Damage 3 + 4 = 7; first saves with 20 (half: 3), second fails with 2 (7).
    cast_ritual(ScriptedRandom([3, 4, 20, 2]), occultist(), ZAP, [first, second])
    assert (first.hit_points, second.hit_points) == (497, 493)


def test_sustained_ritual_strikes_each_turn_until_two_passes() -> None:
    caster, target = occultist(), make_being()
    cast_ritual(ScriptedRandom([1, 1, 1, 1, 2]), caster, BOIL, [target])
    assert target.sustained is not None
    # Tick 1: damage 4, save 20 passes (1 pass). Tick 2: fails, resets. Ticks 3-4: two passes.
    for faces in ([1, 1, 1, 1, 20], [1, 1, 1, 1, 2], [1, 1, 1, 1, 20], [1, 1, 1, 1, 20]):
        tick_sustained(ScriptedRandom(faces), target)
    assert (target.sustained is None, caster.effort_points) == (True, 30 - 4)
    assert target.hit_points == 500 - 4 - 2 - 4 - 2 - 2


def test_sustained_ritual_ends_when_the_caster_cannot_pay() -> None:
    caster, target = occultist(), make_being()
    target.sustained = SustainedRitual(caster, BOIL)
    caster.effort_points = 0
    tick_sustained(Random(1), target)
    assert (target.sustained is None, target.hit_points) == (True, 500)


def test_tick_without_sustained_ritual_does_nothing() -> None:
    target = make_being()
    tick_sustained(ScriptedRandom([]), target)
    assert target.hit_points == 500


def test_policy_casts_the_most_damaging_ritual_it_can_pay() -> None:
    # Boil strikes for 17.6 but counts three strikes (52.7), above flay's 26.3.
    assert choose_ritual(occultist(), make_being(), True, False) is BOIL
    assert choose_ritual(occultist(effort=5), make_being(), True, False) is FLAY
    assert choose_ritual(occultist(effort=0), make_being(), True, False) is None


def test_policy_skips_sustaining_twice_and_immune_targets() -> None:
    assert choose_ritual(occultist(), make_being(), True, True) is FLAY
    immune = make_being(defenses=DamageDefenses(immunities=frozenset({"blood"})))
    assert choose_ritual(occultist(), immune, True, False) is ZAP


def test_policy_attacks_when_the_weapon_beats_every_ritual() -> None:
    # A 1d20 save passes DC 20 on a 20 only: zap 6.8, flay 26.3; a 20-damage weapon leaves
    # only flay (boil is out while sustaining), a 30-damage one none.
    assert choose_ritual(occultist(), make_being(), True, True, 20.0) is FLAY
    assert choose_ritual(occultist(), make_being(), True, True, 30.0) is None
    club = Attack("club", 1, CheckBonus(5, 50), (DamageComponent(1, 1, 99, "impact"),))
    brute = replace(occultist(), attacks=(club,))
    assert plan_turn(brute, make_being()).ritual is None


def test_area_ritual_that_hits_allies_waits_for_no_ally_standing() -> None:
    caster = occultist(rituals=(ZAP, BURST))
    assert choose_ritual(caster, make_being(), True, False) is ZAP
    assert choose_ritual(caster, make_being(), False, False) is BURST


def test_ritual_plan_costs_its_pe_and_sets_the_expected_damage() -> None:
    target = make_being()
    plan = plan_turn(occultist(), target)
    assert (plan.ritual, plan.effort_cost) == (BOIL, 6)
    assert expected_turn_damage(occultist(), target) == pytest.approx(
        expected_ritual_damage(BOIL, 20, target)
    )


def test_occultist_casts_in_combat_and_spends_pe() -> None:
    caster = occultist(effort=4, rituals=(ZAP, FLAY))
    threats = [make_being(max_hit_points=1000), make_being(max_hit_points=1000)]
    run_combat(Random(5), [caster], threats, max_rounds=2)
    assert caster.effort_points == 0
    assert any(threat.hit_points < 1000 for threat in threats)


def test_lone_occultist_burst_hits_every_threat() -> None:
    caster = occultist(effort=10, rituals=(BURST,))
    threats = [make_being(max_hit_points=1000), make_being(max_hit_points=1000)]
    run_combat(Random(5), [caster], threats, max_rounds=1)
    assert all(threat.hit_points < 1000 for threat in threats)
    assert caster.status is Status.ACTIVE


def test_oppressing_element_takes_two_save_dice_and_own_element_gives_two() -> None:
    # p. 118: Death oppresses Blood. 1d20+10 vs DC 20 passes 55%; with -2 dice the pool is
    # 3d20 keep the lowest (0.55^3), with +2 dice 3d20 keep the highest (1 - 0.45^3).
    death = replace(ZAP, element="death", oppresses="blood", element_save_dice=2)
    blood = replace(make_being(save=CheckBonus(1, 10)), element="blood")
    assert element_dice(death, blood) == -2
    assert save_chance(death, 20, blood) == pytest.approx(0.55**3)
    same = replace(death, element="blood", oppresses="knowledge")
    assert save_chance(same, 20, blood) == pytest.approx(1 - 0.45**3)
    assert element_dice(death, make_being()) == 0


def test_oppressed_creature_rolls_its_save_with_fewer_dice() -> None:
    death = replace(ZAP, element="death", oppresses="blood", element_save_dice=2)
    target = replace(make_being(save=CheckBonus(1, 10)), element="blood")
    # Damage 3 + 4; the save rolls 3 dice and keeps the lowest: 2 + 10 fails.
    cast_ritual(ScriptedRandom([3, 4, 20, 20, 2]), occultist(), death, [target])
    assert target.hit_points == 493


def test_partial_save_takes_the_reduced_damage() -> None:
    # Inexistir, p. 134: a passed Will save takes 2d12 instead of the full damage.
    erase = replace(
        FLAY, save="will", half_on_save=False, pass_damage=DamageComponent(2, 12, 0, "blood")
    )
    target = make_being(save=CheckBonus(1, 10))
    assert expected_ritual_damage(erase, 20, target) == pytest.approx(0.45 * 27 + 0.55 * 13)
    # Damage 6 x 1 = 6; save 20 passes; reduced 5 + 7 = 12.
    cast_ritual(ScriptedRandom([1] * 6 + [20, 5, 7]), occultist(), erase, [target])
    assert target.hit_points == 488


def test_no_save_form_always_lands_in_full() -> None:
    sure = replace(ZAP, save="none")
    target = make_being(save=CheckBonus(5, 50))
    assert (save_chance(sure, 20, target), expected_ritual_damage(sure, 20, target)) == (0.0, 7.0)
    cast_ritual(ScriptedRandom([3, 4]), occultist(), sure, [target])
    assert target.hit_points == 493


def test_policy_pays_for_a_form_only_within_the_pe_limit() -> None:
    # p. 121: the whole cost of an advanced form must fit the limit (10 here).
    strong = replace(FLAY, form="discente", cost=8, damage=DamageComponent(10, 8, 0, "blood"))
    too_big = replace(strong, form="verdadeiro", cost=11, damage=DamageComponent(20, 8, 0, "blood"))
    caster = occultist(rituals=(FLAY, strong, too_big))
    assert choose_ritual(caster, make_being(), True, False) is strong
    caster.trail_state.spent = 3
    assert choose_ritual(caster, make_being(), True, False) is FLAY
