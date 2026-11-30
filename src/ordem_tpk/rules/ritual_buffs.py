"""Buff rituals as scene buffs on a party member (rulebook p. 125, 136, docs/adr/0012).

Each candidate is one buff form on one party member, scored per round in expected HP: the
damage the member's best attack gains on the target, plus the damage the buff keeps off the
member (more Defense or RD against the enemies' best attacks, shared by the party since
they spread their attacks). ``rules.effort_budget`` multiplies that by the scene rounds,
takes off the caster's own turn (a buff costs the standard action) and keeps the best.

Embaralhar's copies (p. 131) leave one by one: each attack that misses the member takes a
copy and its share of the Defense (``shed_image``).
shortcut: the score counts the whole Defense bonus for the scene, though misses wear it
down, and a member never recasts it once the copies are gone. Upgrade if it shows.

A member takes each buff ritual once per scene; an advanced form must fit the PE limit left,
like a damage ritual's (p. 121). Skipped: buffs that need positioning or do nothing to the
numbers of a fight without a map, and Distorção Temporal (its three rounds cannot touch
anyone, so its worth is in setting up other rituals).
"""

from dataclasses import replace

from ordem_tpk.rules.attack import best_attack, expected_damage
from ordem_tpk.rules.being import Attack, Being, CheckBonus
from ordem_tpk.rules.damage import DamageDefenses
from ordem_tpk.rules.powers import BuffRitual
from ordem_tpk.rules.trail_runtime import limit_left
from ordem_tpk.rules.trails import TrailEffect

PHYSICAL_TYPES = ("ballistic", "slashing", "impact", "piercing")  # rulebook p. 125, 136
FRENZY = "ritual_extra_melee_attack"


def buff_candidates(
    caster: Being, party: list[Being], enemies: list[Being], target: Being
) -> list[tuple[BuffRitual, Being, float]]:
    """Every buff the caster can cast now, on each member it may land on, with its gain per
    round in expected HP.

    ``buff_candidates(occultist, [occultist, fighter], [kerberos], kerberos)[0][2]``
    """
    usable = [
        buff
        for buff in caster.powers.buff_rituals
        if buff.form == "basic" or buff.cost <= limit_left(caster, for_ritual=True)
    ]
    return [
        (buff, member, buff_gain(buff, member, len(party), enemies, target))
        for buff in usable
        for member in party
        if _may_take(buff, caster, member)
    ]


def _may_take(buff: BuffRitual, caster: Being, member: Being) -> bool:
    if f"buff:{buff.ritual_id}" in member.trail_state.used_this_scene:
        return False
    if buff.bars_casting and member.powers.rituals:
        return False
    return buff.to == "any" or member is caster


def buff_gain(
    buff: BuffRitual, member: Being, party_size: int, enemies: list[Being], target: Being
) -> float:
    """Expected HP per round the buff adds: damage dealt plus damage kept off ``member``.

    ``buff_gain(blood_armor, occultist, 3, [kerberos], kerberos) > 0``
    """
    return _damage_gain(buff, member, target) + _guard_gain(buff, member, party_size, enemies)


def _damage_gain(buff: BuffRitual, member: Being, target: Being) -> float:
    offense = (buff.attack_bonus, buff.damage_bonus, buff.threat_range_bonus, buff.attribute_bonus)
    if not (any(offense) or buff.extra_melee_attack):
        return 0.0
    before = _value(best_attack(member, target), target)
    after = max(
        (buffed_attack(buff, attack) for attack in member.attacks), key=lambda a: _value(a, target)
    )
    extra = _value(after, target) if buff.extra_melee_attack and after.melee else 0.0
    return _value(after, target) - before + extra


def _guard_gain(buff: BuffRitual, member: Being, party_size: int, enemies: list[Being]) -> float:
    if not (buff.defense_bonus or buff.physical_resistance):
        return 0.0
    guarded = _guarded(buff, member)
    kept = 0.0
    for enemy in enemies:
        hurt = _value(best_attack(enemy, member), member)
        kept += hurt - _value(best_attack(enemy, guarded), guarded)
    return kept / party_size


def buffed_attack(buff: BuffRitual, attack: Attack) -> Attack:
    """``attack`` with the buff's numbers; a melee buff leaves other attacks as they are.

    ``buffed_attack(atrocious_weapon, katana).threat_range == katana.threat_range - 1``
    """
    if buff.melee_only and not attack.melee:
        return attack
    check = CheckBonus(
        attack.check.dice + buff.attribute_bonus, attack.check.bonus + buff.attack_bonus
    )
    weapon_damage, *extra = attack.damage
    melee_damage = buff.damage_bonus + buff.attribute_bonus if attack.melee else 0
    weapon_damage = replace(weapon_damage, bonus=weapon_damage.bonus + melee_damage)
    return replace(
        attack,
        check=check,
        damage=(weapon_damage, *extra),
        threat_range=attack.threat_range - buff.threat_range_bonus,
    )


def apply_buff(buff: BuffRitual, member: Being) -> None:
    """Put the buff on ``member`` for the rest of the combat (a scene, p. 120).

    shortcut: Arma Atroz is sustained (1 PE a turn, one sustained ritual at a time, p. 120);
    here it lasts the scene for free. Upgrade if the caster's PE gets tight.
    ``apply_buff(blood_armor, occultist)`` -> +5 Defense
    """
    member.trail_state.used_this_scene.add(f"buff:{buff.ritual_id}")
    member.attacks = tuple(buffed_attack(buff, attack) for attack in member.attacks)
    member.defense += buff.defense_bonus
    member.defenses = _with_physical_resistance(member.defenses, buff.physical_resistance)
    if buff.images:
        member.trail_state.images = buff.images
        member.trail_state.image_defense = buff.defense_bonus // buff.images
    if buff.extra_melee_attack:
        # Reuses the trail's extra attack: one more weapon attack after each Agredir.
        frenzy = TrailEffect("extra_attack", 0, effect_id=FRENZY)
        member.powers = replace(member.powers, trail_effects=(*member.powers.trail_effects, frenzy))


def shed_image(member: Being) -> None:
    """An attack missed ``member``: one of its Embaralhar copies vanishes, and the Defense
    it gave (rulebook p. 131); nothing without copies.

    ``shed_image(occultist)`` -> Defense +6 becomes +4
    """
    state = member.trail_state
    if state.images <= 0:
        return
    state.images -= 1
    member.defense -= state.image_defense


def _guarded(buff: BuffRitual, member: Being) -> Being:
    # A throwaway copy for scoring; its HP and PE reset, which the score never reads.
    return replace(
        member,
        defense=member.defense + buff.defense_bonus,
        defenses=_with_physical_resistance(member.defenses, buff.physical_resistance),
    )


def _with_physical_resistance(defenses: DamageDefenses, amount: int) -> DamageDefenses:
    if not amount:
        return defenses
    resistances = dict(defenses.resistances)
    for kind in PHYSICAL_TYPES:
        resistances[kind] = resistances.get(kind, 0) + amount
    return replace(defenses, resistances=resistances)


def _value(attack: Attack, target: Being) -> float:
    return expected_damage(attack, target.defense, target.defenses)
