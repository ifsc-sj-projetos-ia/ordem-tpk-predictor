"""Defensive reactions and surprise in combat (rulebook p. 83-85, 88, 310-311)."""

from dataclasses import replace
from random import Random

import pytest

from ordem_tpk.rules.attack import strike
from ordem_tpk.rules.being import Attack, Being, CheckBonus, Side
from ordem_tpk.rules.combat import run_combat
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.policy import DecisionPolicy
from ordem_tpk.rules.reactions import (
    CombatReactions,
    ConditionPenalty,
    best_reaction,
    guard_scores,
    make_flat_footed,
)
from tests.tiny_catalog import REACTION_RULES

RULES = REACTION_RULES.reactions
CLAWS = Attack("claws", 1, CheckBonus(2, 5), (DamageComponent(1, 8, 3, "slashing"),))
RIFLE = replace(CLAWS, name="rifle", melee=False)
MISS = replace(CLAWS, name="miss", check=CheckBonus(1, -50))
SURE_HIT = replace(CLAWS, name="sure", check=CheckBonus(1, 50))
UNTRAINED_SAVE = CheckBonus(2, 10)


def being(
    side: Side,
    attack: Attack = CLAWS,
    *,
    trained: frozenset[str] = frozenset(),
    hit_points: int = 1000,
    save: CheckBonus = UNTRAINED_SAVE,
) -> Being:
    return Being(
        side.value,
        side,
        15,
        hit_points,
        (attack,),
        save,
        save,
        reflexes=save,
        will=save,
        trained=trained,
    )


def damage_taken(trained: frozenset[str], attack: Attack = CLAWS) -> int:
    """HP an agent loses to 20 rounds of a threat, over 50 seeded combats."""
    lost = 0
    for seed in range(50):
        agent = being(Side.PARTY, MISS, trained=trained)
        threat = being(Side.THREATS, attack)
        reactions = CombatReactions(REACTION_RULES)
        run_combat(Random(seed), [agent], [threat], max_rounds=20, reactions=reactions)
        lost += agent.max_hit_points - agent.hit_points
    return lost


def test_trained_dodger_takes_less_damage_than_untrained() -> None:
    untrained = damage_taken(frozenset())
    dodger = damage_taken(frozenset({"reflexes"}))
    assert dodger < 0.8 * untrained


def test_block_lowers_melee_damage_only() -> None:
    assert damage_taken(frozenset({"fortitude"})) < 0.8 * damage_taken(frozenset())
    assert damage_taken(frozenset({"fortitude"}), RIFLE) == damage_taken(frozenset(), RIFLE)


def test_nobody_reacts_without_rules() -> None:
    agent = being(Side.PARTY, SURE_HIT, trained=frozenset({"melee", "reflexes"}))
    threat = being(Side.THREATS, MISS)
    CombatReactions().resolve(Random(1), MISS, threat, agent)
    assert threat.hit_points == threat.max_hit_points


def test_counterattack_answers_a_melee_miss_once_per_round() -> None:
    agent = being(Side.PARTY, SURE_HIT, trained=frozenset({"melee"}))
    threat = being(Side.THREATS, MISS)
    reactions = CombatReactions(REACTION_RULES)
    reactions.start_round(1)
    reactions.resolve(Random(1), replace(MISS, count=2), threat, agent)
    after_one = threat.hit_points
    assert after_one < threat.max_hit_points
    reactions.resolve(Random(2), MISS, threat, agent)
    assert threat.hit_points == after_one
    reactions.start_round(2)
    reactions.resolve(Random(3), MISS, threat, agent)
    assert threat.hit_points < after_one


def test_counterattack_skips_ranged_misses_and_untrained_defenders() -> None:
    agent = being(Side.PARTY, SURE_HIT, trained=frozenset({"melee"}))
    threat = being(Side.THREATS, MISS)
    reactions = CombatReactions(REACTION_RULES)
    reactions.resolve(Random(1), replace(MISS, melee=False), threat, agent)
    reactions.resolve(Random(1), MISS, threat, being(Side.PARTY, SURE_HIT))
    assert threat.hit_points == threat.max_hit_points


def test_untrained_defender_never_counterattacks_under_a_softmax_policy() -> None:
    # Regression: a finite policy drew the 0-vs-0 tie of an untrained defender (every threat
    # stat block) half the time, so threats counterattacked every other melee miss.
    agent = being(Side.PARTY, MISS)
    threat = being(Side.THREATS, SURE_HIT)
    threat.policy = DecisionPolicy(5.0, Random(0))
    reactions = CombatReactions(REACTION_RULES)
    for round_number in range(1, 41):
        reactions.start_round(round_number)
        reactions.resolve(Random(round_number), MISS, agent, threat)
    assert agent.hit_points == agent.max_hit_points


def test_a_counterattack_that_drops_the_attacker_ends_its_action() -> None:
    agent = being(Side.PARTY, SURE_HIT, trained=frozenset({"melee"}))
    threat = being(Side.THREATS, MISS, hit_points=1)
    CombatReactions(REACTION_RULES).resolve(Random(1), replace(MISS, count=3), threat, agent)
    assert not threat.is_active


