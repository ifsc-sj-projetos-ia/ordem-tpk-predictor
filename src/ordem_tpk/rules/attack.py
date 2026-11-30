"""Attack resolution and its closed-form expectations (rulebook p. 82)."""

from dataclasses import replace
from random import Random

from ordem_tpk.rules.being import Attack, Being, CheckBonus
from ordem_tpk.rules.damage import (
    DamageComponent,
    DamageDefenses,
    roll_component,
    total_damage_taken,
)
from ordem_tpk.rules.dice import D20_SIDES, dice_pool, roll_test
from ordem_tpk.rules.policy import OPTIMAL_POLICY, DecisionPolicy
from ordem_tpk.rules.sanity import MENTAL, take_mental_damage
from ordem_tpk.rules.trail_runtime import halve_damage
from ordem_tpk.rules.wounds import apply_damage


def face_probability_at_least(check: CheckBonus, face: int, dice_modifier: int = 0) -> float:
    """Probability that the kept d20 face is >= ``face``, with ``dice_modifier`` dice more
    (or fewer) in the pool.

    >>> face_probability_at_least(CheckBonus(1, 0), 19)
    0.1
    """
    if face <= 1:
        return 1.0
    if face > D20_SIDES:
        return 0.0
    pool = dice_pool(check.dice, dice_modifier)
    if pool.keep_highest:
        return 1 - ((face - 1) / D20_SIDES) ** pool.count
    return ((D20_SIDES + 1 - face) / D20_SIDES) ** pool.count


def hit_probability(check: CheckBonus, defense: int, dice_modifier: int = 0) -> float:
    """Probability that a check meets ``defense`` (a Defense or a DC).

    >>> round(hit_probability(CheckBonus(2, 5), 17), 4)
    0.6975
    """
    return face_probability_at_least(check, defense - check.bonus, dice_modifier)


def critical_probability(attack: Attack, defense: int) -> float:
    """Probability of a critical: the attack must hit with a face in the threat range.

    >>> claws = Attack("claws", 1, CheckBonus(1, 0), ())
    >>> critical_probability(claws, 10)
    0.05
    """
    needed_face = max(attack.threat_range, defense - attack.check.bonus)
    return face_probability_at_least(attack.check, needed_face)


def expected_damage(attack: Attack, defense: int, defenses: DamageDefenses) -> float:
    """Expected damage of one action with ``attack`` against a target.

    Defenses are applied to the average roll, an approximation that is exact without resistance
    (with resistance, low rolls floor at 0, so the true mean is slightly higher).

    >>> from ordem_tpk.rules.damage import DamageComponent
    >>> knife = Attack("knife", 1, CheckBonus(1, 0), (DamageComponent(1, 4, 0, "slashing"),))
    >>> round(expected_damage(knife, 11, DamageDefenses()), 4)
    1.5
    """
    normal = total_damage_taken(
        ((part.damage_type, part.average) for part in attack.damage),
        defenses_against(attack, defenses),
    )
    critical_extra = sum(
        _critical_dice(part, attack) - part.dice * (part.sides + 1) / 2 for part in attack.damage
    )
    per_attack = (
        hit_probability(attack.check, defense) * normal
        + critical_probability(attack, defense) * critical_extra
    )
    return attack.count * per_attack


def _critical_dice(part: DamageComponent, attack: Attack) -> float:
    """Expected dice total of ``part`` on a critical, before its flat bonus."""
    multiplier = attack.multiplier if part.multiplies else 1
    per_die = part.sides if attack.max_on_critical else (part.sides + 1) / 2
    return part.dice * multiplier * per_die


def pierced(defenses: DamageDefenses, ignored: int) -> DamageDefenses:
    """``defenses`` with every resistance lowered by ``ignored``, never below 0.

    >>> pierced(DamageDefenses({"slashing": 3, "fire": 10}), 5).resistances
    {'slashing': 0, 'fire': 5}
    """
    if not ignored:
        return defenses
    resistances = {kind: max(amount - ignored, 0) for kind, amount in defenses.resistances.items()}
    return replace(defenses, resistances=resistances)


def defenses_against(attack: Attack, defenses: DamageDefenses) -> DamageDefenses:
    """``defenses`` as ``attack`` meets them: its ignored RD (Perfurante) taken off, and an
    aimed shot past the immunities it bypasses (Corpo Fechado, rulebook p. 211).

    >>> rifle = Attack("rifle", 1, CheckBonus(1, 0), (), aimed=True)
    >>> defenses_against(rifle, DamageDefenses(immunities=frozenset({"ballistic"}),
    ...     aimed_ignores=frozenset({"ballistic"}))).immunities
    frozenset()
    """
    defenses = pierced(defenses, attack.ignore_resistance)
    if not (attack.aimed and defenses.aimed_ignores):
        return defenses
    return replace(defenses, immunities=defenses.immunities - defenses.aimed_ignores)


def best_attack(attacker: Being, target: Being, policy: DecisionPolicy = OPTIMAL_POLICY) -> Attack:
    """The attack option with the highest expected damage against ``target`` (docs/adr/0002);
    a finite ``policy`` draws it by softmax over the same expected damage.

    A caiman with ``(claws, bite)`` picks the bite against a high-Defense target:
    ``best_attack(caiman, agent) is bite``.
    """
    if not attacker.attacks:
        raise ValueError(f"being {attacker.name!r} has no attack options; expected at least one")

    def value(option: Attack) -> float:
        return expected_damage(option, target.defense, target.defenses)

    if policy.optimal:
        return max(attacker.attacks, key=value)
    return policy.sample(attacker.attacks, value)


def resolve_attack(rng: Random, attack: Attack, target: Being) -> int:
    """Roll every attack of one action, apply the damage to ``target`` and return the hits.

    Stops early once the target drops, so later attacks of the action are not wasted rolls:
    ``resolve_attack(rng, zombie_claws, agent)``.
    """
    hits = 0
    for _ in range(attack.count):
        if not target.is_active:
            break
        hits += strike(rng, attack, target)
    return hits


def strike(
    rng: Random, attack: Attack, target: Being, defense_bonus: int = 0, resistance: int = 0
) -> bool:
    """Roll one attack of ``attack`` at ``target`` and apply its damage; True on a hit.

    ``defense_bonus`` adds to the target's Defense (dodge) and ``resistance`` comes off the
    damage after the target's own defenses (block), both for this attack only (p. 88).
    Mental parts go to SAN, never HP (p. 88), and the target may halve the rest (Duro de
    Matar): ``strike(rng, zombie_claws, agent, defense_bonus=5)``.
    """
    roll = roll_test(rng, attack.check.dice, attack.check.bonus)
    if roll.total < target.defense + defense_bonus:
        return False
    critical = roll.kept_face >= attack.threat_range
    rolled = [(part.damage_type, _roll_part(rng, attack, part, critical)) for part in attack.damage]
    take_mental_damage(target, sum(amount for kind, amount in rolled if kind == MENTAL))
    physical = [(kind, amount) for kind, amount in rolled if kind != MENTAL]
    taken = int(total_damage_taken(physical, defenses_against(attack, target.defenses)))
    taken = max(taken - resistance, 0)
    if target.powers.trail_effects:
        taken = halve_damage(target, taken, (kind for kind, _ in physical))
    apply_damage(rng, target, taken)
    return True


def _roll_part(rng: Random, attack: Attack, part: DamageComponent, critical: bool) -> int:
    if critical and attack.max_on_critical:
        return int(_critical_dice(part, attack)) + part.bonus
    return roll_component(rng, part, attack.multiplier if critical else 1)
