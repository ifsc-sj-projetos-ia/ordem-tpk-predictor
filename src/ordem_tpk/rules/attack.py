"""Attack resolution and its closed-form expectations (rulebook p. 82)."""

from random import Random

from ordem_tpk.rules.being import Attack, Being, CheckBonus
from ordem_tpk.rules.damage import DamageDefenses, roll_component, total_damage_taken
from ordem_tpk.rules.dice import D20_SIDES, dice_pool, roll_test
from ordem_tpk.rules.wounds import apply_damage


def face_probability_at_least(check: CheckBonus, face: int) -> float:
    """Probability that the kept d20 face is >= ``face``.

    >>> face_probability_at_least(CheckBonus(1, 0), 19)
    0.1
    """
    if face <= 1:
        return 1.0
    if face > D20_SIDES:
        return 0.0
    pool = dice_pool(check.dice)
    if pool.keep_highest:
        return 1 - ((face - 1) / D20_SIDES) ** pool.count
    return ((D20_SIDES + 1 - face) / D20_SIDES) ** pool.count


def hit_probability(check: CheckBonus, defense: int) -> float:
    """Probability that an attack check meets the target's Defense.

    >>> round(hit_probability(CheckBonus(2, 5), 17), 4)
    0.6975
    """
    return face_probability_at_least(check, defense - check.bonus)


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
        ((part.damage_type, part.average) for part in attack.damage), defenses
    )
    critical_extra = sum(
        part.dice * (part.sides + 1) / 2 * (attack.multiplier - 1)
        for part in attack.damage
        if part.multiplies
    )
    per_attack = (
        hit_probability(attack.check, defense) * normal
        + critical_probability(attack, defense) * critical_extra
    )
    return attack.count * per_attack


def best_attack(attacker: Being, target: Being) -> Attack:
    """The attack option with the highest expected damage against ``target`` (docs/adr/0002).

    A caiman with ``(claws, bite)`` picks the bite against a high-Defense target:
    ``best_attack(caiman, agent) is bite``.
    """
    if not attacker.attacks:
        raise ValueError(f"being {attacker.name!r} has no attack options; expected at least one")
    return max(
        attacker.attacks,
        key=lambda option: expected_damage(option, target.defense, target.defenses),
    )


def resolve_attack(rng: Random, attack: Attack, target: Being) -> None:
    """Roll every attack of one action and apply the damage to ``target``.

    Stops early once the target drops, so later attacks of the action are not wasted rolls:
    ``resolve_attack(rng, zombie_claws, agent)``.
    """
    for _ in range(attack.count):
        if not target.is_active:
            return
        strike(rng, attack, target)


def strike(
    rng: Random, attack: Attack, target: Being, defense_bonus: int = 0, resistance: int = 0
) -> bool:
    """Roll one attack of ``attack`` at ``target`` and apply its damage; True on a hit.

    ``defense_bonus`` adds to the target's Defense (dodge) and ``resistance`` comes off the
    damage after the target's own defenses (block), both for this attack only (p. 88):
    ``strike(rng, zombie_claws, agent, defense_bonus=5)``.
    """
    roll = roll_test(rng, attack.check.dice, attack.check.bonus)
    if roll.total < target.defense + defense_bonus:
        return False
    multiplier = attack.multiplier if roll.kept_face >= attack.threat_range else 1
    rolled = [(part.damage_type, roll_component(rng, part, multiplier)) for part in attack.damage]
    taken = int(total_damage_taken(rolled, target.defenses))
    apply_damage(rng, target, max(taken - resistance, 0))
    return True
