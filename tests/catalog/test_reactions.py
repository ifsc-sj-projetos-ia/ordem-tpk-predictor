"""configs/rules.yaml surprise, conditions and defensive_reactions parse into typed rules."""

import copy
from pathlib import Path
from typing import Any

import pytest
import yaml

from ordem_tpk.catalog.parsing import build_catalog
from ordem_tpk.catalog.reactions import parse_reaction_rules
from ordem_tpk.rules.reactions import ConditionPenalty, DefensiveReaction
from tests.tiny_catalog import REACTION_RULES

CONFIGS = Path(__file__).parents[2] / "configs"
RULES = yaml.safe_load((CONFIGS / "rules.yaml").read_text(encoding="utf-8"))


def rules() -> dict[str, Any]:
    return copy.deepcopy(RULES)


def test_project_rules_parse() -> None:
    parsed = parse_reaction_rules(rules())
    assert parsed is not None
    assert parsed.reactions.per_round == 1
    assert parsed.reactions.block == DefensiveReaction("fortitude", "fortitude")
    assert parsed.reactions.dodge == DefensiveReaction("reflexes", "reflexes")
    assert parsed.reactions.counterattack == DefensiveReaction("melee")
    assert (parsed.surprise.first_round_with_turn, parsed.surprise.flat_footed) == (2, True)
    assert not (parsed.surprise.can_act or parsed.surprise.defensive_reactions)
    assert parsed.conditions.flat_footed == ConditionPenalty(-5, -1)
    assert parsed.conditions.helpless == ConditionPenalty(-10, reflexes_auto_fail=True)
    assert parsed.conditions.hurt_hit_points_fraction == 0.5


def test_tiny_catalog_mirrors_the_project_rules() -> None:
    assert parse_reaction_rules(rules()) == REACTION_RULES


def test_catalog_carries_the_reaction_rules() -> None:
    def read(name: str) -> Any:
        return yaml.safe_load((CONFIGS / name).read_text(encoding="utf-8"))

    catalog = build_catalog(rules(), read("generic_threats.yaml"), read("encounters.yaml"))
    assert catalog.reaction_rules == parse_reaction_rules(rules())


def test_rules_without_any_reaction_key_have_none() -> None:
    doc = {key: value for key, value in rules().items() if key != "defensive_reactions"}
    del doc["surprise"], doc["conditions"]
    assert parse_reaction_rules(doc) is None


def test_one_reaction_key_needs_the_others() -> None:
    doc = rules()
    del doc["surprise"]
    with pytest.raises(ValueError, match="missing key 'surprise'"):
        parse_reaction_rules(doc)


def broken(path: tuple[str, ...], value: object) -> dict[str, Any]:
    doc = rules()
    node = doc
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = value
    return doc


@pytest.mark.parametrize(
    ("path", "value", "message"),
    [
        (("surprise", "conditions"), ["helpless"], r"\['helpless'\].*subset of \['flat_footed'\]"),
        (("surprise", "first_round_with_turn"), 0, "int >= 1, got 0"),
        (("surprise", "can_act"), "no", "can_act must be true or false, got 'no'"),
        (("conditions", "hurt", "hit_points_fraction_at_most"), 1.5, r"\(0, 1\], got 1.5"),
        (("conditions", "flat_footed", "defense"), "-5", "flat_footed.defense must be an int"),
        (("defensive_reactions", "per_round"), -1, "int >= 0, got -1"),
        (("defensive_reactions", "dodge", "trigger"), "x", "dodge .*'x'.*targeted_by_attack"),
        (("defensive_reactions", "block", "requires_trained"), "luck", "skill 'luck'"),
        (("defensive_reactions", "dodge", "effect", "skill"), "melee", "effect names skill"),
    ],
)
def test_bad_values_are_named(path: tuple[str, ...], value: object, message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_reaction_rules(broken(path, value))
