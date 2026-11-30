"""Cai Dentro pulls an attack onto the taunter; Inspirar Confiança rerolls an ally's miss."""

from dataclasses import replace
from random import Random

from ordem_tpk.rules.attack import strike
from ordem_tpk.rules.being import Attack, Being, CheckBonus, Status
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.effort_budget import TurnContext, play_plan
from ordem_tpk.rules.reactions import CombatReactions
from ordem_tpk.rules.tactics import TurnPlan
from ordem_tpk.rules.trail_reactions import harm, reroll_miss, taunt_dc, taunted_target
from ordem_tpk.rules.trail_runtime import effects_of
from tests.project_trails import dummy, trail_agent

SURE = CheckBonus(1, 100)
HOPELESS = CheckBonus(1, -100)
CLAWS = Attack("claws", 1, CheckBonus(1, 100), (DamageComponent(4, 6, 10, "slashing"),))
MISS = Attack("swing", 1, CheckBonus(1, -100), (DamageComponent(1, 6, 0, "slashing"),))


def trooper() -> Being:
    return trail_agent("combatant", "shock_trooper", 40, "katana", grades={"melee": 10})


def frail() -> Being:
    return trail_agent("occultist", None, 5, "machete")


def attacker(will: CheckBonus) -> Being:
    threat = dummy()
    threat.will = will
    return threat


def test_taunt_dc_adds_the_pe_limit_and_vigor() -> None:
    taunter = trooper()
    (effect,) = effects_of(taunter, "taunt")
    assert taunt_dc(taunter, effect) == 10 + taunter.powers.effort_limit + 3


def test_harm_counts_an_ally_the_hit_drops() -> None:
    victim, enemy = frail(), dummy()
    assert harm(CLAWS, victim, enemy) > CLAWS.damage[0].average
    sturdy = trooper()
    assert harm(MISS, sturdy, enemy) == 0


def test_a_failed_will_save_turns_the_attack_onto_the_taunter() -> None:
    taunter, victim, enemy = trooper(), frail(), attacker(HOPELESS)
    order = [taunter, victim, enemy]
    assert taunted_target(Random(1), enemy, CLAWS, victim, order) is taunter
    assert taunter.effort_points == taunter.powers.max_effort_points - 1


def test_a_passed_save_makes_the_attacker_immune_for_the_scene() -> None:
    taunter, victim = trooper(), frail()
    (effect,) = effects_of(taunter, "taunt")
    enemy = attacker(CheckBonus(1, taunt_dc(taunter, effect) - 10))  # passes 55%
    order = [taunter, victim, enemy]
    results = [taunted_target(Random(seed), enemy, CLAWS, victim, order) for seed in range(30)]
    assert results[-1] is victim  # the first pass made it immune
    assert f"taunt:{id(enemy)}" in taunter.trail_state.used_this_scene
    spent = taunter.effort_points
    enemy.will = HOPELESS
    assert taunted_target(Random(1), enemy, CLAWS, victim, order) is victim
    assert taunter.effort_points == spent  # immune: not even tried


def test_no_taunt_without_pe_or_when_the_taunter_is_the_target() -> None:
    taunter, victim, enemy = trooper(), frail(), attacker(HOPELESS)
    assert taunted_target(Random(1), enemy, CLAWS, taunter, [taunter, enemy]) is taunter
    taunter.effort_points = 0
    assert taunted_target(Random(1), enemy, CLAWS, victim, [taunter, victim, enemy]) is victim


def test_an_ally_rerolls_a_missed_strike_worth_its_pe() -> None:
    commander = trail_agent("combatant", "field_commander", 10, "katana")
    striker, target = frail(), dummy()
    sure_hit = Attack("blade", 1, CheckBonus(1, 100), (DamageComponent(2, 6, 5, "slashing"),))
    order = [commander, striker, target]
    hits = reroll_miss(
        Random(1), CombatReactions(), sure_hit, attacker=striker, target=target, order=order
    )
    assert hits == 1 and commander.effort_points == commander.powers.max_effort_points - 2


def test_no_reroll_when_the_strike_is_not_worth_the_pe() -> None:
    commander = trail_agent("combatant", "field_commander", 10, "katana")
    striker, target = frail(), dummy()
    order = [commander, striker, target]
    hits = reroll_miss(
        Random(1), CombatReactions(), MISS, attacker=striker, target=target, order=order
    )
    assert hits == 0 and commander.effort_points == commander.powers.max_effort_points


def test_hard_to_kill_halves_a_strike() -> None:
    trooper = trail_agent("combatant", "shock_trooper", 65, "katana")
    claws = Attack("claws", 1, SURE, (DamageComponent(1, 1, 20, "slashing"),), threat_range=21)
    strike(Random(1), claws, trooper)
    assert trooper.max_hit_points - trooper.hit_points == 10


def test_a_dying_agent_that_still_acts_strikes() -> None:
    unbreakable, target = trail_agent("combatant", "shock_trooper", 99, "katana"), dummy()
    unbreakable.hit_points, unbreakable.status = 0, Status.DYING
    sure_blade = replace(unbreakable.attacks[0], check=SURE)
    assert CombatReactions().resolve(Random(1), sure_blade, unbreakable, target) == 1


def test_a_threat_attack_can_be_taunted_onto_the_trooper() -> None:
    trooper = trail_agent("combatant", "shock_trooper", 40, "katana")
    victim, enemy = trail_agent("occultist", None, 5, "machete"), dummy()
    enemy.will = HOPELESS
    claws = Attack("claws", 1, SURE, (DamageComponent(4, 6, 10, "slashing"),))
    play_plan(TurnContext(Random(1), enemy, [trooper, victim, enemy]), TurnPlan(claws), victim)
    assert victim.hit_points == victim.max_hit_points
    assert trooper.hit_points < trooper.max_hit_points
