"""Turn-time bookkeeping of PE and trail states: the limit left, paying, being hurt.

Every PE a being spends in a turn counts against its PE limit (rulebook p. 23); the first
ability of a turn is always allowed, the rest must fit what is left. Presença Poderosa adds
to the limit only for rituals, and Poder do Flagelo pays ritual PE with HP (p. 34-35).
"""

from ordem_tpk.rules.being import Being
from ordem_tpk.rules.trail_build import with_resistances
from ordem_tpk.rules.trails import TrailEffect

HURT_KINDS = frozenset({"defense_bonus", "damage_resistance"})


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
