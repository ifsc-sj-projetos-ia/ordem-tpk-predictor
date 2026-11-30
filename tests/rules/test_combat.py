from dataclasses import replace
from random import Random

import pytest

from ordem_tpk.rules.being import Attack, Being, CheckBonus, Side, Status
from ordem_tpk.rules.combat import (
    CombatResult,
    initiative_order,
    run_combat,
    target_lowest_hit_points,
)
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.powers import AttackBoost, Powers
from tests.fakes import ScriptedRandom

HEAVY_BLOW = Attack("blow", 1, CheckBonus(5, 50), (DamageComponent(10, 10, 100, "impact"),))
FEEBLE_BLOW = Attack("tap", 1, CheckBonus(1, -50), (DamageComponent(1, 2, 0, "impact"),))


def make_being(
    name: str,
    side: Side,
    attack: Attack,
    *,
    defense: int = 15,
    max_hit_points: int = 30,
) -> Being:
    save = CheckBonus(1, 0)
    return Being(
        name, side, defense, max_hit_points, (attack,), save, save, reflexes=save, will=save
    )


def test_overwhelming_threat_always_causes_tpk() -> None:
    for seed in range(20):
        party = [make_being(f"agent{i}", Side.PARTY, FEEBLE_BLOW) for i in range(3)]
        threats = [make_being("titan", Side.THREATS, HEAVY_BLOW, max_hit_points=1000)]
        result = run_combat(Random(seed), party, threats)
        assert (result.tpk, result.stalemate, result.agents_down) == (True, False, 3)


def test_overwhelming_party_never_suffers_tpk() -> None:
    for seed in range(20):
        party = [make_being(f"agent{i}", Side.PARTY, HEAVY_BLOW) for i in range(3)]
        threats = [make_being("rat", Side.THREATS, FEEBLE_BLOW, max_hit_points=5)]
        result = run_combat(Random(seed), party, threats)
        assert (result.tpk, result.agent_deaths, result.rounds) == (False, 0, 1)


def test_agent_pays_ataque_especial_from_its_effort() -> None:
    sword = Attack("sword", 1, CheckBonus(1, 0), (DamageComponent(1, 8, 0, "slashing"),))
    powers = Powers(max_effort_points=4, effort_limit=2, special_attack=(AttackBoost(5, 2, 10),))
    agent = replace(make_being("agent", Side.PARTY, sword), powers=powers)
    # 1d20 vs Defense 15 is a likely miss that +10 fixes: two attacks spend all 4 PE.
    threat = make_being("ghoul", Side.THREATS, FEEBLE_BLOW, max_hit_points=1000)
    run_combat(Random(3), [agent], [threat], max_rounds=3)
    assert agent.effort_points == 0


def test_combat_without_hits_ends_in_stalemate() -> None:
    party = [make_being("agent", Side.PARTY, FEEBLE_BLOW)]
    threats = [make_being("ghoul", Side.THREATS, FEEBLE_BLOW)]
    result = run_combat(Random(1), party, threats, max_rounds=5)
    assert result == CombatResult(
        tpk=False,
        agent_deaths=0,
        rounds=5,
        stalemate=True,
        agents_down=0,
        agent_statuses=(Status.ACTIVE,),
        threat_damage=(0,),
    )


def test_dropped_agent_dies_while_the_fight_goes_on() -> None:
    # The tank can neither hit nor be hit; the fragile agent drops and dies after 3 turns.
    tank = make_being("tank", Side.PARTY, FEEBLE_BLOW, defense=200, max_hit_points=500)
    fragile = make_being("fragile", Side.PARTY, FEEBLE_BLOW, max_hit_points=1)
    threats = [make_being("ghoul", Side.THREATS, HEAVY_BLOW, max_hit_points=500)]
    result = run_combat(Random(3), [tank, fragile], threats, max_rounds=10)
    assert (result.tpk, result.agent_deaths, result.stalemate) == (False, 1, True)
    assert result.agents_down == 1
    assert fragile.status is Status.DEAD
    assert result.any_agent_death
    assert result.agent_statuses == (Status.ACTIVE, Status.DEAD)
    assert result.threat_damage == (1,)


def test_each_copy_of_a_threat_keeps_its_own_damage() -> None:
    party = [make_being(f"agent{i}", Side.PARTY, FEEBLE_BLOW, max_hit_points=1) for i in range(2)]
    threats = [make_being("ghoul", Side.THREATS, HEAVY_BLOW, max_hit_points=500) for _ in range(2)]
    result = run_combat(Random(5), party, threats)
    assert result.tpk
    assert result.agent_statuses == (Status.DYING, Status.DYING)
    assert result.threat_damage == (1, 1)


def test_threat_damage_adds_up_to_the_hit_points_the_party_lost() -> None:
    party = [make_being(f"agent{i}", Side.PARTY, FEEBLE_BLOW) for i in range(3)]
    threats = [make_being("titan", Side.THREATS, HEAVY_BLOW, max_hit_points=1000)]
    result = run_combat(Random(2), party, threats)
    assert result.threat_damage == (90,)


def test_run_combat_needs_both_sides() -> None:
    with pytest.raises(ValueError, match="got 0 agents and 1 threats"):
        run_combat(Random(1), [], [make_being("ghoul", Side.THREATS, FEEBLE_BLOW)])


def test_same_seed_gives_same_result() -> None:
    def fight(seed: int) -> CombatResult:
        party = [make_being(f"agent{i}", Side.PARTY, HEAVY_BLOW) for i in range(2)]
        threats = [make_being("ghoul", Side.THREATS, HEAVY_BLOW, max_hit_points=150)]
        return run_combat(Random(seed), party, threats)

    assert [fight(seed) for seed in range(10)] == [fight(seed) for seed in range(10)]


def test_threats_roll_initiative_once_with_lowest_bonus() -> None:
    # Agent rolls 10; threats roll once (face 12) using the slowest bonus (+0, not +9) -> 12.
    def with_initiative(name: str, side: Side, bonus: int) -> Being:
        return replace(make_being(name, side, FEEBLE_BLOW), initiative=CheckBonus(1, bonus))

    agent = with_initiative("agent", Side.PARTY, 0)
    fast = with_initiative("fast", Side.THREATS, 9)
    slow = with_initiative("slow", Side.THREATS, 0)
    order = initiative_order(ScriptedRandom([10, 12]), [agent], [fast, slow])
    assert [being.name for being in order] == ["fast", "slow", "agent"]


def test_default_policy_targets_lowest_hit_points() -> None:
    healthy = make_being("healthy", Side.PARTY, FEEBLE_BLOW, max_hit_points=30)
    hurt = make_being("hurt", Side.PARTY, FEEBLE_BLOW, max_hit_points=30)
    hurt.hit_points = 4
    attacker = make_being("ghoul", Side.THREATS, FEEBLE_BLOW)
    assert target_lowest_hit_points(attacker, [healthy, hurt], Random(1)) is hurt
