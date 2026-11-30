"""How a being spends its turn and its PE (docs/adr/0008).

Ataque Especial policy (rulebook p. 24), one step per attack, paid from the turn's PE:
- a likely miss (hit chance below ``LIKELY_HIT``) gets the cheapest step that makes the hit
  likely, on the attack test; when no step can, the PE is kept for a target it can hit;
- a likely hit gets the largest step on the damage roll, since the test needs no help.
"""

from dataclasses import dataclass, replace

from ordem_tpk.rules.attack import best_attack, expected_damage, hit_probability
from ordem_tpk.rules.being import Attack, Being
from ordem_tpk.rules.powers import AttackBoost

LIKELY_HIT = 0.5


@dataclass(frozen=True)
class TurnPlan:
    """The attack a being makes this turn and the PE it pays for it."""

    attack: Attack
    effort_cost: int = 0


def plan_turn(attacker: Being, target: Being) -> TurnPlan:
    """The best attack against ``target``, boosted by Ataque Especial per the policy above.

    ``plan_turn(combatant, zombie).effort_cost`` -> 2 when +5 turns a miss into a hit.
    """
    attack = best_attack(attacker, target)
    steps = affordable_steps(attacker)
    if not steps:
        return TurnPlan(attack)
    if hit_probability(attack.check, target.defense) >= LIKELY_HIT:
        step = max(steps, key=lambda option: option.bonus)
        return TurnPlan(_with_damage_bonus(attack, step.bonus), step.cost)
    reaching = [step for step in steps if _boosted_hit(attack, step, target) >= LIKELY_HIT]
    if not reaching:
        return TurnPlan(attack)
    step = min(reaching, key=lambda option: option.cost)
    return TurnPlan(_with_test_bonus(attack, step.bonus), step.cost)


def affordable_steps(being: Being) -> list[AttackBoost]:
    """Ataque Especial steps the being can pay now: within its PE and the turn limit, where
    the cheapest step is always allowed even above the limit (rulebook p. 23).

    ``affordable_steps(combatant_at_nex_5) == [AttackBoost(5, 2, 5)]`` with limit 1.
    """
    steps = being.powers.special_attack
    if not steps:
        return []
    cap = max(being.powers.effort_limit, min(step.cost for step in steps))
    return [step for step in steps if step.cost <= min(cap, being.effort_points)]


def expected_turn_damage(attacker: Being, target: Being) -> float:
    """Expected damage of the turn ``plan_turn`` picks, with the attacker's current PE.

    ``expected_turn_damage(combatant, zombie) > expected_damage(sword, zombie.defense, ...)``
    """
    plan = plan_turn(attacker, target)
    return expected_damage(plan.attack, target.defense, target.defenses)


def _boosted_hit(attack: Attack, step: AttackBoost, target: Being) -> float:
    return hit_probability(_with_test_bonus(attack, step.bonus).check, target.defense)


def _with_test_bonus(attack: Attack, bonus: int) -> Attack:
    return replace(attack, check=replace(attack.check, bonus=attack.check.bonus + bonus))


def _with_damage_bonus(attack: Attack, bonus: int) -> Attack:
    weapon_damage, *extra = attack.damage
    boosted = replace(weapon_damage, bonus=weapon_damage.bonus + bonus)
    return replace(attack, damage=(boosted, *extra))
