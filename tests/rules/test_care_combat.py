"""SAN and healing inside whole combats: Presença Perturbadora, insanity, care on the turn."""

from dataclasses import replace
from random import Random

from ordem_tpk.rules.attack import strike
from ordem_tpk.rules.being import Attack, Being, CheckBonus, DisturbingPresence, Status
from ordem_tpk.rules.combat import run_combat
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.effort_budget import (
    TurnContext,
    plan_value,
    play_plan,
    sanity_payer,
    start_turn,
)
from ordem_tpk.rules.reactions import CombatReactions
from ordem_tpk.rules.tactics import TurnPlan, plan_turn
from ordem_tpk.rules.threats import spawn_threat
from tests.project_trails import CARE, KERBEROS_LIKE, dummy, trail_agent
from tests.tiny_catalog import CAIMAN

SURE = CheckBonus(1, 100)
HOPELESS = CheckBonus(1, -100)
MIND_BITE = Attack(
    "bite",
    1,
    SURE,
    (DamageComponent(1, 1, 4, "piercing"), DamageComponent(1, 1, 6, "mental")),
    threat_range=21,  # never a critical: exact damage
)


def fighter(nex: int = 40) -> Being:
    return trail_agent("combatant", None, nex, "katana", grades={"melee": 5})


def care() -> CombatReactions:
    return CombatReactions(care=CARE)


def dreadful(dc: int = 40, dice: int = 30) -> Being:
    """A harmless creature whose presence breaks any low-NEX mind."""
    presence = DisturbingPresence(dc, dice, 6, None, 400)
    return spawn_threat(replace(KERBEROS_LIKE, disturbing_presence=presence))


def test_mental_parts_of_a_hit_cost_san_and_not_hp() -> None:
    agent = fighter()
    strike(Random(1), MIND_BITE, agent)
    assert agent.max_hit_points - agent.hit_points == 1 + 4  # no RD without protection
    assert agent.max_sanity - agent.sanity == 1 + 6


def test_disturbing_presence_drives_a_rookie_party_insane() -> None:
    party = [fighter(5), fighter(5)]
    result = run_combat(Random(2), party, [dreadful()], reactions=care(), max_rounds=10)
    assert all(agent.sanity == 0 for agent in party)
    assert result.tpk and result.agent_statuses == (Status.INSANE, Status.INSANE)
    assert result.agent_deaths == 0 and result.agents_down == 2


def test_presence_lowers_san_without_taking_out_a_steady_party() -> None:
    party = [fighter(5), fighter(5)]
    run_combat(Random(2), party, [dreadful(dc=10, dice=1)], reactions=care(), max_rounds=1)
    assert all(0 < agent.sanity < agent.max_sanity for agent in party)


def test_without_care_rules_nobody_loses_san() -> None:
    party = [fighter(5)]
    run_combat(Random(2), party, [dreadful()], max_rounds=2)
    assert party[0].sanity == party[0].max_sanity


def test_a_field_medic_lowers_the_tpk_rate() -> None:
    def tpk_rate(trail_id: str | None) -> float:
        tpks = 0
        for seed in range(300):
            medic = trail_agent("specialist", trail_id, 40, "machete", grades={"medicine": 5})
            party = [fighter(), fighter(), medic]
            threats = [spawn_threat(CAIMAN, copy) for copy in (1, 2, 3)]
            tpks += run_combat(Random(seed), party, threats, reactions=care()).tpk
        return tpks / 300

    assert tpk_rate("field_medic") < tpk_rate(None) - 0.05


def context_for(being: Being, *others: Being) -> TurnContext:
    return TurnContext(Random(1), being, [being, *others], care())


def test_an_agent_cares_instead_of_attacking_when_it_is_worth_more() -> None:
    medic = trail_agent("specialist", "field_medic", 40, "machete", grades={"medicine": 5})
    ally, target = fighter(), dummy(hit_points=10)
    ally.hit_points = 1
    play_plan(context_for(medic, ally, target), plan_turn(medic, target), target)
    assert ally.hit_points > 1 and target.hit_points == 10


def test_an_agent_attacks_when_the_plan_beats_care() -> None:
    medic = trail_agent("specialist", "field_medic", 40, "machete", grades={"melee": 15})
    ally, target = fighter(), dummy(hit_points=10_000)
    ally.hit_points -= 1
    plan = TurnPlan(replace(medic.attacks[0], check=SURE))
    play_plan(context_for(medic, ally, target), plan, target)
    assert ally.hit_points == ally.max_hit_points - 1 and target.hit_points < 10_000


def test_a_turn_with_nothing_worth_buying_plays_no_care() -> None:
    agent, target = fighter(), dummy()
    agent.hit_points -= 3
    hopeless = TurnPlan(replace(agent.attacks[0], check=HOPELESS))
    play_plan(context_for(agent, target), hopeless, target)
    assert agent.hit_points == agent.max_hit_points - 3


def test_a_cast_damage_ritual_costs_san() -> None:
    caster, target = trail_agent("occultist", None, 25, "machete"), dummy()
    caster.skills, full = {"occultism": HOPELESS}, caster.max_sanity
    plan = plan_turn(caster, target, allies_standing=False)
    assert plan.ritual is not None and plan_value(caster, plan, target) > 0
    play_plan(context_for(caster, target), plan, target)
    assert caster.sanity == full - plan.ritual.cost


def test_amaldicoar_arma_at_the_turn_start_costs_san() -> None:
    blade, target = trail_agent("occultist", "paranormal_blade", 10, "machete"), dummy()
    blade.skills, full = {"occultism": HOPELESS}, blade.max_sanity
    start_turn(blade, [blade, target], sanity_payer(Random(1), care()))
    assert blade.sanity == full - 2  # 1 PE + 1 for the move action
