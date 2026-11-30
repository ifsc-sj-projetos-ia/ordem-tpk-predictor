import math
from dataclasses import replace

import pytest

from ordem_tpk.model.drop_times import (
    ROUNDS_CAP,
    drop_clocks,
    drop_times,
    initiative_edge,
    rounds_to_deal,
    rounds_to_drop,
)
from ordem_tpk.model.turn_preview import PREVIEW_ROUNDS, party_damage_schedule
from ordem_tpk.rules.agents import AgentBuild, build_agent
from ordem_tpk.rules.being import Being, CheckBonus
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.powers import DamageRitual, Powers
from ordem_tpk.rules.rituals import expected_ritual_damage
from ordem_tpk.rules.tactics import expected_turn_damage
from ordem_tpk.rules.threats import spawn_threat
from tests.project_trails import dummy, trail_agent
from tests.tiny_catalog import CAIMAN, COMBATANT, NEX_LEVELS, REACTION_RULES, SWORD, ZOMBIE

ATTRIBUTES = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}
EXPERT_MELEE = {"melee": 15}


def fighter(nex: int = 10) -> Being:
    build = AgentBuild("agent", COMBATANT, nex, ATTRIBUTES, SWORD, None, {"melee": 5})
    return build_agent(build, NEX_LEVELS)


@pytest.mark.parametrize(
    ("hit_points", "damage", "expected"),
    [(60, 20.0, 3.0), (60, 0.0, ROUNDS_CAP), (1000, 1.0, ROUNDS_CAP), (60, 0.5, 100.0)],
)
def test_rounds_to_drop_is_capped(hit_points: float, damage: float, expected: float) -> None:
    assert rounds_to_drop(hit_points, damage) == expected


def test_agents_drop_fewest_hit_points_first_and_the_toughest_never() -> None:
    assert drop_times([50, 20, 80], [2.0, 1.0, 4.0], [1.0, 1.0, 1.0]) == [3.0, 1.0, math.inf]


def test_losing_initiative_costs_a_turn_never_below_zero() -> None:
    assert drop_times([20, 50, 80], [0.5, 2.0, 4.0], [0.0, 0.5, 0.0]) == [0.0, 2.0, math.inf]


def test_threats_are_dealt_with_fewest_hit_points_first() -> None:
    assert rounds_to_deal([30, 10], [[[10.0]], [[10.0]]], [math.inf]) == 4.0


def test_a_dropped_agent_stops_dealing_damage() -> None:
    # 2 agents at 10 per round, one drops at 1: 20 in round 1, then 10 per round.
    assert rounds_to_deal([40], [[[10.0], [10.0]]], [1.0, math.inf]) == 3.0


def test_the_last_turn_repeats_and_a_buff_turn_counts_as_the_best_later_one() -> None:
    assert rounds_to_deal([30], [[[0.0, 10.0]]], [math.inf]) == 3.0


def test_a_party_that_deals_nothing_is_capped() -> None:
    assert rounds_to_deal([30], [[[5.0, 0.0]]], [math.inf]) == ROUNDS_CAP


def test_initiative_edge_is_against_the_fastest_threat() -> None:
    agent = fighter()
    slow = replace(spawn_threat(ZOMBIE), initiative=CheckBonus(1, -10))
    fast = replace(spawn_threat(ZOMBIE), initiative=CheckBonus(3, 20))
    assert initiative_edge(agent, [slow]) > 0.5 > initiative_edge(agent, [fast])
    assert initiative_edge(agent, [slow, fast]) == initiative_edge(agent, [fast])


def test_threat_clock_floors_each_agent_at_one_threat_turn() -> None:
    agent = fighter()
    zombie = spawn_threat(ZOMBIE)
    pressure = expected_turn_damage(zombie, agent, False)
    clocks = drop_clocks([agent], [zombie], None)
    assert clocks["rounds_for_threats_to_drop_party"] == pytest.approx(
        max(agent.max_hit_points / pressure, 1.0)
    )
    frail = replace(agent, max_hit_points=1)
    assert drop_clocks([frail], [zombie], None)["rounds_for_threats_to_drop_party"] == 1.0


def test_reactions_slow_the_threats_down() -> None:
    agent = replace(fighter(), trained=frozenset({"reflexes", "fortitude"}))
    caiman = spawn_threat(CAIMAN)
    bare = drop_clocks([agent], [caiman], None)
    guarded = drop_clocks([agent], [caiman], REACTION_RULES)
    assert guarded["rounds_for_threats_to_drop_party"] >= bare["rounds_for_threats_to_drop_party"]


def test_schedule_without_a_trail_repeats_the_main_action() -> None:
    agent, zombie = fighter(), spawn_threat(ZOMBIE)
    schedule = party_damage_schedule([agent], zombie)
    assert len(schedule[0]) == PREVIEW_ROUNDS
    assert schedule[0][0] == pytest.approx(expected_turn_damage(agent, zombie, False))


def test_schedule_scores_a_ritual_without_rolling() -> None:
    zap = DamageRitual("zap", 1, 5, 1, DamageComponent(10, 6, 0, "electricity"), "fortitude")
    caster = replace(fighter(), powers=Powers(5, 2, rituals=(zap,), ritual_dc=13))
    zombie = spawn_threat(ZOMBIE)
    first = party_damage_schedule([caster], zombie)[0][0]
    assert first == pytest.approx(expected_ritual_damage(zap, 13, zombie))


def test_schedule_counts_what_the_trail_buys_past_the_main_action() -> None:
    annihilator = trail_agent("combatant", "annihilator", 99, "katana", grades=EXPERT_MELEE)
    target = dummy(20)
    first = party_damage_schedule([annihilator], target)[0][0]
    assert first > expected_turn_damage(annihilator, target, False)
