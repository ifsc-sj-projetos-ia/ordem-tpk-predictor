"""Turn-time bookkeeping of PE and trail states: the limit left, paying, being hurt.

Every PE a being spends in a turn counts against its PE limit (rulebook p. 23); the first
ability of a turn is always allowed, the rest must fit what is left. Presença Poderosa adds
to the limit only for rituals, and Poder do Flagelo pays ritual PE with HP (p. 34-35).
"""

from collections.abc import Iterable

from ordem_tpk.rules.being import Being, Status
from ordem_tpk.rules.trail_build import with_resistances
from ordem_tpk.rules.trails import TrailEffect

HURT_KINDS = frozenset({"defense_bonus", "damage_resistance"})
# The element damage types; every other one is non-paranormal (configs/trails.yaml).
PARANORMAL_TYPES = frozenset({"blood", "death", "knowledge", "energy", "fear"})
# shortcut: a PE spent on a reaction is valued at 1 HP; upgrade to the PE's value on the
# agent's own turn when the softmax policy lands.
EFFORT_POINT_HP = 1.0


def effects_of(being: Being, kind: str) -> list[TrailEffect]:
    """The being's combat-time trail effects of ``kind``.

    ``effects_of(operator, "extra_action")`` -> Surto de Adrenalina, Sempre Alerta
    """
    return [effect for effect in being.powers.trail_effects if effect.kind == kind]


def limit_left(being: Being, for_ritual: bool = False) -> int:
    """PE the being may still spend this turn under its limit.

    ``limit_left(agent) == agent.powers.effort_limit`` at the start of a turn.
    """
    bonus = being.powers.ritual_effort_bonus if for_ritual else 0
    return being.powers.effort_limit + bonus - being.trail_state.spent


def spendable(being: Being, for_ritual: bool = False) -> int:
    """PE the being can pay right now; a flagellant adds the HP it can spare for rituals,
    keeping more than half its HP, as a sensible player would.

    ``spendable(occultist) == occultist.effort_points`` without Poder do Flagelo.
    """
    per_effort = _hit_points_per_effort(being) if for_ritual else 0
    if not per_effort:
        return being.effort_points
    spare = max(being.hit_points - being.max_hit_points // 2 - 1, 0)
    return being.effort_points + spare // per_effort


def can_spend(being: Being, cost: int, for_ritual: bool = False) -> bool:
    """Whether ``cost`` PE fit both the being's PE and the limit left this turn.

    ``can_spend(combatant, 5)`` is True on a fresh turn with 5 PE, whatever the limit.
    """
    fits_limit = being.trail_state.spent == 0 or cost <= limit_left(being, for_ritual)
    return fits_limit and cost <= spendable(being, for_ritual)


def pay_effort(being: Being, cost: int, for_ritual: bool = False) -> None:
    """Spend ``cost`` PE this turn; a flagellant's ritual shortfall comes out of HP.

    ``pay_effort(combatant, 5)`` -> 5 PE fewer and 5 more spent this turn.
    """
    from_effort = min(cost, being.effort_points)
    being.effort_points -= from_effort
    being.trail_state.spent += cost
    shortfall = cost - from_effort
    if shortfall and for_ritual:
        being.hit_points -= shortfall * _hit_points_per_effort(being)


def _hit_points_per_effort(being: Being) -> int:
    rates = [e.number("hit_points_per_effort") for e in effects_of(being, "effort_from_hit_points")]
    return max(rates, default=0)


def refresh_hurt_bonus(being: Being) -> None:
    """Add or remove the "while hurt" bonuses (Inquebrável, rulebook p. 27) as the being
    crosses half its max HP (hurt, p. 311).

    ``refresh_hurt_bonus(trooper)`` after damage -> +5 Defense and RD 5 once hurt.
    """
    if not being.powers.trail_effects:
        return
    effects = [
        e for e in being.powers.trail_effects if e.condition == "hurt" and e.kind in HURT_KINDS
    ]
    hurt = being.hit_points * 2 <= being.max_hit_points
    if not effects or hurt == being.trail_state.hurt_bonus:
        return
    sign = 1 if hurt else -1
    being.trail_state.hurt_bonus = hurt
    defense = sum(e.number("value") for e in effects if e.kind == "defense_bonus")
    being.defense += sign * defense
    resistances = [e for e in effects if e.kind == "damage_resistance"]
    being.defenses = with_resistances(being.defenses, resistances, {}, sign)


def paranormal_save_bonus(being: Being) -> int:
    """Bonus on saves against paranormal effects (Mente Sã, rulebook p. 35).

    ``paranormal_save_bonus(intuitive_occultist) == 5``
    """
    bonuses = effects_of(being, "save_bonus")
    return sum(e.number("value") for e in bonuses if e.condition in (None, "paranormal_effect"))


def takes_nothing_on_save(being: Being, save: str) -> bool:
    """Whether a passed ``save`` against a paranormal "half" effect takes nothing
    (Inabalável, rulebook p. 35).

    ``takes_nothing_on_save(unshakable_occultist, "will") is True``
    """
    return any(e.params.get("save") == save for e in effects_of(being, "no_damage_on_save"))


def acts_while_dying(being: Being) -> bool:
    """A dying agent still acting: woken by healing (HP above 0, still dying, p. 88) or with
    Inquebrável (rulebook p. 27). Dying still counts as down for the TPK.

    ``acts_while_dying(healed_dying_agent) is True``
    """
    if being.status is not Status.DYING:
        return False
    return being.hit_points > 0 or bool(effects_of(being, "act_while_dying"))


def pay_reaction(being: Being, cost: int) -> None:
    """Spend ``cost`` PE on a reaction out of the being's turn: the PE limit counts a turn's
    own spending only (rulebook p. 23, 85).

    ``pay_reaction(trooper, 2)``
    """
    being.effort_points -= cost


def reaction_worth(saved: float, cost: int) -> float:
    """A reaction's score: the HP it saves or deals, less its PE at ``EFFORT_POINT_HP`` each.

    >>> reaction_worth(6.0, 2)
    4.0
    """
    return saved - cost * EFFORT_POINT_HP


def halve_damage(being: Being, amount: int, damage_types: Iterable[str]) -> int:
    """``amount`` after Duro de Matar or Abraçar a Dor, when their reaction is worth its PE
    (rulebook p. 27, 35): halves one hit, the non-paranormal ones, or any from NEX 85.

    ``halve_damage(trooper, 20, ["slashing"]) == 10`` with 2 PE to spare.
    """
    paranormal = not PARANORMAL_TYPES.isdisjoint(damage_types)
    usable = [
        e.cost
        for e in effects_of(being, "halve_damage")
        if e.cost <= being.effort_points and not (paranormal and e.condition)
    ]
    if not usable or amount <= 0:
        return amount
    cost = min(usable)
    if reaction_worth(amount - amount // 2, cost) <= 0:
        return amount
    pay_reaction(being, cost)
    return amount // 2
