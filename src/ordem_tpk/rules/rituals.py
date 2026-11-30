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
from ordem_tpk.rules.powers import DamageRitual
from ordem_tpk.rules.wounds import apply_damage

SUSTAIN_COST = 1  # rulebook p. 120
PASSES_TO_END = 2  # Ferver Sangue, p. 132


def save_check(being: Being, save: str) -> CheckBonus:
    """The being's test for ``save`` (fortitude, reflexes or will).

    ``save_check(zombie, "will") == zombie.will``
    """
    saves = {"fortitude": being.fortitude, "reflexes": being.reflexes, "will": being.will}
    if save not in saves:
        raise ValueError(f"unknown save {save!r}; expected one of {sorted(saves)}")
    return saves[save]


def expected_ritual_damage(ritual: DamageRitual, dc: int, target: Being) -> float:
    """Expected damage of one strike on ``target``: full on a failed save, half (or none) on
    a passed one, halved before resistance (rulebook p. 121).

    ``expected_ritual_damage(electrocution, dc=16, target=zombie)``
    """
    full = ritual.damage.average * ritual.times
    passed = hit_probability(save_check(target, ritual.save), dc)
    kept = full / 2 if ritual.half_on_save else 0.0
    kind, defenses = ritual.damage.damage_type, target.defenses
    failed_damage = average_damage_taken(full, kind, defenses)
    return (1 - passed) * failed_damage + passed * average_damage_taken(kept, kind, defenses)


def cast_ritual(rng: Random, caster: Being, ritual: DamageRitual, targets: list[Being]) -> None:
    """Roll the damage once and let each target save on its own; a sustained ritual then
    stays on the first target.

    ``cast_ritual(rng, occultist, flay, [zombie])``
    """
    amount = roll_component(rng, ritual.damage) * ritual.times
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
    amount = roll_component(rng, ritual.damage) * ritual.times
    passes = (
        effect.passes + 1 if _strike(rng, ritual, caster.powers.ritual_dc, being, amount) else 0
    )
    being.sustained = None if passes >= PASSES_TO_END else replace(effect, passes=passes)


def _strike(rng: Random, ritual: DamageRitual, dc: int, target: Being, amount: int) -> bool:
    """Apply one strike; True when the target passed its save."""
    check = save_check(target, ritual.save)
    passed = roll_test(rng, check.dice, check.bonus).total >= dc
    if passed:
        amount = amount // 2 if ritual.half_on_save else 0
    apply_damage(rng, target, damage_taken(amount, ritual.damage.damage_type, target.defenses))
    return passed
