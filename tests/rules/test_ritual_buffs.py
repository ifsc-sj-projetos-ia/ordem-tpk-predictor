"""Buff rituals: scored in expected HP per round, cast for the scene (rulebook p. 125, 136)."""

from dataclasses import replace
from random import Random

import pytest

from ordem_tpk.rules.attack import expected_damage
from ordem_tpk.rules.being import Attack, Being, CheckBonus, Side
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.effort_budget import start_turn
from ordem_tpk.rules.powers import BuffRitual, DamageRitual, Powers
from ordem_tpk.rules.reactions import CombatReactions
from ordem_tpk.rules.ritual_buffs import (
    apply_buff,
    buff_candidates,
    buff_gain,
    buffed_attack,
    shed_image,
)

AXE = Attack("axe", 1, CheckBonus(2, 10), (DamageComponent(1, 12, 4, "slashing"),))
RIFLE = Attack(
    "rifle", 1, CheckBonus(2, 10), (DamageComponent(2, 10, 0, "ballistic"),), melee=False
)
ATROCIOUS = BuffRitual("atrocious", "basic", 1, 5, 1, melee_only=True, attack_bonus=2)
ATROCIOUS = replace(ATROCIOUS, threat_range_bonus=1)
PHYSIQUE = BuffRitual("physique", "basic", 2, 25, 3, attribute_bonus=1)
ARMOR = BuffRitual("armor", "discente", 1, 55, 6, to="self", defense_bonus=10)
ARMOR = replace(ARMOR, physical_resistance=5)
HATRED = BuffRitual("hatred", "discente", 1, 5, 3, melee_only=True, attack_bonus=2)
HATRED = replace(HATRED, damage_bonus=2, physical_resistance=5, extra_melee_attack=True)
HATRED = replace(HATRED, bars_casting=True)
POKE = DamageRitual("poke", 1, 5, 1, DamageComponent(1, 4, 0, "energy"), "fortitude")


def being(side: Side, attacks: tuple[Attack, ...] = (AXE,), powers: Powers | None = None) -> Being:
    save = CheckBonus(1, 0)
    return Being(
        f"{side.value}-{len(attacks)}", side, 20, 200, attacks, save, save, reflexes=save,
        will=save, powers=powers or Powers(),
    )  # fmt: skip


def caster(*buffs: BuffRitual, limit: int = 10) -> Being:
    powers = Powers(50, limit, rituals=(POKE,), buff_rituals=buffs, ritual_dc=10)
    return being(Side.PARTY, (RIFLE,), powers)


def test_melee_buff_changes_melee_attacks_only() -> None:
    sharp = buffed_attack(ATROCIOUS, AXE)
    assert (sharp.check, sharp.threat_range) == (CheckBonus(2, 12), 19)
    assert buffed_attack(ATROCIOUS, RIFLE) is RIFLE


def test_attribute_buff_adds_a_die_and_melee_damage() -> None:
    # Aprimorar Fisico +1: one more d20 on any attack, +1 damage only in melee (p. 125).
    assert buffed_attack(PHYSIQUE, AXE).damage[0].bonus == 5
    rifle = buffed_attack(PHYSIQUE, RIFLE)
    assert (rifle.check.dice, rifle.damage[0].bonus) == (3, 0)


def test_applied_buff_lasts_and_counts_once_per_scene() -> None:
    occultist = caster(ARMOR, ATROCIOUS)
    apply_buff(ARMOR, occultist)
    assert (occultist.defense, occultist.defenses.resistances["slashing"]) == (30, 5)
    assert occultist.attacks == (RIFLE,)
    enemy = being(Side.THREATS)
    names = {
        buff.ritual_id for buff, _, _ in buff_candidates(occultist, [occultist], [enemy], enemy)
    }
    assert names == {"atrocious"}


def test_hatred_skips_casters_and_armor_stays_on_the_caster() -> None:
    occultist, fighter, enemy = caster(HATRED, ARMOR), being(Side.PARTY), being(Side.THREATS)
    pairs = {
        (buff.ritual_id, member.name)
        for buff, member, _ in buff_candidates(occultist, [occultist, fighter], [enemy], enemy)
    }
    assert pairs == {("hatred", fighter.name), ("armor", occultist.name)}


def test_advanced_form_must_fit_the_pe_limit() -> None:
    occultist, enemy = caster(HATRED, ATROCIOUS, limit=2), being(Side.THREATS)
    candidates = buff_candidates(occultist, [occultist, being(Side.PARTY)], [enemy], enemy)
    assert {buff.ritual_id for buff, _, _ in candidates} == {"atrocious"}


def test_gain_counts_damage_dealt_and_damage_kept_off() -> None:
    fighter, enemy = being(Side.PARTY), being(Side.THREATS)
    plain = expected_damage(AXE, enemy.defense, enemy.defenses)
    raged = buffed_attack(HATRED, AXE)
    dealt = 2 * expected_damage(raged, enemy.defense, enemy.defenses) - plain
    # RD 5 against the enemy's 1d12+4 slashing axe, the enemy's attacks split over 2 agents.
    hurt = expected_damage(AXE, fighter.defense, fighter.defenses)
    kept = (
        hurt
        - expected_damage(
            AXE, fighter.defense, replace(fighter.defenses, resistances={"slashing": 5})
        )
    ) / 2  # noqa: E501
    assert buff_gain(HATRED, fighter, 2, [enemy], enemy) == pytest.approx(dealt + kept)


def test_occultist_spends_its_action_raging_the_fighter() -> None:
    # The 1d4 ritual is worth far less than three rounds of a raging, double-attacking axe.
    occultist, fighter, enemy = caster(HATRED), being(Side.PARTY), being(Side.THREATS)
    assert start_turn(occultist, [occultist, fighter, enemy]) == 0
    assert fighter.attacks[0].check.bonus == 12
    assert [effect.kind for effect in fighter.powers.trail_effects] == ["extra_attack"]
    assert occultist.effort_points == 47


def test_a_buff_cast_at_the_turn_start_pays_san_on_the_forms_pe() -> None:
    occultist, fighter, enemy = caster(HATRED), being(Side.PARTY), being(Side.THREATS)
    paid: list[tuple[Being, int]] = []
    start_turn(occultist, [occultist, fighter, enemy], lambda who, cost: paid.append((who, cost)))
    assert paid == [(occultist, HATRED.cost)]


SHUFFLE = BuffRitual("shuffle", "basic", 1, 5, 1, to="self", defense_bonus=6, images=3)


def test_each_miss_takes_one_copy_and_its_defense() -> None:
    # Embaralhar, p. 131: +6 Defense from three copies, -2 per attack that misses.
    occultist = caster(SHUFFLE)
    shed_image(occultist)
    assert occultist.defense == 20
    apply_buff(SHUFFLE, occultist)
    assert occultist.defense == 26
    for expected in (24, 22, 20, 20):
        shed_image(occultist)
        assert occultist.defense == expected


def test_a_miss_in_combat_sheds_a_copy() -> None:
    occultist = caster(SHUFFLE)
    apply_buff(SHUFFLE, occultist)
    miss = Attack("miss", 2, CheckBonus(1, -50), AXE.damage)
    CombatReactions().resolve(Random(1), miss, being(Side.THREATS), occultist)
    assert (occultist.defense, occultist.trail_state.images) == (22, 1)
