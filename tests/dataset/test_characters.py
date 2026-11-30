from dataclasses import replace
from pathlib import Path
from random import Random

import pytest
import yaml

from ordem_tpk.catalog.files import load_catalog
from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.characters import (
    best_accessory_curses,
    best_weapon_modifications,
    choose_weapon,
    loadout_fits,
    sample_agent_build,
    sample_attack_focus,
    sample_attack_grade,
    sample_attributes,
    sample_class_powers,
    sample_medicine_grade,
    sample_protection,
    sample_save_grades,
    sample_trail,
    usable_weapons,
    weapon_item_categories,
    weapon_strength,
    wearable_protection,
)
from ordem_tpk.dataset.settings import item_limits_at, parse_sampling_settings
from ordem_tpk.rules.agents import (
    AgentBuild,
    ClassRules,
    ProtectionSpec,
    WeaponModification,
    WeaponSpec,
    build_agent,
)
from ordem_tpk.rules.curses import AccessoryCurse, CurseRules
from tests.project_trails import CATALOG, TRAILS
from tests.tiny_catalog import (
    CHARACTER_RULES,
    COMBATANT,
    KNIFE,
    LIGHT,
    OCCULTIST,
    PISTOL,
    SHOTGUN,
    SPEAR,
    SPECIALIST,
    SWORD,
    tiny_catalog,
    tiny_settings,
)

SEEDS = range(300)
HEAVY = ProtectionSpec("heavy", 10, "heavy_protection", {"slashing": 2}, category=2)
ACCURATE = WeaponModification("accurate", frozenset({"melee", "firing"}), attack_bonus=2)
CRUEL = WeaponModification("cruel", frozenset({"melee", "firing"}), damage_bonus=2)
HOLLOW_POINT = WeaponModification("hollow_point", frozenset({"bullets"}), multiplier_bonus=1)
# Made-up stronger weapons of categories II-IV, so rank limits have something to forbid.
RIFLE = WeaponSpec("rifle", 2, 10, 19, 3, "firing", "ballistic", "tactical_weapons", 2)
SNIPER = WeaponSpec("sniper", 3, 10, 19, 3, "firing", "ballistic", "tactical_weapons", 3)
CANNON = WeaponSpec("cannon", 6, 10, 19, 3, "firing", "ballistic", "tactical_weapons", 4)
BLADE = WeaponSpec("blade", 4, 8, 19, 3, "melee", "slashing", "tactical_weapons", 2)
ARSENAL = {w.name: w for w in (KNIFE, SPEAR, SWORD, SHOTGUN, RIFLE, SNIPER, CANNON, BLADE)}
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


@pytest.mark.parametrize("focus", ["strength", "agility"])
def test_focused_creation_maxes_the_attack_attribute(focus: str) -> None:
    for seed in SEEDS:
        attributes = sample_attributes(Random(seed), CHARACTER_RULES, 0.5, nex=5, focus=focus)
        assert attributes[focus] == 3
        assert sum(attributes.values()) == 9
        assert max(attributes.values()) <= 3


@pytest.mark.parametrize(("nex", "focused_value"), [(20, 4), (50, 5), (95, 5)])
def test_focused_increases_go_to_the_attack_attribute_first(nex: int, focused_value: int) -> None:
    increases = sum(nex >= mark for mark in CHARACTER_RULES.increase_at_nex)
    for seed in SEEDS:
        attributes = sample_attributes(Random(seed), CHARACTER_RULES, 0.5, nex, focus="agility")
        assert attributes["agility"] == focused_value
        assert sum(attributes.values()) == 9 + increases
        assert max(attributes.values()) <= 5


def test_attack_focus_follows_its_probability() -> None:
    assert sample_attack_focus(Random(1), 0.0) is None
    focuses = {sample_attack_focus(Random(seed), 1.0) for seed in SEEDS}
    assert focuses == {"strength", "agility"}


def test_focused_builds_wield_a_weapon_for_their_attack_attribute() -> None:
    settings = tiny_settings(attack_attribute_focus_probability=1.0)
    for seed in SEEDS:
        build = sample_agent_build(Random(seed), tiny_catalog(), settings, "a", nex=20)
        attribute = "strength" if build.weapon.kind == "melee" else "agility"
        assert build.attributes[attribute] == 4


