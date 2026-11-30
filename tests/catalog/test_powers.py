"""configs/powers.yaml parses into item modifications, class powers and rituals."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from ordem_tpk.catalog.parsing import build_catalog, parse_rules
from ordem_tpk.catalog.powers import parse_powers
from ordem_tpk.rules.agents import has_proficiency
from ordem_tpk.rules.damage import DamageComponent

CONFIGS = Path(__file__).parents[2] / "configs"


def read(name: str) -> Any:
    return yaml.safe_load((CONFIGS / name).read_text(encoding="utf-8"))


def test_project_powers_file_parses() -> None:
    powers = parse_powers(read("powers.yaml"))
    assert powers.weapon_modifications["accurate"].attack_bonus == 2
    assert powers.weapon_modifications["explosive"].extra_damage == (2, 6)
    assert powers.weapon_modifications["hollow_point"].on_ammo
    assert powers.protection_modifications["armored"].applies_to == {"heavy"}


def test_project_weapons_name_their_ammunition() -> None:
    weapons = parse_rules(read("rules.yaml")).weapons
    assert (weapons["shotgun"].ammo, weapons["pistol"].ammo) == ("shells", "short_bullets")
    assert weapons["katana"].ammo is None


def test_catalog_without_powers_has_no_modifications() -> None:
    catalog = build_catalog(
        read("rules.yaml"), read("generic_threats.yaml"), read("encounters.yaml")
    )
    assert catalog.weapon_modifications == {}


def weapon_mod(**overrides: Any) -> dict[str, Any]:
    entry = {
        "id": "cruel",
        "attack_bonus": 0,
        "damage_bonus": 2,
        "threat_range_bonus": 0,
        "multiplier_bonus": 0,
        "extra_weapon_dice": 0,
        "extra_damage": None,
        "applies_to": ["melee"],
        "category_increase": 1,
    }
    return entry | overrides


def ritual(**overrides: Any) -> dict[str, Any]:
    entry = {
        "circle": 1,
        "from_nex": 5,
        "id": "zap",
        "cost": 1,
        "action": "standard",
        "damage": {"dice": 2, "sides": 6, "bonus": 1, "times": 1},
        "damage_type": "electricity",
        "targets": 1,
        "area_hits_allies": False,
        "save": "reflexes",
        "save_effect": "half",
        "range": "short",
        "sustained": False,
        "element": "energy",
    }
    return entry | overrides


def powers_doc(**overrides: Any) -> dict[str, Any]:
    """A minimal made-up powers document; real numbers stay in configs/powers.yaml."""
    doc = {
        "weapon_modifications": [weapon_mod()],
        "effort_limit_per_turn": [{"from_nex": 5, "limit": 1}, {"from_nex": 15, "limit": 3}],
        "ritual_circle_by_nex": [{"from_nex": 5, "circle": 1}, {"from_nex": 20, "circle": 2}],
        "ritual_cost_by_circle": {1: 1, 2: 4},
        "rituals": [
            ritual(),
            ritual(
                id="blast",
                circle=2,
                from_nex=20,
                cost=4,
                targets="all_in_area",
                area_hits_allies=True,
                save_effect="none",
                sustained=True,
            ),
        ],  # fmt: skip
        "ritual_dc": {"base": 10, "add": ["effort_limit", "presence"]},
        "ritual_elements": {"save_dice": 2, "oppresses": {"energy": "death"}},
        "heavy_protection": {"combatant_from_nex": 40},
    }
    return doc | overrides


def test_project_rituals_cover_every_circle() -> None:
    rituals = parse_powers(read("powers.yaml")).rituals
    assert {spell.circle for spell in rituals.rituals} == {1, 2, 3, 4}
    assert (rituals.dc_base, rituals.dc_terms) == (10, ("effort_limit", "presence"))
    burst = next(spell for spell in rituals.rituals if spell.ritual_id == "energy_burst")
    assert (burst.times, burst.area, burst.hits_allies, burst.sustained) == (10, True, True, False)
    chosen = next(spell for spell in rituals.rituals if spell.form == "verdadeiro")
    assert (chosen.ritual_id, chosen.damage, chosen.area) == (
        "electrocution",
        DamageComponent(8, 6, 0, "energy"),
        True,
    )
    # Inexistir, p. 134: Knowledge, Will partial, 2d12 on a passed save; discente +5 PE.
    erase, erase_discente = (
        spell for spell in rituals.rituals if spell.ritual_id == "nonexistence"
    )
    assert (erase.element, erase.save, erase.pass_damage) == (
        "knowledge",
        "will",
        DamageComponent(2, 12, 0, "knowledge"),
    )
    assert (erase_discente.cost, erase_discente.damage.average) == (15, 112.5)


def test_a_form_adds_its_cost_and_takes_the_circle_it_requires() -> None:
    zap_true = {"form": "verdadeiro", "extra_cost": 5, "requires_circle": 2, "save": "none"}
    rituals = parse_powers(powers_doc(rituals=[ritual(forms=[zap_true])])).rituals.rituals
    base, true = rituals
    assert (base.form, true.form, true.cost, true.from_nex, true.save) == (
        "basic",
        "verdadeiro",
        6,
        20,
        "none",
    )
    assert (true.element, true.oppresses, true.element_save_dice) == ("energy", "death", 2)


@pytest.mark.parametrize(
    ("form", "message"),
    [
        ({"form": "discente", "extra_cost": 2, "cost": 9}, r"has keys \['cost'\]"),
        ({"form": "master", "extra_cost": 2}, "form is 'master'"),
        ({"form": "discente", "extra_cost": 2, "requires_circle": 4}, "requires circle 4"),
    ],
)
def test_malformed_form_names_the_value(form: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_powers(powers_doc(rituals=[ritual(forms=[form])]))


def test_element_relation_names_unknown_elements() -> None:
    relation = {"save_dice": 2, "oppresses": {"energy": "rust"}}
    with pytest.raises(ValueError, match="'energy': 'rust'"):
        parse_powers(powers_doc(ritual_elements=relation))


def test_only_the_occultist_gets_rituals() -> None:
    catalog = build_catalog(
        read("rules.yaml"), read("generic_threats.yaml"), read("encounters.yaml"), powers_doc()
    )
    occultist = catalog.classes["occultist"].powers
    assert [spell.ritual_id for spell in occultist.rituals] == ["zap", "blast"]
    assert occultist.ritual_dc_terms == ("effort_limit", "presence")
    assert catalog.classes["combatant"].powers.rituals == ()
    zap, blast = occultist.rituals
    assert (zap.damage.bonus, zap.save, zap.half_on_save, zap.area) == (1, "reflexes", True, False)
    assert (blast.half_on_save, blast.area, blast.hits_allies, blast.sustained) == (
        False,
        True,
        True,
        True,
    )


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        (ritual(cost=2), r"has from_nex 5 and cost 2; expected \(5, 1\) for circle 1"),
        (ritual(targets=3), "targets is 3; expected 1 or 'all_in_area'"),
        (ritual(save="luck"), "save is 'luck'; expected one of"),
        (ritual(action="swift"), "action is 'swift'"),
        (ritual(sustained="yes"), "sustained must be true or false, got 'yes'"),
        (ritual(save_effect="partial"), "missing key 'pass_damage'|pass_damage"),
    ],
)
def test_malformed_ritual_names_the_value(entry: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_powers(powers_doc(rituals=[entry]))


def test_protection_modifications_are_optional() -> None:
    powers = parse_powers(powers_doc())
    assert (list(powers.weapon_modifications), powers.protection_modifications) == (["cruel"], {})


def test_every_class_gets_the_effort_limits() -> None:
    catalog = build_catalog(
        read("rules.yaml"), read("generic_threats.yaml"), read("encounters.yaml"), powers_doc()
    )
    assert catalog.classes["occultist"].powers.effort_limits == ((5, 1), (15, 3))
    assert catalog.classes["combatant"].powers.special_attack[0].cost == 2


def test_combatant_gains_heavy_protection_at_its_nex() -> None:
    catalog = build_catalog(
        read("rules.yaml"), read("generic_threats.yaml"), read("encounters.yaml"), powers_doc()
    )
    combatant, specialist = catalog.classes["combatant"], catalog.classes["specialist"]
    assert not has_proficiency(combatant, "heavy_protection", 35)
    assert has_proficiency(combatant, "heavy_protection", 40)
    assert not has_proficiency(specialist, "heavy_protection", 99)
    assert has_proficiency(specialist, "light_protection", 5)


def test_effort_limits_must_ascend() -> None:
    steps = [{"from_nex": 15, "limit": 3}, {"from_nex": 5, "limit": 1}]
    with pytest.raises(ValueError, match="must ascend by from_nex"):
        parse_powers(powers_doc(effort_limit_per_turn=steps))


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        (weapon_mod(applies_to=["thrown"]), r"applies_to has \['thrown'\]; expected"),
        (weapon_mod(applies_to=[]), "expected a non-empty subset"),
        (weapon_mod(damage_bonus="2"), "damage_bonus must be an int"),
    ],
)
def test_malformed_modification_names_the_value(entry: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_powers(powers_doc(weapon_modifications=[entry]))


def buff(**overrides: Any) -> dict[str, Any]:
    entry = {"id": "armor", "form": "basic", "circle": 1, "from_nex": 5, "cost": 1, "to": "self"}
    return entry | {"element": "blood", "defense_bonus": 5} | overrides


def test_project_buff_rituals_reach_the_occultist() -> None:
    buffs = parse_powers(read("powers.yaml")).rituals.buff_rituals
    # Armadura de Sangue discente, p. 125: +10 Defense and RD 5, needs the 3rd circle.
    armor = next(b for b in buffs if b.ritual_id == "blood_armor" and b.form == "discente")
    assert (armor.cost, armor.from_nex, armor.defense_bonus, armor.physical_resistance) == (
        6,
        55,
        10,
        5,
    )
    catalog = build_catalog(
        read("rules.yaml"),
        read("generic_threats.yaml"),
        read("encounters.yaml"),
        powers_doc(buff_rituals=[buff()]),
    )
    # Embaralhar verdadeiro, p. 131: eight copies for +16 Defense, needs the 3rd circle.
    shuffle = next(b for b in buffs if b.ritual_id == "shuffle" and b.form == "verdadeiro")
    assert (shuffle.cost, shuffle.from_nex, shuffle.defense_bonus, shuffle.images) == (6, 55, 16, 8)
    assert [b.ritual_id for b in catalog.classes["occultist"].powers.buff_rituals] == ["armor"]
    assert catalog.classes["combatant"].powers.buff_rituals == ()


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        (buff(luck=1), r"has keys \['luck'\]"),
        (buff(melee_only="yes"), "melee_only must be true or false, got 'yes'"),
        (buff(defense_bonus="lots"), "defense_bonus"),
        (buff(to="enemy"), "to is 'enemy'"),
    ],
)
def test_malformed_buff_ritual_names_the_value(entry: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_powers(powers_doc(buff_rituals=[entry]))


def hex_row(**overrides: Any) -> dict[str, Any]:
    entry = {"id": "wither", "form": "basic", "circle": 1, "from_nex": 5, "cost": 1}
    entry |= {"element": "death", "action": "standard", "save": "fortitude"}
    return entry | {"on_fail": {"defense": -2}} | overrides


def test_project_hex_rituals_reach_the_occultist() -> None:
    hexes = parse_powers(read("powers.yaml")).rituals.hex_rituals
    # Definhar discente, p. 129: exausto, or fatigado on a passed save; needs the 2nd circle.
    wither = next(h for h in hexes if h.ritual_id == "wither" and h.form == "discente")
    assert (wither.cost, wither.from_nex, wither.on_fail.attack_dice) == (3, 25, 2)
    assert (wither.on_pass.defense, wither.oppresses) == (-2, "blood")
    catalog = build_catalog(
        read("rules.yaml"),
        read("generic_threats.yaml"),
        read("encounters.yaml"),
        powers_doc(hex_rituals=[hex_row(save="none")]),
    )
    occultist_hexes = catalog.classes["occultist"].powers.hex_rituals
    assert [(h.ritual_id, h.on_pass.defense) for h in occultist_hexes] == [("wither", 0)]
    assert catalog.classes["combatant"].powers.hex_rituals == ()


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        (hex_row(luck=1), r"has keys \['luck'\]"),
        (hex_row(on_fail={"stun": 1}), r"on_fail has keys \['stun'\]"),
        (hex_row(on_pass={"defense": "lots"}), "on_pass.defense"),
        (hex_row(cost=2), "expected \\(5, 1\\) for circle 1"),
    ],
)
def test_malformed_hex_ritual_names_the_value(entry: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_powers(powers_doc(hex_rituals=[entry]))
