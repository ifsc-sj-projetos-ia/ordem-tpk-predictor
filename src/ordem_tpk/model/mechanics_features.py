"""Features for the mechanics the HP and damage features miss: the PE the trails spend
after the main action, healing, defensive reactions and surprise.

Each is a closed-form expectation over the encounter's fresh beings, built from the rules'
own scoring helpers; nothing here rolls a die (docs/adr/0014).
"""

from collections.abc import Sequence

from ordem_tpk.rules.attack import best_attack, hit_probability
from ordem_tpk.rules.being import Being, Side
from ordem_tpk.rules.effort_budget import BOOSTS, FREE_RITUAL, attack_value, plan_value
from ordem_tpk.rules.healing import CareRules, first_aid_check
from ordem_tpk.rules.reactions import ReactionRules, guard_scores
from ordem_tpk.rules.ritual_buffs import buff_candidates
from ordem_tpk.rules.scoring import SCENE_ROUNDS
from ordem_tpk.rules.tactics import TurnPlan, plan_turn
from ordem_tpk.rules.trail_runtime import effects_of

# A purchase's (PE cost, expected damage it adds this round).
Purchase = tuple[int, float]


def trail_damage_per_round(party: Sequence[Being], enemies: Sequence[Being]) -> float:
    """Expected damage the party's trail purchases add to one round, past the main action:
    paid techniques, extra attacks and actions, a free ritual and buff rituals, bought
    best-value-per-PE first within each agent's PE limit left after its plan; against the
    threat they help least, each taken as if alone, so one more threat never raises it.

    shortcut: the purchase conditions are a summary of ``rules.effort_budget`` (no taunt, no
    curse on the weapon, no Amplo since each threat is taken alone); upgrade if the gap shows.
    ``trail_damage_per_round([annihilator], [kerberos]) > 0``
    """
    return min(
        sum(_agent_trail_damage(agent, target, party, [target]) for agent in party)
        for target in enemies
    )


def _agent_trail_damage(
    agent: Being, target: Being, party: Sequence[Being], enemies: Sequence[Being]
) -> float:
    plan = plan_turn(agent, target, allies_standing=len(party) > 1)
    room = min(agent.powers.effort_limit, agent.powers.max_effort_points) - plan.effort_cost
    purchases = _purchases(agent, plan, target, party, enemies)
    if plan.ritual is None:
        purchases += _technique_purchases(agent, target)
    gained = 0.0
    for cost, value in sorted(purchases, key=lambda p: p[1] / max(p[0], 1), reverse=True):
        if value <= 0 or cost > room:
            continue
        room -= cost
        gained += value
    return gained


def _technique_purchases(agent: Being, target: Being) -> list[Purchase]:
    attack = best_attack(agent, target)
    base = attack_value(attack, target)
    return [
        (effect.cost, attack_value(BOOSTS[effect.kind](attack, effect, target), target) - base)
        for effect in agent.powers.trail_effects
        if effect.kind in BOOSTS and effect.cost > 0
    ]


def _purchases(
    agent: Being, plan: TurnPlan, target: Being, party: Sequence[Being], enemies: Sequence[Being]
) -> list[Purchase]:
    own = plan_value(agent, plan, target)
    weapon = attack_value(best_attack(agent, target), target)
    allowed = _extra_attack_conditions(agent, plan, len(party) > 1, len(enemies) > 1)
    purchases = [
        (effect.cost, weapon)
        for effect in effects_of(agent, "extra_attack")
        if allowed.get("wide" if effect.params.get("same_attack_roll") else effect.condition)
    ]
    purchases += [
        (effect.cost, own)
        for effect in effects_of(agent, "extra_action")
        if effect.to == "self" and effect.frequency == "once_per_round"
    ]
    purchases += [(effect.cost, own) for effect in effects_of(agent, FREE_RITUAL)]
    buffs = buff_candidates(agent, list(party), list(enemies), target)
    # A scene buff costs this turn's action: its gain spread over the scene, less that turn.
    purchases += [(buff.cost, gain - own / SCENE_ROUNDS) for buff, _, gain in buffs]
    return purchases


def _extra_attack_conditions(
    agent: Being, plan: TurnPlan, allies: bool, more_enemies: bool
) -> dict[str | None, bool]:
    # Which extra-attack conditions this turn meets, as effort_budget._extra_attack_allowed.
    weapon_turn = plan.ritual is None
    return {
        None: weapon_turn,
        "firearm": weapon_turn,
        "wide": weapon_turn and more_enemies,
        "ally_damaged_enemy": allies,
        "standard_action_ritual": not weapon_turn and "melee" in agent.powers.trail_conditions,
    }


def healing_per_scene(party: Sequence[Being]) -> float:
    """Expected HP the party's healing rituals and Paramédico can put back in one scene:
    each agent's best heal once a round for ``SCENE_ROUNDS`` rounds, as many as its PE pay.

    ``healing_per_scene([field_medic]) > 0``
    """
    return sum(_agent_healing(agent) for agent in party)


def _agent_healing(agent: Being) -> float:
    heals: list[Purchase] = [
        (ritual.cost, ritual.heal.average)
        for ritual in agent.powers.healing_rituals
        if ritual.heal is not None
    ]
    heals += [
        (effect.cost, effect.number("dice") * (effect.number("sides") + 1) / 2)
        for effect in effects_of(agent, "heal")
    ]
    effort = agent.powers.max_effort_points
    return (
        max(
            (amount * min(SCENE_ROUNDS, effort // cost if cost else SCENE_ROUNDS))
            for cost, amount in heals
        )
        if heals
        else 0.0
    )


def first_aid_chance(party: Sequence[Being], rules: CareRules | None) -> float:
    """The best first-aid chance in the party against the base DC (p. 46); 0 without care.

    ``first_aid_chance([medic, fighter], catalog.care_rules) > 0.5``
    """
    if rules is None:
        return 0.0
    aid = rules.first_aid
    return max(hit_probability(first_aid_check(agent, aid), aid.dc) for agent in party)


def reaction_damage_saved(
    party: Sequence[Being], threats: Sequence[Being], rules: ReactionRules | None
) -> float:
    """Expected damage the party's dodge and block keep off per round: one reaction per agent
    per round, against the best attack of the threat it guards worst, so one more threat
    never raises it; 0 without reaction rules.

    ``reaction_damage_saved([dodger], [zombie], catalog.reaction_rules) > 0``
    """
    if rules is None:
        return 0.0
    return sum(min(guard_saving(agent, threat, rules) for threat in threats) for agent in party)


def guard_saving(agent: Being, threat: Being, rules: ReactionRules) -> float:
    """Damage ``agent``'s best reaction (dodge or block) keeps off one strike of ``threat``'s
    best attack; 0 when it has neither.

    ``guard_saving(dodger, zombie, catalog.reaction_rules) > 0``
    """
    attack = best_attack(threat, agent)
    scores = guard_scores(attack, threat, agent, rules.reactions, last=True)
    return max(scores.get("dodge", 0.0), scores.get("block", 0.0))


def surprise_flags(surprised: Side | None) -> dict[str, float]:
    """1.0 for the side that starts surprised (rulebook p. 83), 0.0 for the other.

    >>> surprise_flags(Side.PARTY)
    {'party_surprised': 1.0, 'threats_surprised': 0.0}
    """
    return {
        "party_surprised": float(surprised is Side.PARTY),
        "threats_surprised": float(surprised is Side.THREATS),
    }
