"""Config documents become rules-domain specs; malformed input names what is wrong."""

from typing import Any

import pytest

from ordem_tpk.catalog.parsing import (
    build_catalog,
    parse_excluded_threats,
    parse_rules,
    parse_threats,
)
from ordem_tpk.rules.being import Attack, CheckBonus
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from ordem_tpk.rules.powers import AttackBoost, ClassPowers
from ordem_tpk.rules.threats import spawn_threat

# Made-up numbers throughout: real stat blocks never enter the repo (docs/adr/0001).


def rules_doc() -> dict[str, Any]:
    return {
        "nex_levels": [5, 10, 15],
        "classes": {
            "fighter": {
                "hit_points": {"initial": 21, "per_level": 5},
                "effort_points": {"initial": 3, "per_level": 2},
                "proficiencies": ["simple_weapons", "tactical_weapons"],
                "special_attack": [{"from_nex": 10, "cost": 2, "bonus": 4}],
            }
        },
        "defense": {"base": 11},
        "weapons": {
            "stick": {
                "category": 0,
                "damage": [1, 5],
                "critical": [20, 2],
                "kind": "melee",
                "type": "impact",
            },
            "blade": {
                "category": 1,
                "damage": [2, 7],
                "critical": [18, 3],
                "kind": "melee",
                "type": "slashing",
                "tactical": True,
            },
            "fist": {
                "category": None,
                "damage": [1, 3],
                "critical": [20, 2],
                "kind": "melee",
                "type": "impact",
            },
        },
        "protections": {
            "light": {"defense": 4, "category": 1},
            "heavy": {"defense": 9, "category": 2, "resistance": {"impact": 3}},
            "shield": {"defense": 1, "category": 1},
        },
        "encounter_balance": {"easy": 0.4, "balanced": 1, "hard": 1.7},
    }


def creature(threat_id: str = "made_up", **overrides: Any) -> dict[str, Any]:
    entry: dict[str, Any] = {
        "id": threat_id,
        "challenge_value": 30,
        "defense": 16,
        "hit_points": 44,
        "initiative": {"dice": 2, "bonus": 3},
        "saves": {
            "fortitude": {"dice": 3, "bonus": 7},
            "reflexes": {"dice": 2, "bonus": 1},
            "will": {"dice": 1, "bonus": 5},
        },
        "attributes": {"vigor": 4, "agility": 2, "presence": 0},
        "resistances": {"cold": 6},
        "vulnerabilities": ["fire"],
        "immunities": ["mental"],
        "attacks": [
            {
                "name": "swipe",
                "kind": "melee",
                "count": 2,
                "test": {"dice": 2, "bonus": 6},
                "damage": [
                    {"dice": 1, "sides": 6, "bonus": 2, "type": "slashing"},
                    {"dice": 1, "sides": 4, "bonus": 0, "type": "cold"},
                ],
                "critical": {"threat_range": 19, "multiplier": 3},
            }
        ],
    }
    entry.update(overrides)
    return entry


def encounters_doc(*excluded: str, approximated: tuple[str, ...] = ()) -> dict[str, Any]:
    doc: dict[str, Any] = {"excluded_threats": {threat_id: "reason" for threat_id in excluded}}
    if approximated:
        doc["approximated_threats"] = {threat_id: "reason" for threat_id in approximated}
    return doc


def test_rules_numbers_are_read() -> None:
    rules = parse_rules(rules_doc())
    assert rules.nex_levels == (5, 10, 15)
    assert rules.defense_base == 11
    assert rules.encounter_balance == {"easy": 0.4, "balanced": 1.0, "hard": 1.7}


def test_class_progression_and_proficiencies() -> None:
    fighter = parse_rules(rules_doc()).classes["fighter"]
    assert (fighter.hit_points_initial, fighter.hit_points_per_level) == (21, 5)
    assert fighter.proficiencies == {"simple_weapons", "tactical_weapons"}
    assert fighter.powers == ClassPowers(3, 2, (AttackBoost(10, 2, 4),))


