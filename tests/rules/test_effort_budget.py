"""The turn spends its PE limit on trail abilities, each bought for its expected damage."""

from dataclasses import replace
from random import Random

import pytest

from ordem_tpk.dataset.characters import best_weapon_modifications
from ordem_tpk.dataset.settings import item_limits_at
from ordem_tpk.rules.being import Being
from ordem_tpk.rules.combat import run_combat
from ordem_tpk.rules.damage import DamageDefenses
from ordem_tpk.rules.effort_budget import TurnContext, play_plan, start_turn
from ordem_tpk.rules.scoring import Option, best_option
from ordem_tpk.rules.tactics import TurnPlan, plan_turn
from ordem_tpk.rules.threats import spawn_threat
from ordem_tpk.rules.trails import category_reduction
from tests.project_trails import CATALOG, KERBEROS_LIKE, dummy, trail, trail_agent
from tests.tiny_catalog import tiny_settings

EXPERT_MELEE = {"melee": 15}


def test_best_option_prefers_score_then_price_and_skips_worthless() -> None:
    options = [Option("a", 2, 3.0, 1), Option("b", 1, 3.0, 2), Option("c", 0, 5.0, 3)]
    assert best_option(options[:2]) == options[1]
    assert best_option([Option("d", 0, 0.0, 4)]) is None
    assert best_option(options) == options[2]


def annihilator_build_damage(trail_id: str | None, seeds: int = 150, rounds: int = 3) -> float:
    """Mean damage per round of an expert NEX 99 combatant with a modified katana."""
    katana = CATALOG.weapons["katana"]
    chosen = None if trail_id is None else trail("combatant", trail_id)
    limits = item_limits_at(tiny_settings(item_limits_by_nex=((99, {1: 3, 2: 3, 3: 3, 4: 2}),)), 99)
    mods = best_weapon_modifications(CATALOG, katana, limits, (), category_reduction(chosen, 99))
    total = 0
    for seed in range(seeds):
        agent = trail_agent(
            "combatant", trail_id, 99, "katana", grades=EXPERT_MELEE, weapon_modifications=mods
        )
        kerberos = spawn_threat(KERBEROS_LIKE)
        run_combat(Random(seed), [agent], [kerberos], max_rounds=rounds)
        total += kerberos.max_hit_points - kerberos.hit_points
    return total / seeds / rounds


def test_annihilator_at_nex_99_hits_kerberos_much_harder() -> None:
    # docs: the NEX 99 gap study's sanity check; one attack per turn spent ~5 of 20 PE.
    without, with_trail = annihilator_build_damage(None), annihilator_build_damage("annihilator")
    assert with_trail / without > 1.8


def order_of(*beings: Being) -> list[Being]:
    return list(beings)


def test_operator_buys_adrenaline_and_starts_with_an_extra_action() -> None:
    operator = trail_agent("combatant", "special_operations", 99, "katana", grades=EXPERT_MELEE)
    order = order_of(operator, dummy())
    assert start_turn(operator, order) == 3  # base, Sempre Alerta, Surto de Adrenalina
    assert operator.trail_state.spent == 5
    assert start_turn(operator, order) == 2
    assert start_turn(operator, order_of(operator)) == 1  # nobody to fight


def test_threat_and_trailless_agent_take_one_action() -> None:
    agent, threat = trail_agent("combatant", None, 99, "katana"), dummy()
    agent.trail_state.granted_actions = 1
    assert start_turn(agent, [agent, threat]) == 2
    assert start_turn(threat, [agent, threat]) == 1


def test_commanding_officer_trades_its_action_for_one_per_ally() -> None:
    officer = trail_agent("combatant", "field_commander", 99, "katana", grades=EXPERT_MELEE)
    allies = [trail_agent("combatant", None, 99, "katana", grades=EXPERT_MELEE) for _ in "ab"]
    assert start_turn(officer, [officer, *allies, dummy(defense=30)]) == 0
    assert [ally.trail_state.granted_actions for ally in allies] == [1, 1]
    alone = trail_agent("combatant", "field_commander", 99, "katana", grades=EXPERT_MELEE)
    assert start_turn(alone, [alone, dummy(defense=30)]) == 1


def test_rousing_speech_gives_the_party_dice_once_per_scene() -> None:
    speaker = trail_agent("specialist", "negotiator", 65, "machete")
    allies = [trail_agent("combatant", None, 65, "katana") for _ in "abc"]
    order = [speaker, *allies, dummy(defense=19)]
    dice_before = allies[0].attacks[0].check.dice
    assert start_turn(speaker, order) == 0
    assert allies[0].attacks[0].check.dice == dice_before + 2  # the 8 PE form at NEX 65
    assert allies[0].will.dice == ATTRIBUTE_PRESENCE + 2
    assert start_turn(speaker, order) == 1


ATTRIBUTE_PRESENCE = 4


def test_cursed_blade_adds_element_damage_for_the_scene() -> None:
    blade = trail_agent("occultist", "paranormal_blade", 10, "machete", grades=EXPERT_MELEE)
    target = dummy()
    target.defenses = DamageDefenses(vulnerabilities=frozenset({"death"}))
    assert start_turn(blade, [blade, target]) == 1
    extra = blade.attacks[0].damage[-1]
    assert (extra.dice, extra.sides, extra.damage_type, extra.multiplies) == (1, 6, "death", False)
    assert blade.trail_state.spent == 2  # 1 PE + 1 for the move action
    start_turn(blade, [blade, target])
    assert len(blade.attacks[0].damage) == 2


