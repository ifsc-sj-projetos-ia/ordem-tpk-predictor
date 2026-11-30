"""Hex rituals: weakening one enemy for the scene (rulebook p. 129, 132, 310-311).

Espirais da Perdição takes d20 from the target's attack tests with no save; Definhar leaves
it fatigued (fraco and vulnerável) or, on a passed Fortitude save, vulnerável. Each
candidate is one hex form on one standing enemy, scored per round in expected HP like a
buff ritual (``rules.ritual_buffs``): the damage the party keeps off itself from the
enemy's weaker attacks, plus the damage the party's best attacks gain on its lower
Defense, weighted by the chance the target passes its save. ``rules.effort_budget``
multiplies that by the scene rounds and takes off the caster's own turn.

An enemy takes each hex ritual once per scene. A creature immune to the ritual's element
(damage and effects, as its stat block prints it) shrugs it off.
shortcut: an immunity to every condition is not read (two relics, neither attacks).
"""

from dataclasses import replace
from random import Random

from ordem_tpk.rules.attack import best_attack, expected_damage
from ordem_tpk.rules.being import Attack, Being, CheckBonus
from ordem_tpk.rules.powers import Hex, HexRitual
from ordem_tpk.rules.rituals import passes_save, save_chance
from ordem_tpk.rules.trail_runtime import limit_left


def hex_candidates(
    caster: Being, party: list[Being], enemies: list[Being]
) -> list[tuple[HexRitual, Being, float]]:
    """Every hex the caster can cast now, on each enemy it may land on, with its gain per
    round in expected HP; an advanced form must fit the PE limit left (p. 121).

    ``hex_candidates(occultist, [occultist, fighter], [kerberos])[0][2]``
    """
    usable = [
        hex_ritual
        for hex_ritual in caster.powers.hex_rituals
        if hex_ritual.form == "basic" or hex_ritual.cost <= limit_left(caster, for_ritual=True)
    ]
    dc = caster.powers.ritual_dc
    return [
        (hex_ritual, enemy, hex_gain(hex_ritual, dc, enemy, party))
        for hex_ritual in usable
        for enemy in enemies
        if _may_take(hex_ritual, enemy)
    ]


def _may_take(hex_ritual: HexRitual, enemy: Being) -> bool:
    if f"hex:{hex_ritual.ritual_id}" in enemy.trail_state.used_this_scene:
        return False
    return hex_ritual.element not in enemy.defenses.immunities


def hex_gain(hex_ritual: HexRitual, dc: int, enemy: Being, party: list[Being]) -> float:
    """Expected HP per round the hex is worth: each outcome's gain, weighted by the save.

    ``hex_gain(doom_spirals, 16, kerberos, [occultist, fighter]) > 0``
    """
    passed = save_chance(hex_ritual, dc, enemy)
    failed = (1 - passed) * _outcome_gain(hex_ritual.on_fail, enemy, party)
    return failed + passed * _outcome_gain(hex_ritual.on_pass, enemy, party)


def _outcome_gain(effect: Hex, enemy: Being, party: list[Being]) -> float:
    if effect == Hex():
        return 0.0
    hexed = hexed_copy(enemy, effect)
    # The enemy attacks one member a turn: the damage kept is the average over the party.
    kept = sum(
        _value(best_attack(enemy, member), member) - _value(best_attack(hexed, member), member)
        for member in party
    ) / len(party)
    dealt = sum(
        _value(best_attack(member, hexed), hexed) - _value(best_attack(member, enemy), enemy)
        for member in party
    )
    return kept + dealt


def hexed_copy(enemy: Being, effect: Hex) -> Being:
    """A throwaway copy of ``enemy`` with ``effect`` on it, for scoring; its HP and PE
    reset, which the score never reads.

    ``hexed_copy(kerberos, Hex(defense=-2)).defense == kerberos.defense - 2``
    """
    copy = replace(enemy)
    _weaken(copy, effect)
    return copy


def cast_hex(rng: Random, caster: Being, hex_ritual: HexRitual, enemy: Being) -> None:
    """Cast ``hex_ritual`` on ``enemy``: it saves against the caster's DC and keeps the
    outcome for the rest of the combat (a scene, p. 120).

    ``cast_hex(rng, occultist, wither, kerberos)`` -> kerberos fatigued or vulnerable
    """
    enemy.trail_state.used_this_scene.add(f"hex:{hex_ritual.ritual_id}")
    passed = passes_save(rng, hex_ritual, caster.powers.ritual_dc, enemy)
    _weaken(enemy, hex_ritual.on_pass if passed else hex_ritual.on_fail)


def _weaken(being: Being, effect: Hex) -> None:
    being.attacks = tuple(
        replace(attack, check=_fewer_dice(attack.check, effect.attack_dice))
        for attack in being.attacks
    )
    being.fortitude = _fewer_dice(being.fortitude, effect.physical_save_dice)
    being.reflexes = _fewer_dice(being.reflexes, effect.physical_save_dice)
    being.defense += effect.defense


def _fewer_dice(check: CheckBonus, dice: int) -> CheckBonus:
    # shortcut: the pool floors at 0 dice (2d20 keep lowest); a 1-die check losing two rolls
    # 2 dice keep lowest instead of 3, as make_flat_footed does. Upgrade if it shows.
    return replace(check, dice=max(check.dice - dice, 0))


def _value(attack: Attack, target: Being) -> float:
    return expected_damage(attack, target.defense, target.defenses)
