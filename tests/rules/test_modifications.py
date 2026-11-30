"""Weapon and protection modifications on an agent's build (rulebook p. 60-62)."""

from dataclasses import replace

import pytest

from ordem_tpk.rules.agents import (
    ProtectionModification,
    StatOverrides,
    WeaponModification,
    WeaponSpec,
    build_agent,
    modified_item_categories,
    weapon_attack,
    weapon_modification_fits,
)
from ordem_tpk.rules.damage import DamageComponent
from tests.rules.test_agents import COMBATANT, HEAVY, LIGHT, NEX_LEVELS, SWORD, make_build

ACCURATE = WeaponModification("accurate", frozenset({"melee", "firing"}), attack_bonus=2)
CRUEL = WeaponModification("cruel", frozenset({"melee", "firing"}), damage_bonus=2)
DANGEROUS = WeaponModification("dangerous", frozenset({"melee", "firing"}), threat_range_bonus=2)
HEAVY_CALIBER = WeaponModification("heavy_caliber", frozenset({"firearm"}), extra_weapon_dice=1)
HOLLOW_POINT = WeaponModification("hollow_point", frozenset({"bullets"}), multiplier_bonus=1)
EXPLOSIVE = WeaponModification("explosive", frozenset({"bullets"}), extra_damage=(2, 6))
REINFORCED = ProtectionModification("reinforced", frozenset({"light", "heavy"}), defense_bonus=2)
ARMORED = ProtectionModification("armored", frozenset({"heavy"}), resistance_bonus=3)

RIFLE = WeaponSpec(
    "hunting_rifle", 2, 8, 19, 3, "firing", "ballistic", "simple_weapons", 1, 1, "long_bullets"
)
SHOTGUN = WeaponSpec(
    "shotgun", 4, 6, 20, 3, "firing", "ballistic", "simple_weapons", 1, 1, "shells"
)
BOW = WeaponSpec("bow", 1, 6, 20, 3, "firing", "piercing", "simple_weapons", 0, 0, "arrows")


def test_melee_modifications_add_attack_damage_and_threat_range() -> None:
    build = make_build(weapon_modifications=(ACCURATE, CRUEL, DANGEROUS))
    attack = weapon_attack(build)
    # Strength 3, melee grade 5: +2 test, 1d8+3+2 damage, threat range 19 -> 17.
    assert attack.check.bonus == 5 + 2
    assert attack.damage == (DamageComponent(1, 8, 3 + 2, "slashing"),)
    assert (attack.threat_range, attack.multiplier) == (17, 2)


def test_firearm_and_bullet_modifications_change_dice_and_multiplier() -> None:
    build = make_build(
        weapon=RIFLE, grades={"ranged": 5}, weapon_modifications=(HEAVY_CALIBER, HOLLOW_POINT)
    )
    attack = weapon_attack(build)
    assert attack.damage == (DamageComponent(3, 8, 0, "ballistic"),)
    assert attack.multiplier == 4


def test_explosive_rounds_add_dice_that_do_not_multiply() -> None:
    attack = weapon_attack(make_build(weapon=RIFLE, weapon_modifications=(EXPLOSIVE,)))
    assert attack.damage[1] == DamageComponent(2, 6, 0, "ballistic", multiplies=False)


@pytest.mark.parametrize(
    ("mod", "weapon", "fits"),
    [
        (ACCURATE, SWORD, True),
        (HEAVY_CALIBER, SWORD, False),
        (HEAVY_CALIBER, RIFLE, True),
        (HEAVY_CALIBER, BOW, False),  # firing but not ballistic
        (HOLLOW_POINT, RIFLE, True),
        (HOLLOW_POINT, SHOTGUN, False),  # shells are not bullets
    ],
)
def test_modification_fits_only_its_weapons(
    mod: WeaponModification, weapon: WeaponSpec, fits: bool
) -> None:
    assert weapon_modification_fits(mod, weapon) is fits


def test_unfit_or_repeated_modifications_are_rejected() -> None:
    with pytest.raises(ValueError, match=r"\['heavy_caliber'\] do not fit 'sword'"):
        weapon_attack(make_build(weapon_modifications=(HEAVY_CALIBER,)))
    with pytest.raises(ValueError, match="repeat on 'sword'"):
        weapon_attack(make_build(weapon_modifications=(CRUEL, CRUEL)))


def test_modifications_raise_the_weapon_or_ammo_category() -> None:
    assert modified_item_categories(SWORD, [ACCURATE, CRUEL]) == (3,)
    assert modified_item_categories(RIFLE, [ACCURATE, EXPLOSIVE]) == (2, 2)


def test_protection_modifications_add_defense_and_resistance() -> None:
    plain = build_agent(make_build(protection=LIGHT), NEX_LEVELS)
    reinforced = build_agent(
        make_build(protection=LIGHT, protection_modifications=(REINFORCED,)), NEX_LEVELS
    )
    assert reinforced.defense == plain.defense + 2


def test_armored_raises_each_resistance_of_the_protection() -> None:
    heavy_class = replace(COMBATANT, proficiencies=COMBATANT.proficiencies | {"heavy_protection"})
    build = make_build(
        class_rules=heavy_class,
        protection=HEAVY,
        protection_modifications=(ARMORED,),
    )
    assert build_agent(build, NEX_LEVELS).defenses.resistances == {"ballistic": 5}


def test_protection_modifications_need_a_fitting_protection() -> None:
    with pytest.raises(ValueError, match="need a protection"):
        build_agent(make_build(protection=None, protection_modifications=(REINFORCED,)), NEX_LEVELS)
    with pytest.raises(ValueError, match=r"\['armored'\] do not fit 'light'"):
        build_agent(make_build(protection_modifications=(ARMORED,)), NEX_LEVELS)


def test_damage_override_keeps_the_extra_dice() -> None:
    build = make_build(
        weapon=RIFLE, weapon_modifications=(EXPLOSIVE,), overrides=StatOverrides(damage_bonus=4)
    )
    damage = build_agent(build, NEX_LEVELS).attacks[0].damage
    assert (damage[0].bonus, damage[1].bonus) == (4, 0)