def test_focused_occultists_raise_presence_when_configured() -> None:
    settings = tiny_settings(
        attack_attribute_focus_probability=1.0, focus_attribute_by_class={"occultist": "presence"}
    )
    builds = [
        sample_agent_build(Random(seed), tiny_catalog(), settings, "a", nex=20) for seed in SEEDS
    ]
    occultists = [build for build in builds if build.class_rules.name == "occultist"]
    others = [build for build in builds if build.class_rules.name != "occultist"]
    assert occultists and all(build.attributes["presence"] == 4 for build in occultists)
    assert all(
        max(build.attributes["strength"], build.attributes["agility"]) == 4 for build in others
    )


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


def usable(class_rules: ClassRules = COMBATANT, nex: int = 20) -> list[WeaponSpec]:
    return usable_weapons(tiny_catalog(), tiny_settings(), class_rules, nex)


def test_weapon_follows_attack_attribute() -> None:
    assert choose_weapon(Random(1), usable(), 1, STRENGTH_FOCUS) == SWORD
    assert choose_weapon(Random(1), usable(), 1, AGILITY_FOCUS) == SHOTGUN


def test_tied_attributes_pick_either_kind() -> None:
    tied = STRENGTH_FOCUS | {"agility": 3}
    kinds = {choose_weapon(Random(s), usable(OCCULTIST), 2, tied).kind for s in SEEDS}
    assert kinds == {"melee", "firing"}


def test_weapon_falls_back_when_no_kind_fits() -> None:
    assert choose_weapon(Random(1), [SPEAR], 2, AGILITY_FOCUS) == SPEAR


def test_class_without_usable_weapon_is_rejected() -> None:
    catalog = replace(tiny_catalog(), weapons={"sword": SWORD})
    with pytest.raises(ValueError, match="'occultist' has no usable weapon at NEX 20"):
        usable_weapons(catalog, tiny_settings(), OCCULTIST, 20)


def test_usable_weapons_are_proficient_and_never_excluded() -> None:
    assert [weapon.name for weapon in usable(OCCULTIST)] == ["bow", "knife", "pistol", "spear"]


def test_below_every_rank_step_only_category_zero_is_usable() -> None:
    settings = tiny_settings(item_limits_by_nex=((15, {1: 3}),))
    weapons = usable_weapons(tiny_catalog(), settings, COMBATANT, 10)
    assert {weapon.category for weapon in weapons} == {0}


@pytest.mark.parametrize(
    ("nex", "categories"),
    [(5, {0, 1}), (10, {0, 1}), (15, {0, 1, 2}), (30, {0, 1, 2, 3}), (99, {0, 1, 2, 3, 4})],
)
def test_rank_limits_weapon_categories(nex: int, categories: set[int]) -> None:
    catalog = replace(tiny_catalog(), weapons=ARSENAL)
    weapons = usable_weapons(catalog, tiny_settings(), COMBATANT, nex)
    assert {weapon.category for weapon in weapons} == categories


def test_low_nex_builds_never_carry_a_disallowed_category() -> None:
    catalog, settings = replace(tiny_catalog(), weapons=ARSENAL), tiny_settings()
    for seed in SEEDS:
        recruit = sample_agent_build(Random(seed), catalog, settings, "a", nex=10)
        operator = sample_agent_build(Random(seed), catalog, settings, "a", nex=25)
        assert recruit.weapon.category <= 1
        assert operator.weapon.category <= 2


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


def test_grades_are_keyed_by_the_weapon_skill_and_at_most_one_save() -> None:
    for build in builds_at(10):
        skill = "melee" if build.weapon.kind == "melee" else "ranged"
        saves = set(build.grades) - {skill, "medicine"}
        assert skill in build.grades
        assert saves in ({"fortitude"}, {"reflexes"}, set())


def test_combatants_always_train_a_save_and_both_saves_appear() -> None:
    combatants = [b for b in builds_at(10) if b.class_rules is COMBATANT]
    assert all(set(b.grades) & {"fortitude", "reflexes"} for b in combatants)
    assert {save for b in combatants for save in b.grades} >= {"fortitude", "reflexes"}


@pytest.mark.parametrize(("base", "grade"), [(2, 10), (1, 5)])
def test_save_grade_rises_only_while_the_raises_have_room(base: int, grade: int) -> None:
    # Base + Intellect skills take each raise (p. 26); the attack skill takes one of them.
    rules = replace(CHARACTER_RULES, grade_raise_skill_base=base)
    attributes = {**STRENGTH_FOCUS, "intellect": 0}
    settings = tiny_settings(character_rules=rules)
    grades = sample_save_grades(Random(1), settings, "combatant", 40, attributes)
    assert list(grades.values()) == [grade]