def test_weapons_get_proficiency_from_tactical_flag() -> None:
    weapons = parse_rules(rules_doc()).weapons
    assert weapons["stick"].proficiency == "simple_weapons"
    blade = weapons["blade"]
    assert blade.proficiency == "tactical_weapons"
    assert (blade.dice, blade.sides, blade.threat_range, blade.multiplier) == (2, 7, 18, 3)
    assert (blade.kind, blade.damage_type) == ("melee", "slashing")


def test_heavy_weapons_need_their_own_proficiency() -> None:
    doc = rules_doc()
    cannon = {"category": 3, "damage": [10, 8], "critical": [20, 2], "kind": "firing"}
    doc["weapons"]["cannon"] = cannon | {"type": "impact", "heavy": True}
    assert parse_rules(doc).weapons["cannon"].proficiency == "heavy_weapons"


def test_weapons_carry_their_item_category() -> None:
    weapons = parse_rules(rules_doc()).weapons
    assert (weapons["stick"].category, weapons["blade"].category) == (0, 1)


def test_weapons_carry_their_ammo_category() -> None:
    doc = rules_doc()
    doc["weapons"]["blade"]["ammo_category"] = 1
    weapons = parse_rules(doc).weapons
    assert (weapons["stick"].ammo_category, weapons["blade"].ammo_category) == (None, 1)


def test_non_integer_ammo_category_is_rejected() -> None:
    doc = rules_doc()
    doc["weapons"]["blade"]["ammo_category"] = "I"
    with pytest.raises(ValueError, match="weapons.blade.ammo_category must be an int, got 'I'"):
        parse_rules(doc)


def test_protections_carry_their_item_category() -> None:
    protections = parse_rules(rules_doc()).protections
    assert (protections["light"].category, protections["heavy"].category) == (1, 2)


def test_non_integer_weapon_category_is_rejected() -> None:
    doc = rules_doc()
    doc["weapons"]["blade"]["category"] = "II"
    with pytest.raises(ValueError, match="weapons.blade.category must be an int"):
        parse_rules(doc)


def test_weapon_without_category_is_skipped() -> None:
    assert "fist" not in parse_rules(rules_doc()).weapons


def test_shield_needs_heavy_protection_proficiency() -> None:
    protections = parse_rules(rules_doc()).protections
    assert protections["light"].proficiency == "light_protection"
    assert protections["heavy"].proficiency == "heavy_protection"
    assert protections["shield"].proficiency == "heavy_protection"
    assert protections["heavy"].resistances == {"impact": 3}
    assert protections["light"].resistances == {}


def test_unknown_protection_is_rejected() -> None:
    doc = rules_doc()
    doc["protections"]["cape"] = {"defense": 1, "category": 0}
    with pytest.raises(ValueError, match="unknown protection 'cape'"):
        parse_rules(doc)


def test_threat_stat_block_is_read() -> None:
    spec = parse_threats({"creatures": [creature()]})["made_up"]
    assert (spec.challenge_value, spec.defense, spec.hit_points) == (30, 16, 44)
    assert spec.initiative == CheckBonus(2, 3)
    assert spec.fortitude == CheckBonus(3, 7)
    assert spec.defenses.resistances == {"cold": 6}
    assert spec.defenses.vulnerabilities == {"fire"}
    assert spec.defenses.immunities == {"mental"}
    assert spec.defenses.aimed_ignores == frozenset()


def test_aimed_shot_bypass_is_read() -> None:
    # Corpo Fechado (rulebook p. 211), as livro/creatures.yaml writes it.
    entry = creature() | {"immunities": ["ballistic"]}
    entry["aimed_shot_ignores_immunities"] = ["ballistic"]
    spec = parse_threats({"creatures": [entry]})["made_up"]
    assert spec.defenses.aimed_ignores == {"ballistic"}


