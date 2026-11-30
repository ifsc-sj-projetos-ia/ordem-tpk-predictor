"""configs/sanity.yaml, first_aid, healing rituals, class SAN and creature presences parse."""

import copy
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
import yaml

from ordem_tpk.catalog.care import parse_care_rules, parse_disturbing_presence
from ordem_tpk.catalog.documents import threat_document
from ordem_tpk.catalog.parsing import build_catalog, parse_rules, parse_threat
from ordem_tpk.catalog.powers import parse_powers
from ordem_tpk.catalog.rituals import parse_healing_ritual
from ordem_tpk.rules.being import DisturbingPresence
from ordem_tpk.rules.healing import FirstAidRules
from ordem_tpk.rules.sanity import CalmRules, PresenceRules, RitualSanityRules
from tests.project_trails import KERBEROS_LIKE

CONFIGS = Path(__file__).parents[2] / "configs"


def read(name: str) -> Any:
    return yaml.safe_load((CONFIGS / name).read_text(encoding="utf-8"))


RULES, SANITY = read("rules.yaml"), read("sanity.yaml")


def test_project_sanity_and_first_aid_parse() -> None:
    care = parse_care_rules(RULES, SANITY)
    assert care.first_aid == FirstAidRules("medicine", 20, 5, 1, -5)
    assert care.sanity.presence == PresenceRules("will", 1, 6)
    assert care.sanity.turns_to_insane == 3
    assert care.sanity.calm == CalmRules("diplomacy", 20, 5, 1)
    assert care.sanity.ritual == RitualSanityRules("occultism", 20, 5, 1)


def test_catalog_has_care_rules_only_with_the_sanity_file() -> None:
    def catalog(sanity: object) -> Any:
        threats, encounters = read("generic_threats.yaml"), read("encounters.yaml")
        return build_catalog(RULES, threats, encounters, sanity_doc=sanity)

    assert catalog(None).care_rules is None
    assert catalog(SANITY).care_rules == parse_care_rules(RULES, SANITY)


def test_classes_read_their_san_and_always_trained_skills() -> None:
    classes = parse_rules(RULES).classes
    occultist, combatant = classes["occultist"], classes["combatant"]
    assert (occultist.sanity_initial, occultist.sanity_per_level) == (20, 5)
    assert occultist.trained_grades == {"occultism": 5, "will": 5}
    assert combatant.trained_grades == {}  # melee_or_ranged is the sheet's choice


def test_project_healing_rituals_follow_their_circles() -> None:
    healing = parse_powers(read("powers.yaml")).rituals.healing_rituals
    assert [(r.ritual_id, r.circle, r.cost) for r in healing] == [
        ("scarring", 1, 1),
        ("scarring", 2, 3),
        ("vital_transfusion", 3, 6),
        ("vital_transfusion", 4, 10),
    ]
    assert healing[0].heal is not None and healing[0].heal.average == 16.5
    assert (healing[2].heal, healing[2].transfer_max) == (None, 50)


def test_only_the_occultist_gets_healing_rituals() -> None:
    catalog = build_catalog(
        RULES, read("generic_threats.yaml"), read("encounters.yaml"), read("powers.yaml")
    )
    assert len(catalog.classes["occultist"].powers.healing_rituals) == 4
    assert catalog.classes["specialist"].powers.healing_rituals == ()


def test_healing_ritual_takes_one_target() -> None:
    entry = dict(read("powers.yaml")["healing_rituals"][0], targets=2)
    with pytest.raises(ValueError, match="targets is 2; expected 1"):
        parse_healing_ritual(entry)


def edited(change: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    doc: dict[str, Any] = copy.deepcopy(SANITY)
    change(doc)
    return doc


def _set(path: str, value: object) -> Callable[[dict[str, Any]], None]:
    *parents, key = path.split(".")

    def change(doc: dict[str, Any]) -> None:
        for parent in parents:
            doc = doc[parent]
        doc[key] = value

    return change


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        ("mental_damage.reduces", "hit_points", "reduces is 'hit_points'; the simulator plays"),
        ("mental_damage.sanity_floor", False, "sanity_floor is False"),
        ("creature_traits.paranormal_origin.has_sanity", True, "has_sanity is True"),
        ("creature_traits.disturbing_presence.save", "luck", "save is 'luck'; expected one of"),
        ("creature_traits.disturbing_presence.when", "each_round", "when is 'each_round'"),
        ("sanity_conditions.perturbed.below_fraction", 2, r"below_fraction must be in \(0, 1\]"),
        (
            "sanity_conditions.going_insane.turns_to_insane",
            0,
            "turns_to_insane must be an int >= 1",
        ),
        ("calm.skill", "charm", "calm.skill names skill 'charm'; expected one of"),
        ("calm.requires_trained", 1, "requires_trained is 1"),
        ("ritual_casting.non_fear.dc_add", "circle", "dc_add is 'circle'"),
    ],
)
def test_malformed_sanity_names_the_value(path: str, value: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_care_rules(RULES, edited(_set(path, value)))


def test_first_aid_penalty_must_not_be_a_bonus() -> None:
    rules = copy.deepcopy(RULES)
    rules["first_aid"]["no_kit_penalty"] = 5
    with pytest.raises(ValueError, match="no_kit_penalty must be an int <= 0, got 5"):
        parse_care_rules(rules, SANITY)


def test_creature_presence_is_read_with_its_challenge_value() -> None:
    entry = {"disturbing_presence": {"dc": 15, "mental_damage": {"dice": 3, "sides": 6}}}
    with pytest.raises(ValueError, match="missing key 'immune_from_nex'"):
        parse_disturbing_presence(entry, "aberration", 40)
    entry["disturbing_presence"]["immune_from_nex"] = None
    assert parse_disturbing_presence(entry, "x", 40) == DisturbingPresence(15, 3, 6, None, 40)
    assert parse_disturbing_presence({}, "person", 20) is None


def test_threat_documents_round_trip_a_presence() -> None:
    spec = replace(KERBEROS_LIKE, disturbing_presence=DisturbingPresence(35, 10, 6, 99, 340))
    parsed = parse_threat(threat_document(spec, "Kerberos", "creature"), "creatures[0]")
    assert parsed.disturbing_presence == spec.disturbing_presence