def test_untrained_class_gets_no_save() -> None:
    settings = tiny_settings(save_training_probability={})
    assert sample_save_grades(Random(1), settings, "occultist", 70, STRENGTH_FOCUS) == {}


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
    assert wearable_protection(catalog, tiny_settings(), COMBATANT, {1: 2}, 5) is None
    assert sample_protection(Random(1), tiny_settings(), "combatant", None) is None


def test_protection_needs_a_free_slot_in_the_rank() -> None:
    settings = tiny_settings(protection_probability={"combatant": 1.0})
    worn = wearable_protection(tiny_catalog(), settings, COMBATANT, {1: 2}, 5)
    assert worn == LIGHT
    assert sample_protection(Random(1), settings, "combatant", worn) == LIGHT
    assert wearable_protection(tiny_catalog(), settings, COMBATANT, {2: 1}, 5) is None


def heavy_catalog() -> Catalog:
    unlocked = replace(COMBATANT.powers, proficiency_unlocks={"heavy_protection": 30})
    combatant = replace(COMBATANT, powers=unlocked)
    catalog = tiny_catalog()
    return replace(
        catalog,
        classes={**catalog.classes, "combatant": combatant},
        protections={**catalog.protections, "heavy": HEAVY},
        weapon_modifications={mod.mod_id: mod for mod in (CRUEL, ACCURATE, HOLLOW_POINT)},
    )


def test_combatant_wears_heavy_protection_once_it_may_and_fits() -> None:
    catalog, settings = heavy_catalog(), tiny_settings()
    combatant = catalog.classes["combatant"]
    assert wearable_protection(catalog, settings, combatant, {1: 3, 2: 1}, 30) == HEAVY
    assert wearable_protection(catalog, settings, combatant, {1: 3, 2: 1}, 25) == LIGHT
    assert wearable_protection(catalog, settings, combatant, {1: 3}, 30) == LIGHT


def test_weapon_gets_the_modifications_that_fit_attack_first() -> None:
    catalog = heavy_catalog()
    # Sword (I) + two mods = III; the rank takes one III item, so both fit; a third would not.
    assert best_weapon_modifications(catalog, SWORD, {1: 3, 2: 1, 3: 1}, ()) == (ACCURATE, CRUEL)
    # Only one more category fits: the attack bonus wins.
    assert best_weapon_modifications(catalog, SWORD, {1: 3, 2: 1}, ()) == (ACCURATE,)
    assert best_weapon_modifications(catalog, SWORD, {1: 3}, ()) == ()


def test_bullet_modifications_raise_the_ammo_item() -> None:
    catalog = heavy_catalog()
    # Pistol I with short bullets 0: accurate makes the pistol II, hollow point the ammo I.
    mods = best_weapon_modifications(catalog, PISTOL, {1: 2, 2: 1}, (1, 1))
    assert mods == (ACCURATE,)
    assert best_weapon_modifications(catalog, PISTOL, {1: 3, 2: 1}, ()) == (ACCURATE, HOLLOW_POINT)


def test_a_favorite_weapon_takes_more_modifications() -> None:
    catalog = heavy_catalog()
    # Sword I minus II = 0: accurate and cruel bring it back to category II, which fits.
    assert best_weapon_modifications(catalog, SWORD, {1: 3, 2: 1}, (), 2) == (ACCURATE, CRUEL)


def trail_catalog() -> Catalog:
    combatant_and_specialist = {name: TRAILS[name] for name in ("combatant", "specialist")}
    return replace(heavy_catalog(), trails=combatant_and_specialist)


def test_agents_draw_a_playable_trail_of_their_class_from_nex_10() -> None:
    catalog, rng = trail_catalog(), Random(4)
    assert sample_trail(rng, catalog, "combatant", 5) is None
    assert sample_trail(rng, catalog, "occultist", 99) is None
    drawn = [sample_trail(rng, catalog, "specialist", 10) for _ in range(200)]
    assert {trail.trail_id for trail in drawn if trail} == {
        "sniper",
        "infiltrator",
        "field_medic",
        "negotiator",
    }


def test_sampled_builds_carry_their_trail() -> None:
    catalog, rng = trail_catalog(), Random(5)
    builds = [sample_agent_build(rng, catalog, tiny_settings(), "agent", nex=40) for _ in range(30)]
    pairs = [(b.trail.class_name, b.class_rules.name) for b in builds if b.trail is not None]
    assert pairs
    assert all(trail_class == class_name for trail_class, class_name in pairs)


