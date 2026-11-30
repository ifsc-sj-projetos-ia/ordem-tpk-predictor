"""Trail reactions played on someone else's turn (configs/trails.yaml, docs/adr/0009):
Cai Dentro pulls an enemy's attack onto the taunter, Inspirar Confiança lets an ally reroll
a missed attack. Each is scored in expected HP against its PE (``reaction_worth``).

Duro de Matar and Abraçar a Dor halve a hit inside ``attack.strike``
(``trail_runtime.halve_damage``).
shortcut: Inspirar Confiança only rerolls attack tests, the tests the simulator rolls most;
upgrade when saves and first aid should get it too.
"""

from collections.abc import Callable, Sequence
from dataclasses import replace
from random import Random

from ordem_tpk.rules.attack import expected_damage, hit_probability
from ordem_tpk.rules.being import Attack, Being
from ordem_tpk.rules.dice import roll_test
from ordem_tpk.rules.reactions import CombatReactions, per_strike_damage
from ordem_tpk.rules.rituals import save_check
from ordem_tpk.rules.scoring import Option, best_option, fight_worth
from ordem_tpk.rules.trail_runtime import effects_of, pay_reaction, reaction_worth
from ordem_tpk.rules.trails import TrailEffect

TAUNT_DC_BASE = 10  # 10 + PE limit + attribute, rulebook p. 78


def taunt_dc(taunter: Being, effect: TrailEffect) -> int:
    """Cai Dentro's DC: 10 + the taunter's PE limit + its Vigor (rulebook p. 27, 78).

    ``taunt_dc(trooper_at_nex_40, come_at_me) == 10 + 8 + 3``
    """
    attribute = str(effect.params.get("dc_attribute"))
    return TAUNT_DC_BASE + taunter.powers.effort_limit + taunter.attributes.get(attribute, 0)


def harm(attack: Attack, victim: Being, attacker: Being) -> float:
    """Expected HP ``attack`` costs the party on ``victim``, plus the victim's fight worth when
    the expected damage drops it.

    ``harm(claws, frail_agent, zombie) > harm(claws, trooper, zombie)``
    """
    damage = expected_damage(attack, victim.defense, victim.defenses)
    return damage + (fight_worth(victim, attacker) if damage >= victim.hit_points else 0.0)


def taunted_target(
    rng: Random, attacker: Being, attack: Attack, target: Being, order: Sequence[Being]
) -> Being:
    """Whom ``attacker`` really attacks: ``target``, or an ally of it whose Cai Dentro is worth
    its PE and the attacker fails to resist; a passed Will save makes it immune for the scene.

    ``taunted_target(rng, zombie, claws, frail_agent, order)`` -> the trooper on a failed save.
    """
    options = [
        option
        for taunter in order
        if taunter.side is target.side and taunter is not target and taunter.is_active
        for effect in effects_of(taunter, "taunt")
        for option in _taunt_option(attacker, attack, target, taunter, effect)
    ]
    option = best_option(options, target.policy)
    return target if option is None else option.payload(rng)


def _taunt_option(
    attacker: Being, attack: Attack, target: Being, taunter: Being, effect: TrailEffect
) -> list[Option[Callable[[Random], Being]]]:
    immune = f"taunt:{id(attacker)}"
    if effect.cost > taunter.effort_points or immune in taunter.trail_state.used_this_scene:
        return []
    check, dc = save_check(attacker, str(effect.params.get("save"))), taunt_dc(taunter, effect)
    failed = 1 - hit_probability(check, dc)
    moved = failed * (harm(attack, target, attacker) - harm(attack, taunter, attacker))

    def taunt(rng: Random) -> Being:
        pay_reaction(taunter, effect.cost)
        if roll_test(rng, check.dice, check.bonus).total < dc:
            return taunter
        taunter.trail_state.used_this_scene.add(immune)
        return target

    return [Option("taunt", effect.cost, reaction_worth(moved, effect.cost), taunt)]


def reroll_miss(  # noqa: PLR0913 - the missed strike, its sides, the dice and the reactions
    rng: Random,
    reactions: CombatReactions,
    attack: Attack,
    *,
    attacker: Being,
    target: Being,
    order: Sequence[Being],
) -> int:
    """Inspirar Confiança on a missed strike of ``attacker``: an ally pays to reroll it when the
    strike's expected damage beats the PE (rulebook p. 27); the hits it adds.

    ``reroll_miss(rng, reactions, katana, attacker=fighter, target=zombie, order=order)`` -> 0 or 1
    """
    strike = replace(attack, count=1)
    gain = per_strike_damage(attack, target.defense, target)
    options = [
        Option("reroll", effect.cost, reaction_worth(gain, effect.cost), (ally, effect.cost))
        for ally in order
        if ally.side is attacker.side and ally is not attacker and ally.is_active
        for effect in effects_of(ally, "reroll")
        if effect.cost <= ally.effort_points
    ]
    option = best_option(options, attacker.policy)
    if option is None:
        return 0
    pay_reaction(*option.payload)
    return reactions.resolve(rng, strike, attacker, target)
