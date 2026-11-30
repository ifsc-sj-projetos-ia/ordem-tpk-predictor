"""How a being spends its turn and its PE (docs/adr/0008).

Ritual policy (occultists, rulebook p. 119-132): with PE for it, cast the unlocked damage
ritual with the most expected damage on the target (ties to the higher circle) instead of
attacking. A sustained ritual counts ``SUSTAINED_STRIKES`` strikes: the cast plus the two
ticks a target needs at least to pass two saves in a row (p. 132). Skipped:
- a ritual expected to hurt the target less than the free weapon attack would (a
  resistant or immune target, a strong save);
- a ritual that hits allies (Deflagração de Energia) while any ally still stands, since the
  simulator has no positions to keep allies out of the area;
- a sustained ritual while the caster already sustains one (one at a time, p. 120).
A ritual's base cost is its minimum, which the PE limit always allows (p. 23); an advanced
form (discente, verdadeiro) must fit the limit left this turn (p. 121), so the policy pays
for the strongest form the limit allows.

Ataque Especial policy (rulebook p. 24), one step per attack, paid from the turn's PE:
- a likely miss (hit chance below ``LIKELY_HIT``) gets the cheapest step that makes the hit
  likely, on the attack test; when no step can, the PE is kept for a target it can hit;
- a likely hit gets the largest step on the damage roll, since the test needs no help.

A finite ``DecisionPolicy`` (docs/adr/0013) draws each of these choices by softmax over the
same expected damage: the weapon (``best_attack``), the ritual against the weapon attack,
and the step against keeping the PE, among the steps the rule above would consider (every
damage step on a likely hit, the cheapest step that makes the hit likely otherwise).
"""

from dataclasses import dataclass, replace

from ordem_tpk.rules.attack import best_attack, expected_damage, hit_probability
from ordem_tpk.rules.being import Attack, Being
from ordem_tpk.rules.policy import OPTIMAL_POLICY, DecisionPolicy
from ordem_tpk.rules.powers import AttackBoost, DamageRitual
from ordem_tpk.rules.rituals import PASSES_TO_END, expected_ritual_damage
from ordem_tpk.rules.trail_runtime import can_spend, limit_left

LIKELY_HIT = 0.5
BASIC_FORM = "basic"
SUSTAINED_STRIKES = 1 + PASSES_TO_END


@dataclass(frozen=True)
class TurnPlan:
    """What a being does this turn: cast ``ritual`` if set, else make ``attack``; and the PE
    it pays for it."""

    attack: Attack
    effort_cost: int = 0
    ritual: DamageRitual | None = None


def plan_turn(
    attacker: Being,
    target: Being,
    *,
    allies_standing: bool = True,
    sustaining: bool = False,
    policy: DecisionPolicy = OPTIMAL_POLICY,
) -> TurnPlan:
    """A ritual or the best attack against ``target``, per the policies above.

    ``plan_turn(combatant, zombie).effort_cost`` -> 2 when +5 turns a miss into a hit.
    """
    attack = best_attack(attacker, target, policy)
    weapon_damage = expected_damage(attack, target.defense, target.defenses)
    ritual = choose_ritual(
        attacker, target, allies_standing, sustaining, weapon_damage, policy=policy
    )
    if ritual is not None:
        return TurnPlan(attack, ritual.cost, ritual)
    steps = affordable_steps(attacker)
    if not steps:
        return TurnPlan(attack)
    if hit_probability(attack.check, target.defense) >= LIKELY_HIT:
        plans = [TurnPlan(_with_damage_bonus(attack, s.bonus), s.cost) for s in steps]
        step = max(steps, key=lambda option: option.bonus)
        best = TurnPlan(_with_damage_bonus(attack, step.bonus), step.cost)
        return _boost_or_keep(policy, TurnPlan(attack), best, plans, target)
    reaching = [step for step in steps if _boosted_hit(attack, step, target) >= LIKELY_HIT]
    if not reaching:
        return TurnPlan(attack)
    step = min(reaching, key=lambda option: option.cost)
    best = TurnPlan(_with_test_bonus(attack, step.bonus), step.cost)
    return _boost_or_keep(policy, TurnPlan(attack), best, [best], target)


