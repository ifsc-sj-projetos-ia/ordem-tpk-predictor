from dataclasses import replace
from random import Random

import pytest

from ordem_tpk.dataset.characters import (
    choose_weapon,
    sample_agent_build,
    sample_attack_grade,
    sample_attributes,
    sample_protection,
    weapon_strength,
)
from ordem_tpk.rules.agents import AgentBuild
from tests.tiny_catalog import (
    CHARACTER_RULES,
    COMBATANT,
    LIGHT,
    OCCULTIST,
    SHOTGUN,
    SPEAR,
    SPECIALIST,
    SWORD,
    tiny_catalog,
    tiny_settings,
)

SEEDS = range(300)
STRENGTH_FOCUS = {"agility": 1, "strength": 3, "intellect": 2, "presence": 1, "vigor": 2}
AGILITY_FOCUS = {"agility": 3, "strength": 1, "intellect": 2, "presence": 1, "vigor": 2}


def builds_at(nex: int) -> list[AgentBuild]:
    catalog, settings = tiny_catalog(), tiny_settings()
    return [sample_agent_build(Random(seed), catalog, settings, "a", nex) for seed in SEEDS]


@pytest.mark.parametrize("seed", SEEDS)
def test_creation_attributes_are_legal(seed: int) -> None:
    attributes = sample_attributes(Random(seed), CHARACTER_RULES, 0.5, nex=5)
    values = sorted(attributes.values())
    assert sum(values) == 9  # 5 x 1 + 4 points, or one at 0 and 5 points
    assert values[-1] <= 3
    assert values.count(0) <= 1
    assert list(attributes) == list(CHARACTER_RULES.attribute_names)


def test_some_agents_lower_an_attribute_to_zero() -> None:
    lowered = [
        0 in sample_attributes(Random(seed), CHARACTER_RULES, 0.5, nex=5).values() for seed in SEEDS
    ]
    assert 0 < sum(lowered) < len(SEEDS)


def test_lowering_is_off_when_rules_forbid_it() -> None:
    rules = replace(CHARACTER_RULES, may_lower_one_to_zero=False)
    assert all(
        0 not in sample_attributes(Random(seed), rules, 1.0, nex=5).values() for seed in SEEDS
    )


@pytest.mark.parametrize(("nex", "increases"), [(15, 0), (20, 1), (50, 2), (95, 4), (99, 4)])
def test_attribute_increases_by_nex(nex: int, increases: int) -> None:
    for seed in SEEDS:
        attributes = sample_attributes(Random(seed), CHARACTER_RULES, 0.25, nex=nex)
        assert sum(attributes.values()) == 9 + increases
        assert max(attributes.values()) <= 5


def test_weapon_follows_attack_attribute() -> None:
    catalog, settings = tiny_catalog(), tiny_settings(weapon_choice_top=1)
    assert choose_weapon(Random(1), catalog, settings, COMBATANT, STRENGTH_FOCUS) == SWORD
    assert choose_weapon(Random(1), catalog, settings, COMBATANT, AGILITY_FOCUS) == SHOTGUN


def test_tied_attributes_pick_either_kind() -> None:
    catalog, settings = tiny_catalog(), tiny_settings()
    tied = STRENGTH_FOCUS | {"agility": 3}
    kinds = {choose_weapon(Random(s), catalog, settings, OCCULTIST, tied).kind for s in SEEDS}
    assert kinds == {"melee", "firing"}


def test_weapon_falls_back_when_no_kind_fits() -> None:
    catalog = replace(tiny_catalog(), weapons={"spear": SPEAR})
    weapon = choose_weapon(Random(1), catalog, tiny_settings(), OCCULTIST, AGILITY_FOCUS)
    assert weapon == SPEAR


def test_class_without_usable_weapon_is_rejected() -> None:
    catalog = replace(tiny_catalog(), weapons={"sword": SWORD})
    with pytest.raises(ValueError, match="'occultist' has no usable weapon"):
        choose_weapon(Random(1), catalog, tiny_settings(), OCCULTIST, AGILITY_FOCUS)


def test_sampled_weapons_are_proficient_and_never_excluded() -> None:
    for build in builds_at(20):
        assert build.weapon.proficiency in build.class_rules.proficiencies
        assert build.weapon.name != "unarmed"


def test_weapon_strength_counts_criticals() -> None:
    assert weapon_strength(SHOTGUN) == pytest.approx(14 * 1.1)
    assert weapon_strength(SPEAR) == pytest.approx(3.5 * 1.05)


@pytest.mark.parametrize(("nex", "grade"), [(5, 5), (30, 5), (35, 10), (65, 10), (70, 15)])
def test_combatant_attack_grade_rises_with_nex(nex: int, grade: int) -> None:
    assert sample_attack_grade(Random(1), tiny_settings(), "combatant", nex) == grade


def test_untrained_class_gets_no_grade() -> None:
    settings = tiny_settings(attack_training_probability={})
    assert sample_attack_grade(Random(1), settings, "occultist", 70) == 0


def test_grades_are_keyed_by_the_weapon_skill() -> None:
    for build in builds_at(10):
        skill = "melee" if build.weapon.kind == "melee" else "ranged"
        assert set(build.grades) == {skill}


def test_specialists_are_sometimes_untrained() -> None:
    grades = [b.grades for b in builds_at(10) if b.class_rules is SPECIALIST]
    trained = [sum(g.values()) > 0 for g in grades]
    assert 0 < sum(trained) < len(trained)


def test_occultists_never_wear_protection() -> None:
    occultists = [b for b in builds_at(10) if b.class_rules is OCCULTIST]
    assert occultists
    assert all(build.protection is None for build in occultists)


def test_combatants_sometimes_wear_light_protection() -> None:
    worn = [b.protection for b in builds_at(10) if b.class_rules is COMBATANT]
    assert LIGHT in worn
    assert None in worn


def test_missing_protection_in_catalog_means_none() -> None:
    catalog = replace(tiny_catalog(), protections={})
    assert sample_protection(Random(1), catalog, tiny_settings(), COMBATANT) is None


def test_every_class_is_drawn() -> None:
    assert {b.class_rules.name for b in builds_at(5)} == {"combatant", "specialist", "occultist"}
