"""Damage rituals: no attack test, the target saves against the caster's DC (rulebook p. 121).

A sustained ritual (Ferver Sangue, p. 132) strikes again at the start of each turn of its
target while the caster pays 1 PE, and ends after the target passes two saves in a row.
shortcut: the book has the caster pay at the start of its own turn (p. 120); here it pays on
the target's tick, and that upkeep ignores the PE limit per turn. Upgrade if PE gets tight.
"""

from dataclasses import replace
from random import Random

from ordem_tpk.rules.attack import hit_probability
from ordem_tpk.rules.being import Being, CheckBonus, SustainedRitual
from ordem_tpk.rules.damage import average_damage_taken, damage_taken, roll_component
from ordem_tpk.rules.dice import roll_test
from ordem_tpk.rules.powers import DamageRitual, HexRitual
from ordem_tpk.rules.wounds import apply_damage

SUSTAIN_COST = 1  # rulebook p. 120
PASSES_TO_END = 2  # Ferver Sangue, p. 132
NO_SAVE = "none"


def save_check(being: Being, save: str) -> CheckBonus:
    """The being's test for ``save`` (fortitude, reflexes or will).

    ``save_check(zombie, "will") == zombie.will``
    """
    saves = {"fortitude": being.fortitude, "reflexes": being.reflexes, "will": being.will}
    if save not in saves:
        raise ValueError(f"unknown save {save!r}; expected one of {sorted(saves)}")
    return saves[save]


def element_dice(ritual: DamageRitual | HexRitual, target: Being) -> int:
    """Dice the target's save against ``ritual`` gains or loses from the elements: fewer
    when the ritual's element oppresses the creature's, more when both match (p. 118).

    ``element_dice(inexistir, blood_creature) == 0``
    """
    if target.element is None:
        return 0
    if target.element == ritual.oppresses:
        return -ritual.element_save_dice
    return ritual.element_save_dice if target.element == ritual.element else 0


def save_chance(ritual: DamageRitual | HexRitual, dc: int, target: Being) -> float:
    """Probability that ``target`` passes its save against ``ritual``.

    ``save_chance(decay_discente, 20, zombie) == 0.0`` (no save)
    """
    if ritual.save == NO_SAVE:
        return 0.0
    return hit_probability(save_check(target, ritual.save), dc, element_dice(ritual, target))


def expected_ritual_damage(ritual: DamageRitual, dc: int, target: Being) -> float:
    """Expected damage of one strike on ``target``: full on a failed save; on a passed one
    the reduced damage, or half (or none), halved before resistance (rulebook p. 121).

    ``expected_ritual_damage(electrocution, dc=16, target=zombie)``
    """
    full = ritual.damage.average * ritual.times + ritual.bonus
    passed = save_chance(ritual, dc, target)
    kept = full / 2 if ritual.half_on_save else 0.0
    if ritual.pass_damage is not None:
        kept = ritual.pass_damage.average
    kind, defenses = ritual.damage.damage_type, target.defenses
    failed_damage = average_damage_taken(full, kind, defenses)
    return (1 - passed) * failed_damage + passed * average_damage_taken(kept, kind, defenses)


def cast_ritual(rng: Random, caster: Being, ritual: DamageRitual, targets: list[Being]) -> None:
    """Roll the damage once and let each target save on its own; a sustained ritual then
    stays on the first target.

    ``cast_ritual(rng, occultist, flay, [zombie])``
    """
    amount = roll_component(rng, ritual.damage) * ritual.times + ritual.bonus
    for target in targets:
        _strike(rng, ritual, caster.powers.ritual_dc, target, amount)
    if ritual.sustained:
        targets[0].sustained = SustainedRitual(caster, ritual)


def tick_sustained(rng: Random, being: Being) -> None:
    """At the start of ``being``'s turn, the sustained ritual on it strikes again if its
    caster still stands and pays the upkeep; otherwise, or after two passed saves, it ends.

    ``tick_sustained(rng, zombie)``
    """
    effect = being.sustained
    if effect is None:
        return
    caster = effect.caster
    if not (caster.is_active and being.is_active and caster.effort_points >= SUSTAIN_COST):
        being.sustained = None
        return
    caster.effort_points -= SUSTAIN_COST
    ritual = effect.ritual
    amount = roll_component(rng, ritual.damage) * ritual.times + ritual.bonus
    passes = (
        effect.passes + 1 if _strike(rng, ritual, caster.powers.ritual_dc, being, amount) else 0
    )
    being.sustained = None if passes >= PASSES_TO_END else replace(effect, passes=passes)


def _strike(rng: Random, ritual: DamageRitual, dc: int, target: Being, amount: int) -> bool:
    """Apply one strike; True when the target passed its save."""
    passed = passes_save(rng, ritual, dc, target)
    if passed:
        amount = amount // 2 if ritual.half_on_save else 0
    if passed and ritual.pass_damage is not None:
        amount = roll_component(rng, ritual.pass_damage)
    apply_damage(rng, target, damage_taken(amount, ritual.damage.damage_type, target.defenses))
    return passed


def passes_save(rng: Random, ritual: DamageRitual | HexRitual, dc: int, target: Being) -> bool:
    """Roll ``target``'s save against ``ritual``; never passes a ritual without one.

    ``passes_save(rng, electrocution, 16, zombie)``
    """
    if ritual.save == NO_SAVE:
        return False
    check = save_check(target, ritual.save)
    return roll_test(rng, check.dice, check.bonus, element_dice(ritual, target)).total >= dc