def _boost_or_keep(
    policy: DecisionPolicy, plain: TurnPlan, best: TurnPlan, plans: list[TurnPlan], target: Being
) -> TurnPlan:
    """``best`` for an optimal policy; else a softmax draw over ``plans`` and ``plain``."""
    if policy.optimal:
        return best
    return policy.sample(
        [plain, *plans], lambda plan: expected_damage(plan.attack, target.defense, target.defenses)
    )


def choose_ritual(  # noqa: PLR0913 - the turn's state plus the policy that weighs it
    caster: Being,
    target: Being,
    allies_standing: bool,
    sustaining: bool,
    floor: float = 0.0,
    *,
    policy: DecisionPolicy = OPTIMAL_POLICY,
) -> DamageRitual | None:
    """The ritual the policy above casts at ``target``, or None to attack instead; a ritual
    must beat ``floor``, the expected damage of the weapon attack, and fit the PE and the
    limit left this turn. A finite ``policy`` draws among those rituals and the attack.

    ``choose_ritual(occultist, zombie, allies_standing=True, sustaining=False).circle``
    """
    dc = caster.powers.ritual_dc
    usable = [
        ritual
        for ritual in caster.powers.rituals
        if _affordable(caster, ritual)
        and not (ritual.hits_allies and allies_standing)
        and not (ritual.sustained and sustaining)
    ]
    ranked = [(_ritual_value(ritual, dc, target), ritual.circle, ritual) for ritual in usable]
    hurting = [entry for entry in ranked if entry[0] > floor]
    if not hurting:
        return None
    if policy.optimal:
        return max(hurting, key=lambda entry: entry[:2])[2]
    values = {id(ritual): value for value, _, ritual in hurting}
    return policy.sample(
        [None, *(ritual for _, _, ritual in hurting)],
        lambda ritual: floor if ritual is None else values[id(ritual)],
    )


def _affordable(caster: Being, ritual: DamageRitual) -> bool:
    within_limit = ritual.form == BASIC_FORM or ritual.cost <= limit_left(caster, for_ritual=True)
    return within_limit and can_spend(caster, ritual.cost, for_ritual=True)


def _ritual_value(ritual: DamageRitual, dc: int, target: Being) -> float:
    strikes = SUSTAINED_STRIKES if ritual.sustained else 1
    return strikes * expected_ritual_damage(ritual, dc, target)


def affordable_steps(being: Being) -> list[AttackBoost]:
    """Ataque Especial steps the being can pay now: within its PE and the limit left this
    turn, where the cheapest step is always allowed as the turn's first spend (rulebook p. 23).

    ``affordable_steps(combatant_at_nex_5) == [AttackBoost(5, 2, 5)]`` with limit 1.
    """
    steps = being.powers.special_attack
    if not steps:
        return []
    cap = limit_left(being)
    if being.trail_state.spent == 0:
        cap = max(cap, min(step.cost for step in steps))
    return [step for step in steps if step.cost <= min(cap, being.effort_points)]


def expected_turn_damage(attacker: Being, target: Being, allies_standing: bool = True) -> float:
    """Expected damage on ``target`` of the turn ``plan_turn`` picks, with the attacker's
    current PE.

    shortcut: counts only the first strike on ``target``; an area ritual's other targets and
    a sustained ritual's later strikes are left out. Upgrade if the features need them.
    ``expected_turn_damage(combatant, zombie) > expected_damage(sword, zombie.defense, ...)``
    """
    plan = plan_turn(attacker, target, allies_standing=allies_standing)
    if plan.ritual is not None:
        return expected_ritual_damage(plan.ritual, attacker.powers.ritual_dc, target)
    return expected_damage(plan.attack, target.defense, target.defenses)


def _boosted_hit(attack: Attack, step: AttackBoost, target: Being) -> float:
    return hit_probability(_with_test_bonus(attack, step.bonus).check, target.defense)


def _with_test_bonus(attack: Attack, bonus: int) -> Attack:
    return replace(attack, check=replace(attack.check, bonus=attack.check.bonus + bonus))


def _with_damage_bonus(attack: Attack, bonus: int) -> Attack:
    weapon_damage, *extra = attack.damage
    boosted = replace(weapon_damage, bonus=weapon_damage.bonus + bonus)
    return replace(attack, damage=(boosted, *extra))