def test_sampled_builds_carry_weapon_modifications() -> None:
    catalog = heavy_catalog()
    rng = Random(2)
    builds = [sample_agent_build(rng, catalog, tiny_settings(), "agent", nex=55) for _ in range(30)]
    assert any(build.weapon_modifications for build in builds)


@pytest.mark.parametrize(
    ("categories", "fits"),
    [([], True), ([0, 0, 0], True), ([1, 1], True), ([1, 1, 1], False), ([2], False)],
)
def test_loadout_fits_counts_every_limited_item(categories: list[int], fits: bool) -> None:
    assert loadout_fits({1: 2}, categories) is fits


def test_weapon_item_categories_add_the_ammunition() -> None:
    assert weapon_item_categories(SHOTGUN) == (1, 1)
    assert weapon_item_categories(SWORD) == (1,)


def test_worn_protection_leaves_no_room_for_weapon_and_long_ammo() -> None:
    # Regression: a recruit (2 x I) in light protection (I) used to take a shotgun (I) and
    # its shells (I), three category I items.
    names = {w.name for w in usable_weapons(tiny_catalog(), tiny_settings(), COMBATANT, 5, (1,))}
    assert "shotgun" not in names
    assert {"pistol", "sword"} <= names


def test_nex_5_recruit_loadout_never_exceeds_the_rank_limit() -> None:
    limits = item_limits_at(tiny_settings(), 5)
    for build in builds_at(5):
        worn = () if build.protection is None else (build.protection.category,)
        assert loadout_fits(limits, (*weapon_item_categories(build.weapon), *worn))


def test_every_class_is_drawn() -> None:
    assert {b.class_rules.name for b in builds_at(5)} == {"combatant", "specialist", "occultist"}


def test_project_config_recruit_loadout_fits_the_rank() -> None:
    # The shipped weapons table: hunting rifle and shotgun need category I ammunition.
    configs = Path(__file__).parents[2] / "configs"
    rules = yaml.safe_load((configs / "rules.yaml").read_text())
    sampling = yaml.safe_load((configs / "encounters.yaml").read_text())["sampling"]
    settings = parse_sampling_settings(sampling, rules)
    catalog = load_catalog(
        configs / "rules.yaml", configs / "generic_threats.yaml", configs / "encounters.yaml"
    )
    limits = item_limits_at(settings, 5)
    for seed in SEEDS:
        build = sample_agent_build(Random(seed), catalog, settings, "a", nex=5)
        worn = () if build.protection is None else (build.protection.category,)
        assert loadout_fits(limits, (*weapon_item_categories(build.weapon), *worn))


def cursed_catalog() -> Catalog:
    curses = {
        "energetic": WeaponModification(
            "energetic", frozenset({"melee"}), element="energy", curse_surcharge=1
        ),
        "erosive": WeaponModification(
            "erosive", frozenset({"melee"}), element="death", curse_surcharge=1
        ),
    }
    accessories = (
        AccessoryCurse("defense", "energy", curse_surcharge=1, defense_bonus=5),
        AccessoryCurse("effort", "death", curse_surcharge=1, effort_bonus=5),
        AccessoryCurse("vitality", "blood", curse_surcharge=1, hit_points_bonus=15),
    )
    catalog = heavy_catalog()
    return replace(
        catalog,
        weapon_modifications={**catalog.weapon_modifications, **curses},
        accessory_curses={curse.curse_id: curse for curse in accessories},
        curse_rules=CurseRules(30, 1, {"energy": "death", "death": "blood"}),
    )


def test_curses_come_first_and_never_clash() -> None:
    catalog, limits = cursed_catalog(), {1: 3, 2: 3, 3: 2, 4: 1}
    # Sword I + Energetica (II) = III, + accurate = IV; Erosiva (Death) clashes with Energy.
    chosen = best_weapon_modifications(catalog, SWORD, limits, (), cursed=True)
    assert [mod.mod_id for mod in chosen] == ["energetic", "accurate"]
    assert all(m.element is None for m in best_weapon_modifications(catalog, SWORD, limits, ()))


def test_the_accessory_takes_what_the_limits_leave() -> None:
    catalog = cursed_catalog()
    picked = best_accessory_curses(catalog, {1: 3, 2: 3, 3: 2, 4: 1}, (4,))
    # Defense makes a III accessory; Effort (Death) clashes; Vitality would make it IV, taken.
    assert [curse.curse_id for curse in picked] == ["defense"]
    assert best_accessory_curses(catalog, {1: 3, 2: 1}, ()) == ()