def test_threat_element_reaches_its_combat_instance() -> None:
    specs = parse_threats({"creatures": [creature(element="blood"), creature("person")]})
    assert (spawn_threat(specs["made_up"]).element, specs["person"].element) == ("blood", None)


def test_threat_attack_is_read() -> None:
    (swipe,) = parse_threats({"creatures": [creature()]})["made_up"].attacks
    assert swipe == Attack(
        "swipe",
        2,
        CheckBonus(2, 6),
        (DamageComponent(1, 6, 2, "slashing"), DamageComponent(1, 4, 0, "cold")),
        threat_range=19,
        multiplier=3,
    )


def test_ranged_threat_attack_is_not_melee() -> None:
    entry = creature()
    entry["attacks"][0]["kind"] = "ranged"
    (shot,) = parse_threats({"creatures": [entry]})["made_up"].attacks
    assert not shot.melee


def test_threat_attack_without_kind_is_melee() -> None:
    entry = creature()
    del entry["attacks"][0]["kind"]
    assert parse_threats({"creatures": [entry]})["made_up"].attacks[0].melee


def test_unknown_threat_attack_kind_is_named() -> None:
    entry = creature()
    entry["attacks"][0]["kind"] = "psychic"
    with pytest.raises(
        ValueError, match=r"kind must be one of \['melee', 'ranged'\], got 'psychic'"
    ):
        parse_threats({"creatures": [entry]})


def test_threat_keeps_all_three_saves() -> None:
    spec = parse_threats({"creatures": [creature()]})["made_up"]
    assert (spec.fortitude, spec.reflexes, spec.will) == (
        CheckBonus(3, 7),
        CheckBonus(2, 1),
        CheckBonus(1, 5),
    )


def test_saves_fall_back_to_attributes_without_saves() -> None:
    entry = creature()
    del entry["saves"]
    spec = parse_threats({"creatures": [entry]})["made_up"]
    assert (spec.fortitude, spec.reflexes, spec.will) == (
        CheckBonus(4, 0),
        CheckBonus(2, 0),
        CheckBonus(0, 0),
    )


def test_printed_minus_two_dice_read_as_attribute_zero() -> None:
    # Regression: stat blocks print attribute 0 as -2O (rulebook p. 14, p. 257, p. 268); it
    # used to reach the dice as a negative pool.
    entry = creature(initiative={"dice": -2, "bonus": 1})
    entry["saves"]["fortitude"] = {"dice": -2, "bonus": 0}
    entry["attacks"][0]["test"] = {"dice": -2, "bonus": 4}
    spec = parse_threats({"creatures": [entry]})["made_up"]
    assert (spec.initiative, spec.fortitude) == (CheckBonus(0, 1), CheckBonus(0, 0))
    assert spec.attacks[0].check == CheckBonus(0, 4)


@pytest.mark.parametrize("dice", [-1, -3])
def test_other_negative_dice_are_rejected(dice: int) -> None:
    entry = creature(initiative={"dice": dice, "bonus": 0})
    with pytest.raises(ValueError, match=rf"initiative.dice must be an int >= 0.*got {dice}"):
        parse_threats({"creatures": [entry]})


def test_missing_critical_uses_rulebook_default() -> None:
    entry = creature()
    del entry["attacks"][0]["critical"]
    (swipe,) = parse_threats({"creatures": [entry]})["made_up"].attacks
    assert (swipe.threat_range, swipe.multiplier) == (20, 2)


def test_damage_defenses_are_optional() -> None:
    entry = creature()
    for key in ("resistances", "vulnerabilities", "immunities"):
        del entry[key]
    defenses = parse_threats({"creatures": [entry]})["made_up"].defenses
    assert defenses == DamageDefenses()


def test_threat_without_attacks_is_parsed() -> None:
    assert parse_threats({"creatures": [creature(attacks=[])]})["made_up"].attacks == ()


