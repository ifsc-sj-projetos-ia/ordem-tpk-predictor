"""configs/powers.yaml parses into item modifications, class powers and rituals."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from ordem_tpk.catalog.parsing import build_catalog, parse_rules
from ordem_tpk.catalog.powers import parse_powers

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


def powers_doc(**overrides: Any) -> dict[str, Any]:
    """A minimal made-up powers document; real numbers stay in configs/powers.yaml."""
    doc = {
        "weapon_modifications": [weapon_mod()],
        "effort_limit_per_turn": [{"from_nex": 5, "limit": 1}, {"from_nex": 15, "limit": 3}],
    }
    return doc | overrides


def test_protection_modifications_are_optional() -> None:
    powers = parse_powers(powers_doc())
    assert (list(powers.weapon_modifications), powers.protection_modifications) == (["cruel"], {})


def test_every_class_gets_the_effort_limits() -> None:
    catalog = build_catalog(
        read("rules.yaml"), read("generic_threats.yaml"), read("encounters.yaml"), powers_doc()
    )
    assert catalog.classes["occultist"].powers.effort_limits == ((5, 1), (15, 3))
    assert catalog.classes["combatant"].powers.special_attack[0].cost == 2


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