def test_cursed_items_start_at_special_agent() -> None:
    catalog, rng = cursed_catalog(), Random(3)
    early = [sample_agent_build(rng, catalog, tiny_settings(), "a", nex=25) for _ in range(20)]
    late = [sample_agent_build(rng, catalog, tiny_settings(), "a", nex=55) for _ in range(20)]
    assert not any(build.accessory_curses for build in early)
    assert all(build.accessory_curses for build in late)


def project_build(class_name: str, nex: int, weapon: str, **fields: object) -> AgentBuild:
    base: dict[str, object] = {"protection": None, "grades": {"melee": 5}}
    base.update(fields)
    attributes = {"agility": 3, "strength": 3, "intellect": 2, "presence": 1, "vigor": 2}
    return AgentBuild(
        "agent",
        CATALOG.classes[class_name],
        nex,
        attributes,
        CATALOG.weapons[weapon],
        **base,  # type: ignore[arg-type]
    )


def power_ids(build: AgentBuild) -> list[str]:
    return [power.power_id for power in sample_class_powers(CATALOG, build)]


def test_class_powers_follow_the_priority_and_the_gear() -> None:
    assert power_ids(project_build("combatant", 10, "katana")) == []
    assert power_ids(project_build("combatant", 15, "katana")) == ["heavy_blow"]
    heavy = CATALOG.protections["heavy"]
    worn = project_build("combatant", 99, "katana", protection=heavy)
    assert power_ids(worn) == [
        "heavy_blow",
        "heavy_protection",
        "defensive_reflexes",
        "war_tank",
        "iron_blood",
    ]
    # A gunner skips Golpe Pesado and Tiro Certeiro (bows only) and never takes heavy weapons.
    gunner = project_build("combatant", 60, "pistol", grades={"ranged": 10})
    # Transcender (Sangue de Ferro) comes last: a pick no class power fills.
    assert power_ids(gunner) == ["hold_the_trigger", "defensive_reflexes", "iron_blood"]
    specialist = project_build("specialist", 99, "pistol")
    assert power_ids(specialist) == ["advanced_ballistics", "iron_blood"]
    assert power_ids(project_build("occultist", 30, "dagger")) == [
        "potent_ritual",
        "element_specialist",
    ]


def test_iron_blood_trades_a_level_of_san_for_hit_points() -> None:
    # Transcender (p. 26) for Sangue de Ferro (p. 116): +2 HP per NEX, no SAN that NEX (3).
    build = project_build("combatant", 50, "katana")
    iron = next(p for p in CATALOG.class_powers["combatant"] if p.power_id == "iron_blood")
    plain = build_agent(build, CATALOG.nex_levels)
    transcended = build_agent(replace(build, class_powers=(iron,)), CATALOG.nex_levels)
    assert transcended.max_hit_points - plain.max_hit_points == 20
    assert plain.max_sanity - transcended.max_sanity == 3


def test_sampled_agents_carry_class_powers() -> None:
    rng, settings = Random(5), tiny_settings()
    builds = [sample_agent_build(rng, CATALOG, settings, "agent", nex=60) for _ in range(10)]
    assert all(build.class_powers for build in builds)


def test_a_field_medic_always_trains_medicine() -> None:
    medic = TRAILS["specialist"]["field_medic"]
    settings = tiny_settings(medicine_training_probability={})
    grades = sample_medicine_grade(
        Random(1), settings, "specialist", medic, grades={}, attributes=STRENGTH_FOCUS, nex=10
    )
    assert grades == {"medicine": 5}
    none = sample_medicine_grade(
        Random(1), settings, "specialist", None, grades={}, attributes=STRENGTH_FOCUS, nex=10
    )
    assert none == {}


@pytest.mark.parametrize(("raised", "grade"), [({}, 10), ({"melee": 10, "reflexes": 10}, 5)])
def test_medicine_rises_only_while_the_raises_have_room(raised: dict[str, int], grade: int) -> None:
    # 2 + Intellect 0 skills take each raise (p. 26): two raised skills leave no room.
    settings = tiny_settings(medicine_training_probability={"specialist": 1.0})
    attributes = {**STRENGTH_FOCUS, "intellect": 0}
    grades = sample_medicine_grade(
        Random(1), settings, "specialist", None, grades=raised, attributes=attributes, nex=40
    )
    assert grades == {"medicine": grade}


def test_some_sampled_agents_train_medicine() -> None:
    trained = [b for b in builds_at(10) if "medicine" in b.grades]
    assert 0 < len(trained) < len(builds_at(10))