def test_duplicate_threat_id_is_rejected() -> None:
    with pytest.raises(ValueError, match="duplicate threat id 'made_up'"):
        parse_threats({"creatures": [creature(), creature()]})


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        (creature(defense="high"), "threat 'made_up'.defense must be an int, got 'high'"),
        (creature(defense=True), "must be an int, got True"),
        (creature(id=""), r"creatures\[0\].id must be a non-empty string"),
        (creature(attacks={"swipe": 1}), "attacks must be a list"),
        (creature(initiative=[2, 3]), "initiative must be a mapping"),
        (creature(saves={}), "is missing key 'fortitude'"),
        (creature(saves={"fortitude": {"dice": 1, "bonus": 0}}), "is missing key 'reflexes'"),
    ],
)
def test_malformed_threat_names_the_value(entry: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_threats({"creatures": [entry]})


@pytest.mark.parametrize(
    ("section", "name", "value", "message"),
    [
        (
            "weapons",
            "stick",
            {"category": 0, "damage": [1], "critical": [20, 2]},
            r"weapons.stick.damage must be a two-int list like \[1, 6\]",
        ),
        ("encounter_balance", "easy", "half", "encounter_balance.easy must be a number"),
        ("encounter_balance", "hard", False, "must be a number, got False"),
        ("classes", "fighter", "tough", "classes.fighter must be a mapping"),
    ],
)
def test_malformed_rules_name_the_value(
    section: str, name: str, value: object, message: str
) -> None:
    doc = rules_doc()
    doc[section][name] = value
    with pytest.raises(ValueError, match=message):
        parse_rules(doc)


def test_missing_rules_key_lists_present_keys() -> None:
    doc = rules_doc()
    del doc["weapons"]
    with pytest.raises(ValueError, match="rules is missing key 'weapons'"):
        parse_rules(doc)


def test_excluded_threats_are_the_ids() -> None:
    assert parse_excluded_threats(encounters_doc("a", "b")) == {"a", "b"}


def test_catalog_joins_the_three_documents() -> None:
    catalog = build_catalog(
        rules_doc(),
        {"creatures": [creature("armed"), creature("swarm", attacks=[])]},
        encounters_doc("swarm"),
    )
    assert list(catalog.sampleable_threats) == ["armed"]
    assert catalog.defense_base == 11
    assert catalog.nex_levels == (5, 10, 15)
    assert set(catalog.weapons) == {"stick", "blade"}


def test_catalog_rejects_unknown_excluded_threat() -> None:
    # Regression: a typo in excluded_threats used to be accepted silently.
    with pytest.raises(ValueError, match=r"excluded_threats \['swarn'\] match no threat"):
        build_catalog(rules_doc(), {"creatures": [creature("armed")]}, encounters_doc("swarn"))


def test_approximated_threats_keep_their_reason_and_are_sampled() -> None:
    threats = {"creatures": [creature("armed"), creature("boss")]}
    catalog = build_catalog(rules_doc(), threats, encounters_doc(approximated=("boss",)))
    assert catalog.approximated_threats == {"boss": "reason"}
    assert list(catalog.sampleable_threats) == ["armed", "boss"]


def test_catalog_rejects_unknown_approximated_threat() -> None:
    with pytest.raises(ValueError, match=r"approximated_threats \['bos'\] match no threat"):
        threats = {"creatures": [creature("armed")]}
        build_catalog(rules_doc(), threats, encounters_doc(approximated=("bos",)))


def test_generic_catalog_accepts_real_excluded_ids() -> None:
    generic = {"creatures": [creature("generic_vd_10"), creature("generic_vd_20")]}
    catalog = build_catalog(rules_doc(), generic, encounters_doc("bee_swarm"))
    assert list(catalog.sampleable_threats) == ["generic_vd_10", "generic_vd_20"]


def test_catalog_rejects_sampleable_threat_without_attacks() -> None:
    with pytest.raises(ValueError, match=r"threats \['swarm'\] have no attacks"):
        build_catalog(rules_doc(), {"creatures": [creature("swarm", attacks=[])]}, encounters_doc())
