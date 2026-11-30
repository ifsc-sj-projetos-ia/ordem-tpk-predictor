"""Generic threats follow the VD trends of the real ones and round-trip through the schema."""

from dataclasses import replace

import pytest

from ordem_tpk.catalog.generic import (
    GENERIC_TIERS,
    REFERENCE_DEFENSE,
    Trend,
    derive_generic_threats,
    fit_damage_attack,
    fit_trend,
    fit_trends,
    generic_threat,
    generic_threats_document,
    strongest_attack,
)
from ordem_tpk.catalog.parsing import parse_threats
from ordem_tpk.rules.attack import expected_damage
from ordem_tpk.rules.being import Attack, CheckBonus
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from ordem_tpk.rules.threats import ThreatSpec

# Made-up stat blocks: real ones never enter the repo (docs/adr/0001).


def made_up_threat(challenge_value: int, resistance: int = 0) -> ThreatSpec:
    step = challenge_value // 10
    weak = Attack("poke", 1, CheckBonus(1, 0), (DamageComponent(1, 4, 0, "impact"),))
    strong = Attack(
        "maul", 1 + step // 8, CheckBonus(2, step), (DamageComponent(1, 6, step, "slashing"),)
    )
    return ThreatSpec(
        threat_id=f"made_up_{challenge_value}",
        challenge_value=challenge_value,
        defense=12 + step,
        hit_points=10 * step,
        initiative=CheckBonus(1, step),
        fortitude=CheckBonus(2, step),
        attacks=(weak, strong),
        defenses=DamageDefenses(resistances={"impact": resistance, "fire": 50}),
        reflexes=CheckBonus(3, step),
        will=CheckBonus(1, step // 2),
    )


def made_up_catalog() -> list[ThreatSpec]:
    return [made_up_threat(vd, resistance=vd // 10) for vd in (10, 40, 80, 160)]


def test_trend_through_points() -> None:
    trend = fit_trend([(10, 5), (20, 7), (30, 9)])
    assert trend.intercept == pytest.approx(3.0)
    assert trend.slope == pytest.approx(0.2)
    assert trend.at(40) == pytest.approx(11.0)


def test_trend_needs_two_distinct_vds() -> None:
    with pytest.raises(ValueError, match=r"two or more distinct VDs.*\[20, 20\]"):
        fit_trend([(20, 1), (20, 3)])


def test_strongest_attack_uses_reference_defense() -> None:
    assert strongest_attack(made_up_threat(40)).name == "maul"


def test_strongest_attack_rejects_threat_without_attacks() -> None:
    spec = made_up_threat(10)
    unarmed = replace(spec, threat_id="unarmed", attacks=())
    with pytest.raises(ValueError, match="threat 'unarmed' has no attacks"):
        strongest_attack(unarmed)


def test_trends_follow_linear_traits() -> None:
    trends = fit_trends(made_up_catalog())
    assert trends["defense"].at(100) == pytest.approx(22.0)
    assert trends["hit_points"].at(100) == pytest.approx(100.0)
    assert trends["physical_resistance"].at(80) == pytest.approx(2.0)


def test_dice_trends_keep_attribute_zero_saves() -> None:
    # Regression: saves printed -2O (attribute 0, rulebook p. 14) used to be left out of the
    # dice fit; parsed as 0 they pull the line down like any other weak save.
    weak_save = replace(made_up_threat(80), fortitude=CheckBonus(0, 8))
    trends = fit_trends([*made_up_catalog(), weak_save])
    assert trends["fortitude_dice"].at(80) == pytest.approx(1.6, abs=0.01)
    assert trends["fortitude_bonus"].at(80) == pytest.approx(8.0)


def test_damage_attack_matches_target() -> None:
    attack = fit_damage_attack(CheckBonus(3, 10), 2, 30.0)
    assert expected_damage(attack, REFERENCE_DEFENSE, DamageDefenses()) == pytest.approx(
        30.0, abs=0.25
    )
    assert (attack.count, attack.check) == (2, CheckBonus(3, 10))


def test_generic_threat_reads_the_trends() -> None:
    flat = {
        trait: Trend(value, 0.0)
        for trait, value in {
            "defense": 18.4,
            "hit_points": 60.6,
            "initiative_dice": 2.0,
            "initiative_bonus": 4.0,
            "fortitude_dice": 3.0,
            "fortitude_bonus": -2.0,
            "reflexes_dice": 2.4,
            "reflexes_bonus": 5.0,
            "will_dice": 1.0,
            "will_bonus": 2.2,
            "attack_dice": 0.2,
            "attack_bonus": 6.0,
            "attack_count": 1.0,
            "damage_per_action": 10.0,
            "physical_resistance": 2.0,
        }.items()
    }
    spec = generic_threat(60, flat)
    assert (spec.threat_id, spec.defense, spec.hit_points) == ("generic_vd_60", 18, 61)
    assert (spec.fortitude, spec.reflexes, spec.will) == (
        CheckBonus(3, 0),
        CheckBonus(2, 5),
        CheckBonus(1, 2),
    )
    assert spec.attacks[0].check == CheckBonus(1, 6)
    assert spec.defenses.resistances == {"ballistic": 2, "slashing": 2, "impact": 2, "piercing": 2}


def test_one_generic_threat_per_tier() -> None:
    generics = derive_generic_threats(made_up_catalog())
    assert [spec.challenge_value for spec in generics] == list(GENERIC_TIERS)
    assert all(len(spec.attacks) == 1 for spec in generics)
    assert generics[0].defenses.resistances == {}


def test_generic_threats_grow_with_vd() -> None:
    generics = derive_generic_threats(made_up_catalog())
    hit_points = [spec.hit_points for spec in generics]
    assert hit_points == sorted(hit_points)


def test_document_round_trips_through_parser() -> None:
    generics = derive_generic_threats(made_up_catalog())
    parsed = parse_threats(generic_threats_document(generics))
    assert tuple(parsed.values()) == generics


def test_document_carries_only_generic_names() -> None:
    document = generic_threats_document(derive_generic_threats(made_up_catalog()))
    entry = document["creatures"][0]
    assert entry["display_name"] == "Ameaça genérica VD 10"
    assert entry["category"] == "generic"
    assert "made_up" not in str(document)
