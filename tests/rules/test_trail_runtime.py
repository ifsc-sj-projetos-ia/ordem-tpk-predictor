"""PE limit per turn, paying PE or HP, and the hurt bonuses of Inquebrável."""

from random import Random

from ordem_tpk.rules.being import Status
from ordem_tpk.rules.trail_runtime import (
    acts_while_dying,
    can_spend,
    halve_damage,
    limit_left,
    pay_effort,
    reaction_worth,
    refresh_hurt_bonus,
    spendable,
)
from ordem_tpk.rules.wounds import apply_damage, begin_turn
from tests.project_trails import trail_agent


def test_the_first_spend_of_a_turn_may_pass_the_limit_the_rest_may_not() -> None:
    agent = trail_agent("combatant", None, 10, "katana")  # limit 2
    assert can_spend(agent, 5)
    pay_effort(agent, 2)
    assert (limit_left(agent), can_spend(agent, 1)) == (0, False)


def test_powerful_presence_raises_the_limit_only_for_rituals() -> None:
    intuitive = trail_agent("occultist", "intuitive", 40, "pistol")
    assert limit_left(intuitive, for_ritual=True) - limit_left(intuitive) == 4


def test_a_flagellant_pays_ritual_pe_with_hp_above_half() -> None:
    flagellant = trail_agent("occultist", "flagellant", 10, "pistol")
    effort, hit_points = flagellant.effort_points, flagellant.hit_points
    spare = (hit_points - flagellant.max_hit_points // 2 - 1) // 2
    assert spendable(flagellant, for_ritual=True) == effort + spare
    assert spendable(flagellant) == effort
    pay_effort(flagellant, effort + 1, for_ritual=True)
    assert (flagellant.effort_points, flagellant.hit_points) == (0, hit_points - 2)


def test_unbreakable_bonuses_come_with_hurt_and_go_with_healing() -> None:
    trooper = trail_agent("combatant", "shock_trooper", 99, "katana")
    defense, resistance = trooper.defense, trooper.defenses.resistances.get("fear", 0)
    apply_damage(Random(1), trooper, trooper.max_hit_points // 2 + 1)
    assert (trooper.defense, trooper.defenses.resistances["fear"]) == (defense + 5, resistance + 5)
    trooper.hit_points = trooper.max_hit_points
    refresh_hurt_bonus(trooper)
    assert (trooper.defense, trooper.defenses.resistances["fear"]) == (defense, resistance)
    refresh_hurt_bonus(trooper)
    assert trooper.defense == defense


def test_agents_without_hurt_effects_are_left_alone() -> None:
    operator = trail_agent("combatant", "special_operations", 99, "katana")
    defense = operator.defense
    operator.hit_points = 1
    refresh_hurt_bonus(operator)
    assert operator.defense == defense


def test_hard_to_kill_halves_physical_hits_worth_its_pe() -> None:
    trooper = trail_agent("combatant", "shock_trooper", 65, "katana")
    full = trooper.effort_points
    assert halve_damage(trooper, 21, ["slashing"]) == 10
    assert trooper.effort_points == full - 2
    assert halve_damage(trooper, 21, ["blood"]) == 21  # paranormal before NEX 85
    assert halve_damage(trooper, 3, ["slashing"]) == 3  # saves 2 HP for 2 PE: not worth it
    assert halve_damage(trooper, 0, ["slashing"]) == 0


def test_from_nex_85_any_damage_halves_and_pe_runs_out() -> None:
    trooper = trail_agent("combatant", "shock_trooper", 85, "katana")
    assert halve_damage(trooper, 20, ["blood", "slashing"]) == 10
    trooper.effort_points = 1
    assert halve_damage(trooper, 20, ["slashing"]) == 20


def test_reaction_worth_prices_pe_in_hp() -> None:
    assert reaction_worth(5.0, 2) == 3.0


def test_unbreakable_and_healed_dying_agents_keep_acting() -> None:
    unbreakable = trail_agent("combatant", "shock_trooper", 99, "katana")
    plain = trail_agent("combatant", None, 99, "katana")
    assert not acts_while_dying(plain)
    for agent in (unbreakable, plain):
        agent.hit_points, agent.status = 0, Status.DYING
    assert acts_while_dying(unbreakable) and not acts_while_dying(plain)
    assert begin_turn(unbreakable) and not begin_turn(plain)
    plain.hit_points = 5  # healed: awake, still dying (rulebook p. 88)
    assert begin_turn(plain) and plain.status is Status.DYING