def test_annihilator_spends_its_limit_on_one_attack() -> None:
    annihilator = trail_agent("combatant", "annihilator", 99, "katana", grades=EXPERT_MELEE)
    kerberos = spawn_threat(KERBEROS_LIKE)
    order = [annihilator, kerberos]
    start_turn(annihilator, order)
    play_plan(
        TurnContext(Random(3), annihilator, order), plan_turn(annihilator, kerberos), kerberos
    )
    # Ataque Especial +20 split +15 on the test and +5 on the damage (5), Letal (2), Destruidor
    # (2). Letal twice would widen the range below the face the hit needs, and Perfurante is
    # worthless on slashing.
    assert annihilator.trail_state.spent == 9


def test_wide_hits_a_second_enemy() -> None:
    annihilator = trail_agent("combatant", "annihilator", 40, "katana", grades=EXPERT_MELEE)
    first, second = dummy(), dummy(instance=2)
    order = [annihilator, first, second]
    start_turn(annihilator, order)
    play_plan(TurnContext(Random(1), annihilator, order), TurnPlan(annihilator.attacks[0]), first)
    assert second.hit_points < second.max_hit_points


def test_operator_attacks_again_once_per_round() -> None:
    operator = trail_agent("combatant", "special_operations", 40, "katana", grades=EXPERT_MELEE)
    target = dummy()
    start_turn(operator, [operator, target])
    play_plan(
        TurnContext(Random(2), operator, [operator, target]), TurnPlan(operator.attacks[0]), target
    )
    assert "extra_attack:None" in operator.trail_state.used_this_round
    assert 2 <= operator.trail_state.spent <= operator.powers.effort_limit


def test_guard_breach_needs_a_standing_ally() -> None:
    commander = trail_agent("combatant", "field_commander", 65, "katana", grades=EXPERT_MELEE)
    ally, target = trail_agent("combatant", None, 65, "katana"), dummy()
    order = [commander, ally, target]
    start_turn(commander, order)
    play_plan(TurnContext(Random(2), commander, order), TurnPlan(commander.attacks[0]), target)
    assert "extra_attack:ally_damaged_enemy" in commander.trail_state.used_this_round


def test_martial_casting_follows_a_ritual_with_a_melee_attack() -> None:
    blade = trail_agent("occultist", "paranormal_blade", 65, "machete", grades=EXPERT_MELEE)
    target = dummy()
    order = [blade, target]
    start_turn(blade, order)
    plan = plan_turn(blade, target)
    assert plan.ritual is not None
    play_plan(TurnContext(Random(4), blade, order), plan, target)
    assert "extra_attack:standard_action_ritual" in blade.trail_state.used_this_round


def test_conduit_casts_a_second_ritual_as_a_free_action() -> None:
    conduit = trail_agent("occultist", "conduit", 99, "pistol")
    target = dummy(hit_points=5000)
    order = [conduit, trail_agent("combatant", None, 99, "katana"), target]
    start_turn(conduit, order)
    play_plan(TurnContext(Random(5), conduit, order), plan_turn(conduit, target), target)
    assert "ritual_as_free_action" in conduit.trail_state.used_this_round
    assert conduit.trail_state.spent <= conduit.powers.effort_limit


def test_conduit_without_pe_left_casts_nothing_more() -> None:
    conduit = trail_agent("occultist", "conduit", 99, "pistol")
    target = dummy()
    start_turn(conduit, [conduit, target])
    conduit.effort_points = 0
    play_plan(
        TurnContext(Random(5), conduit, [conduit, target]), TurnPlan(conduit.attacks[0]), target
    )
    assert "ritual_as_free_action" not in conduit.trail_state.used_this_round


def test_retaliate_waits_for_a_block() -> None:
    warrior = trail_agent("combatant", "warrior", 40, "katana", grades=EXPERT_MELEE)
    target = dummy()
    start_turn(warrior, [warrior, target])
    play_plan(
        TurnContext(Random(2), warrior, [warrior, target]), TurnPlan(warrior.attacks[0]), target
    )
    assert warrior.trail_state.used_this_round == set()


def test_paranormal_gladiator_gains_two_pe_per_melee_hit_up_to_the_limit() -> None:
    gladiator = trail_agent("occultist", "paranormal_blade", 40, "machete", grades=EXPERT_MELEE)
    gladiator.powers = replace(gladiator.powers, rituals=(), buff_rituals=(), effort_limit=3)
    target = dummy()
    before = gladiator.effort_points
    for _ in range(3):
        start_turn(gladiator, [gladiator, target])
        play_plan(
            TurnContext(Random(6), gladiator, [gladiator, target]),
            TurnPlan(gladiator.attacks[0]),
            target,
        )
    assert gladiator.trail_state.temporary_effort == 3
    assert gladiator.effort_points - before == pytest.approx(3, abs=2)


def test_absorb_agony_returns_pe_for_each_enemy_a_ritual_drops() -> None:
    flagellant = trail_agent("occultist", "flagellant", 65, "pistol")
    victims = [dummy(hit_points=1, instance=index) for index in (1, 2)]
    order = [flagellant, *victims]
    start_turn(flagellant, order)
    ritual = next(r for r in flagellant.powers.rituals if r.circle == 3)
    before = flagellant.effort_points
    plan = TurnPlan(flagellant.attacks[0], ritual.cost, ritual)
    play_plan(TurnContext(Random(7), flagellant, order), plan, victims[0])
    assert flagellant.effort_points == before - ritual.cost + ritual.circle


def test_extra_actions_stop_when_the_enemies_are_down() -> None:
    operator = trail_agent("combatant", "special_operations", 99, "katana", grades=EXPERT_MELEE)
    result = run_combat(Random(8), [operator], [dummy(hit_points=1)])
    assert (result.tpk, result.rounds) == (False, 1)
