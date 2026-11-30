"""Wounds and death: losing HP, dying, massive damage (rulebook p. 88)."""

from random import Random

from ordem_tpk.rules.being import Being, Side, Status
from ordem_tpk.rules.dice import roll_test
from ordem_tpk.rules.trail_runtime import acts_while_dying, refresh_hurt_bonus

DYING_TURNS_TO_DEATH = 3
MASSIVE_DAMAGE_BASE_DC = 15
MASSIVE_DAMAGE_DC_STEP = 2
MASSIVE_DAMAGE_DAMAGE_STEP = 10


def massive_damage_dc(amount: int) -> int:
    """Fortitude DC against massive damage: 15, +2 per 10 damage taken.

    >>> massive_damage_dc(24)
    19
    """
    return MASSIVE_DAMAGE_BASE_DC + MASSIVE_DAMAGE_DC_STEP * (amount // MASSIVE_DAMAGE_DAMAGE_STEP)


def apply_damage(rng: Random, target: Being, amount: int) -> None:
    """Subtract HP and update the target's status.

    Agents at 0 HP start dying; threats at 0 HP are removed (they have no dying rule).
    Massive damage applies to agents only: it sits in the player-character wounds rules.

    >>> from ordem_tpk.rules.being import CheckBonus
    >>> save = CheckBonus(1, 0)
    >>> agent = Being("bianca", Side.PARTY, 12, 20, (), save, save, reflexes=save, will=save)
    >>> apply_damage(Random(1), agent, 25)
    >>> agent.status
    <Status.DYING: 'dying'>
    """
    if amount <= 0:
        return
    target.hit_points = max(target.hit_points - amount, 0)
    refresh_hurt_bonus(target)
    if target.hit_points == 0:
        _drop(target, massive=False)
    elif _fails_massive_damage(rng, target, amount):
        _drop(target, massive=True)


def _fails_massive_damage(rng: Random, target: Being, amount: int) -> bool:
    if target.side is not Side.PARTY or amount * 2 < target.max_hit_points:
        return False
    check = roll_test(rng, target.fortitude.dice, target.fortitude.bonus)
    return check.total < massive_damage_dc(amount)


def _drop(target: Being, *, massive: bool) -> None:
    target.hit_points = 0
    target.care.massive_drop = massive
    target.status = Status.DYING if target.side is Side.PARTY else Status.DEAD


def begin_turn(being: Being) -> bool:
    """Advance the dying count at the start of a turn and say whether the being acts:
    standing, or dying but awake or unbreakable (``acts_while_dying``).

    Starting a third turn dying in the same scene kills the agent.

    >>> from ordem_tpk.rules.being import CheckBonus
    >>> save = CheckBonus(1, 0)
    >>> agent = Being("bianca", Side.PARTY, 12, 20, (), save, save, reflexes=save, will=save)
    >>> begin_turn(agent)
    True
    """
    if being.status is Status.DYING:
        being.dying_turns += 1
        if being.dying_turns >= DYING_TURNS_TO_DEATH:
            being.status = Status.DEAD
    return being.is_active or acts_while_dying(being)