def test_guard_scores_compare_dodge_block_and_keeping_the_counterattack() -> None:
    agent = being(Side.PARTY, SURE_HIT, trained=frozenset({"melee", "reflexes", "fortitude"}))
    threat = being(Side.THREATS)
    scores = guard_scores(CLAWS, threat, agent, RULES, last=True)
    assert set(scores) == {None, "dodge", "block"}
    assert scores[None] > 0
    assert guard_scores(CLAWS, threat, agent, RULES, last=False)[None] == 0
    assert set(guard_scores(RIFLE, threat, agent, RULES, last=True)) == {None, "dodge"}


def test_best_reaction_takes_the_highest_score_and_ties_go_to_no_reaction() -> None:
    assert best_reaction({None: 0.0, "block": 1.0, "dodge": 2.5}) == "dodge"
    assert best_reaction({None: 0.0, "counterattack": 0.0}) is None


def test_strike_applies_dodge_and_block_to_one_attack() -> None:
    agent = being(Side.PARTY)
    assert not strike(Random(1), replace(CLAWS, check=CheckBonus(1, 10)), agent, 100)
    assert strike(Random(1), SURE_HIT, agent, resistance=1000)
    assert agent.hit_points == agent.max_hit_points


def test_surprised_side_loses_round_one_and_is_flat_footed_until_its_turn() -> None:
    agent = being(Side.PARTY, trained=frozenset({"reflexes"}), save=CheckBonus(2, 30))
    reactions = CombatReactions(REACTION_RULES, Side.PARTY)
    reactions.start([agent])
    assert (agent.defense, agent.reflexes) == (10, CheckBonus(1, 30))
    reactions.start_round(1)
    assert not reactions.takes_turn(agent)
    assert guard_free(reactions, agent)
    reactions.start_round(2)
    assert reactions.takes_turn(agent)
    assert (agent.defense, agent.reflexes) == (15, CheckBonus(2, 30))
    assert not guard_free(reactions, agent)


def test_ending_surprise_keeps_changes_made_while_flat_footed() -> None:
    # Regression: the first turn restored the saved Defense and Reflexes, wiping a hex or
    # buff that landed on the surprised being before it acted.
    threat = being(Side.THREATS, save=CheckBonus(3, 0))
    reactions = CombatReactions(REACTION_RULES, Side.THREATS)
    reactions.start([threat])
    threat.defense -= 2
    threat.reflexes = replace(threat.reflexes, dice=threat.reflexes.dice - 1)
    reactions.start_round(2)
    assert reactions.takes_turn(threat)
    assert (threat.defense, threat.reflexes) == (13, CheckBonus(2, 0))


def guard_free(reactions: CombatReactions, agent: Being) -> bool:
    """True when an attack that always hits Defense 15 but never Defense 45 (a +30 dodge)
    lands: the agent did not dodge."""
    before = agent.hit_points
    attack = replace(CLAWS, check=CheckBonus(1, 15))
    reactions.resolve(Random(4), attack, being(Side.THREATS), agent)
    return agent.hit_points < before


def test_other_side_acts_and_reacts_normally_under_surprise() -> None:
    threat = being(Side.THREATS)
    reactions = CombatReactions(REACTION_RULES, Side.PARTY)
    reactions.start([threat])
    reactions.start_round(1)
    assert reactions.takes_turn(threat)
    assert threat.defense == 15


def test_surprise_that_lets_the_side_act_keeps_its_turns() -> None:
    surprise = replace(REACTION_RULES.surprise, can_act=True, flat_footed=False)
    agent = being(Side.PARTY)
    reactions = CombatReactions(replace(REACTION_RULES, surprise=surprise), Side.PARTY)
    reactions.start([agent])
    reactions.start_round(1)
    assert reactions.takes_turn(agent)
    assert agent.defense == 15


def test_surprise_needs_rules() -> None:
    with pytest.raises(ValueError, match="surprised side 'party' needs reaction rules"):
        CombatReactions(None, Side.PARTY)


def test_surprise_raises_tpk_in_a_fixed_encounter() -> None:
    def tpks(surprised: Side | None) -> int:
        count = 0
        for seed in range(300):
            party = [being(Side.PARTY, CLAWS, hit_points=20) for _ in range(2)]
            threats = [being(Side.THREATS, CLAWS, hit_points=25) for _ in range(2)]
            reactions = CombatReactions(REACTION_RULES, surprised)
            count += run_combat(Random(seed), party, threats, reactions=reactions).tpk
        return count

    assert tpks(Side.PARTY) > tpks(None) + 30


def test_flat_footed_never_leaves_negative_reflexes_dice() -> None:
    agent = being(Side.PARTY, save=CheckBonus(0, 0))
    make_flat_footed(agent, ConditionPenalty(-5, -1))
    assert (agent.defense, agent.reflexes) == (10, CheckBonus(0, 0))
