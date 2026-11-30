"""Sanity (SAN) in combat: mental damage, Presença Perturbadora, going insane, Acalmar and
the SAN a ritual costs (configs/sanity.yaml, rulebook p. 44, 88, 121, 180, docs/adr/0009).

Only agents track SAN (``Being.max_sanity`` > 0); threats have none, and the simulator never
lets an agent cast a Fear ritual at a creature, which is immune to them (p. 180).
"""

from collections.abc import Sequence
from dataclasses import dataclass
from random import Random

from ordem_tpk.rules.being import Being, CheckBonus, Status
from ordem_tpk.rules.damage import damage_taken
from ordem_tpk.rules.dice import roll_dice_sum, roll_test
from ordem_tpk.rules.trail_runtime import paranormal_save_bonus, takes_nothing_on_save

MENTAL = "mental"


@dataclass(frozen=True)
class PresenceRules:
    """How Presença Perturbadora is rolled (p. 180): ``save`` halves; each creature past the
    one whose presence counts adds ``extra_dice``d``extra_sides``."""

    save: str
    extra_dice: int
    extra_sides: int


@dataclass(frozen=True)
class CalmRules:
    """Diplomacia "Acalmar" (p. 44): a trained ``skill`` test against ``dc`` (+``dc_step`` per
    earlier calm of that ally) leaves a going-insane ally at ``sets_sanity_to`` SAN."""

    skill: str
    dc: int
    dc_step: int
    sets_sanity_to: int


@dataclass(frozen=True)
class RitualSanityRules:
    """What casting costs in SAN (p. 121): a non-Fear ritual tests Occultism against
    ``dc_base`` + its PE and loses that PE in SAN on a failure, and 1 max SAN too when failing
    by ``permanent_fail_by``. Fear rituals (no test, always lose SAN) are never cast: the
    simulator's targets are creatures, which are immune to them (p. 180)."""

    skill: str
    dc_base: int
    permanent_fail_by: int
    permanent_loss: int


@dataclass(frozen=True)
class SanityRules:
    """Everything configs/sanity.yaml says the simulator plays."""

    presence: PresenceRules
    turns_to_insane: int
    calm: CalmRules
    ritual: RitualSanityRules


def is_going_insane(being: Being) -> bool:
    """An agent still standing at SAN 0 (p. 88).

    ``is_going_insane(agent)`` after Presença Perturbadora took its last SAN.
    """
    return being.max_sanity > 0 and being.sanity == 0 and being.is_active


def lose_sanity(being: Being, amount: int) -> None:
    """Take ``amount`` SAN from ``being``, never below 0 (p. 88); no-op without SAN.

    ``lose_sanity(agent, 7)``
    """
    if being.max_sanity > 0:
        being.sanity = max(being.sanity - amount, 0)


def take_mental_damage(being: Being, amount: int) -> None:
    """Mental damage after the being's mental RD (Inabalável) comes off its SAN (p. 88).

    ``take_mental_damage(agent, 12)``
    """
    lose_sanity(being, damage_taken(amount, MENTAL, being.defenses))


def advance_insanity(being: Being, rules: SanityRules) -> None:
    """At the start of its turn, a going-insane agent counts one more turn; the third makes
    it insane, out of the fight (p. 88, docs/adr/0009).

    ``advance_insanity(agent, rules)``
    """
    if not is_going_insane(being):
        return
    being.care.insane_turns += 1
    if being.care.insane_turns >= rules.turns_to_insane:
        being.status = Status.INSANE


def resolve_disturbing_presence(
    rng: Random, party: Sequence[Being], threats: Sequence[Being], rules: PresenceRules
) -> None:
    """Presença Perturbadora once per agent before round 1 (p. 180, docs/adr/0009): the
    highest-VD creature's presence, +dice per other creature with one.

    ``resolve_disturbing_presence(rng, party, threats, rules.presence)``
    """
    presences = [threat.disturbing_presence for threat in threats if threat.disturbing_presence]
    if not presences:
        return
    top = max(presences, key=lambda presence: presence.challenge_value)
    extra = rules.extra_dice * (len(presences) - 1)
    for agent in party:
        if top.immune_from_nex is not None and agent.nex >= top.immune_from_nex:
            continue
        amount = roll_dice_sum(rng, top.dice, top.sides) + roll_dice_sum(
            rng, extra, rules.extra_sides
        )
        take_mental_damage(agent, _after_save(rng, agent, rules.save, top.dc, amount))


def _after_save(rng: Random, agent: Being, save: str, dc: int, amount: int) -> int:
    check = _save(agent, save)
    if roll_test(rng, check.dice, check.bonus + paranormal_save_bonus(agent)).total < dc:
        return amount
    # Inabalável: a passed Will "half" save against a paranormal effect takes nothing (p. 35).
    return 0 if takes_nothing_on_save(agent, save) else amount // 2


def _save(being: Being, save: str) -> CheckBonus:
    saves = {"fortitude": being.fortitude, "reflexes": being.reflexes, "will": being.will}
    return saves[save]


def pay_ritual_sanity(rng: Random, caster: Being, cost: int, rules: RitualSanityRules) -> None:
    """The SAN a non-Fear ritual of ``cost`` PE costs its caster (p. 121).

    ``pay_ritual_sanity(rng, occultist, 3, rules.ritual)``
    """
    if caster.max_sanity == 0:
        return
    check = skill_check(caster, rules.skill)
    missed_by = rules.dc_base + cost - roll_test(rng, check.dice, check.bonus).total
    if missed_by <= 0:
        return
    lose_sanity(caster, cost)
    if missed_by >= rules.permanent_fail_by:
        _lose_max_sanity(caster, rules.permanent_loss)


def _lose_max_sanity(being: Being, amount: int) -> None:
    # Floor 1, not 0: max_sanity 0 means "no SAN tracked", and the agent still goes insane.
    being.max_sanity = max(being.max_sanity - amount, 1)
    being.sanity = min(being.sanity, being.max_sanity)


def skill_check(being: Being, skill: str) -> CheckBonus:
    """``being``'s test for an out-of-combat ``skill``; untrained 1d20 when it has none.

    ``skill_check(occultist, "occultism")``
    """
    return being.skills.get(skill, CheckBonus(1, 0))
