"""Ataque Especial policy and PE per turn (rulebook p. 23-24, rules.tactics docstring)."""

from dataclasses import replace

import pytest

from ordem_tpk.rules.attack import expected_damage
from ordem_tpk.rules.being import Attack, Being, CheckBonus, Side
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.powers import AttackBoost, ClassPowers, Powers, agent_powers, effort_limit_at
from ordem_tpk.rules.tactics import (
    affordable_steps,
    expected_turn_damage,
    plan_turn,
    special_attack_plans,
)

STEPS = (AttackBoost(5, 2, 5), AttackBoost(25, 3, 10), AttackBoost(55, 4, 15))
SWORD = Attack("sword", 1, CheckBonus(1, 5), (DamageComponent(1, 8, 3, "slashing"),))


NO_POWERS = Powers()


def make_being(defense: int = 15, powers: Powers = NO_POWERS, attack: Attack = SWORD) -> Being:
    save = CheckBonus(1, 0)
    return Being(
        "being", Side.PARTY, defense, 30, (attack,), save, save, reflexes=save, will=save,
        powers=powers,
    )  # fmt: skip


def combatant(effort: int = 20, limit: int = 10, steps: tuple[AttackBoost, ...] = STEPS) -> Being:
    return make_being(powers=Powers(effort, limit, steps))


def test_effort_points_follow_class_and_presence() -> None:
    # p. 25: combatant 2 + Presence at NEX 5, then 2 + Presence per level.
    powers = agent_powers(ClassPowers(2, 2, STEPS), 25, 4, {"presence": 2})
    assert (powers.max_effort_points, powers.special_attack) == (4 + 4 * 4, STEPS[:2])


def test_effort_limit_is_zero_before_the_first_step() -> None:
    assert (effort_limit_at([(10, 2)], 5), effort_limit_at([(5, 1), (10, 2)], 10)) == (0, 2)


def test_being_starts_combat_with_full_effort() -> None:
    assert combatant(effort=7).effort_points == 7


def test_cheapest_step_is_allowed_above_the_turn_limit() -> None:
    # p. 23: limit 1 at NEX 5, yet the 2 PE step stays usable; the 3 PE one does not.
    assert affordable_steps(combatant(limit=1)) == [STEPS[0]]


def test_steps_need_the_effort_left() -> None:
    assert affordable_steps(combatant(effort=1)) == []
    assert affordable_steps(make_being()) == []


def test_step_splits_its_bonus_between_test_and_damage() -> None:
    # p. 24: each +5 goes on the test or the damage. 1d20+5 vs Defense 22: the +15 step as +10
    # on the test (70% to hit) and +5 on the damage beats all of it on either side.
    plan = plan_turn(combatant(), make_being(defense=22))
    assert (plan.effort_cost, plan.attack.check.bonus, plan.attack.damage[0].bonus) == (4, 15, 8)


def test_special_attack_plans_cover_every_split() -> None:
    plans = special_attack_plans(SWORD, STEPS[:2])
    splits = [
        (p.effort_cost, p.attack.check.bonus - 5, p.attack.damage[0].bonus - 3) for p in plans
    ]
    assert splits == [(2, 0, 5), (2, 5, 0), (3, 0, 10), (3, 5, 5), (3, 10, 0)]
    assert special_attack_plans(SWORD, []) == []


def test_step_is_scored_with_the_boosts_the_attack_would_buy() -> None:
    # Regression: 1d20+5 vs Defense 41 cannot hit even with +15, so the PE was kept, and an
    # Energética +5 bought after the plan then could not make it hit either: the attack
    # never landed. Scored with the +5, the +15 on the test hits on a 16.
    def energetic(attack: Attack) -> Attack:
        return replace(attack, check=replace(attack.check, bonus=attack.check.bonus + 5))

    target = make_being(defense=41)
    assert plan_turn(combatant(), target).effort_cost == 0
    plan = plan_turn(combatant(), target, preview=energetic)
    assert (plan.effort_cost, plan.attack.check.bonus) == (4, 20)


def test_likely_hit_buys_the_largest_step_on_damage() -> None:
    plan = plan_turn(combatant(), make_being(defense=10))
    assert (plan.effort_cost, plan.attack.check.bonus, plan.attack.damage[0].bonus) == (4, 5, 18)


def test_hopeless_attack_keeps_the_effort() -> None:
    plan = plan_turn(combatant(), make_being(defense=50))
    assert (plan.effort_cost, plan.attack) == (0, SWORD)


def test_threats_attack_without_effort() -> None:
    plan = plan_turn(make_being(), make_being())
    assert (plan.effort_cost, plan.attack) == (0, SWORD)


def test_expected_turn_damage_counts_the_step() -> None:
    target = make_being(defense=22)
    plain = expected_damage(SWORD, 22, target.defenses)
    assert expected_turn_damage(combatant(), target) > plain
    assert expected_turn_damage(make_being(), target) == pytest.approx(plain)
