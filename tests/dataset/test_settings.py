from pathlib import Path
from typing import Any

import pytest
import yaml

from ordem_tpk.dataset.settings import (
    TacticsSampling,
    challenge_ratio_range_at,
    item_limits_at,
    parse_character_rules,
    parse_sampling_settings,
)
from ordem_tpk.rules.being import Side
from tests.tiny_catalog import CHARACTER_RULES, ITEM_LIMITS_BY_NEX, tiny_settings

CONFIGS = Path(__file__).parents[2] / "configs"


def load_config(name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = yaml.safe_load((CONFIGS / name).read_text())
    return loaded


def sampling_section(**overrides: Any) -> dict[str, Any]:
    section: dict[str, Any] = load_config("encounters.yaml")["sampling"]
    return section | overrides


def test_sampled_ratio_goes_past_the_rulebook_hard_step() -> None:
    # docs/adr/0020: the budget fills from below, so a cap at "hard" itself left hard fights
    # barely sampled.
    settings = parse_sampling_settings(sampling_section(), load_config("rules.yaml"))
    hard = load_config("rules.yaml")["encounter_balance"]["hard"]
    assert max(high for _, (_, high) in settings.challenge_ratio_by_nex) > hard


def test_repo_configs_parse() -> None:
    settings = parse_sampling_settings(sampling_section(), load_config("rules.yaml"))
    assert settings.challenge_ratio_by_nex[0] == (5, (0.05, 2.5))
    assert settings.party_size_weights[3] == 4.0
    assert settings.excluded_weapons == frozenset({"unarmed"})
    assert settings.attack_training_probability["combatant"] == 1.0
    assert settings.save_training_probability["combatant"] == 1.0
    assert settings.surprise_probability == {Side.PARTY: 0.05, Side.THREATS: 0.05}
    assert settings.character_rules == CHARACTER_RULES


def test_repo_config_focuses_occultists_on_presence() -> None:
    settings = parse_sampling_settings(sampling_section(), load_config("rules.yaml"))
    assert settings.focus_attribute_by_class == {"occultist": "presence"}


def test_focus_by_class_is_optional() -> None:
    section = sampling_section()
    section.pop("focus_attribute_by_class")
    assert (
        parse_sampling_settings(section, load_config("rules.yaml")).focus_attribute_by_class == {}
    )


def test_repo_config_samples_near_the_boundary() -> None:
    settings = parse_sampling_settings(sampling_section(), load_config("rules.yaml"))
    assert settings.boundary is not None
    assert settings.boundary.max_abs_log_rounds_ratio == 1.5


def test_boundary_sampling_is_optional() -> None:
    section = sampling_section(boundary_sampling=None)
    assert parse_sampling_settings(section, load_config("rules.yaml")).boundary is None


def test_repo_config_perturbs_stat_blocks() -> None:
    settings = parse_sampling_settings(sampling_section(), load_config("rules.yaml"))
    assert settings.perturbation is not None
    assert settings.perturbation.hit_points_factor == (0.6, 1.6)
    assert settings.perturbation.attack_count_shift == 1


def test_stat_perturbation_is_optional() -> None:
    section = sampling_section()
    section.pop("stat_perturbation")
    assert parse_sampling_settings(section, load_config("rules.yaml")).perturbation is None


def test_repo_config_draws_tactics_levels() -> None:
    settings = parse_sampling_settings(sampling_section(), load_config("rules.yaml"))
    assert settings.tactics == TacticsSampling((1.0, 20.0), 0.1, 0.1, (2.0, 2.0))
    without = sampling_section(tactics_sampling=None)
    assert parse_sampling_settings(without, load_config("rules.yaml")).tactics is None


def test_repo_item_limits_follow_the_rank_table() -> None:
    settings = parse_sampling_settings(sampling_section(), load_config("rules.yaml"))
    assert settings.item_limits_by_nex == ITEM_LIMITS_BY_NEX


def test_item_limit_steps_are_sorted_by_nex() -> None:
    section = sampling_section(item_limits_by_nex={"30": {3: 1}, 5: {1: 2}})
    settings = parse_sampling_settings(section, load_config("rules.yaml"))
    assert [nex for nex, _ in settings.item_limits_by_nex] == [5, 30]


@pytest.mark.parametrize(
    ("nex", "limits"),
    [
        (5, {1: 2}),
        (25, {1: 3, 2: 1}),
        (95, {1: 3, 2: 3, 3: 2, 4: 1}),
        (99, {1: 3, 2: 3, 3: 3, 4: 2}),
    ],
)
def test_item_limits_at_takes_the_highest_step_reached(nex: int, limits: dict[int, int]) -> None:
    assert item_limits_at(tiny_settings(), nex) == limits


RATIO_STEPS = ((5, (1.0, 2.0)), (15, (0.5, 1.0)))


@pytest.mark.parametrize(
    ("nex_mean", "ratio_range"), [(5, (1.0, 2.0)), (12.5, (1.0, 2.0)), (15, (0.5, 1.0))]
)
def test_ratio_range_follows_the_party_mean_nex(
    nex_mean: float, ratio_range: tuple[float, float]
) -> None:
    settings = tiny_settings(challenge_ratio_by_nex=RATIO_STEPS)
    assert challenge_ratio_range_at(settings, nex_mean) == ratio_range


def test_ratio_range_below_every_step_is_rejected() -> None:
    settings = tiny_settings(challenge_ratio_by_nex=((15, (0.5, 1.0)),))
    with pytest.raises(ValueError, match=r"no step at or below NEX 10; expected one of \[15\]"):
        challenge_ratio_range_at(settings, 10)


def test_item_limits_below_every_step_are_empty() -> None:
    assert item_limits_at(tiny_settings(item_limits_by_nex=((15, {1: 3}),)), 10) == {}


def test_character_rules_follow_rules_yaml() -> None:
    rules = parse_character_rules(load_config("rules.yaml"))
    assert rules.grade_bonuses == (5, 10, 15)
    assert rules.grade_raise_at_nex == (35, 70)
    assert (rules.grade_raise_skill_base, rules.grade_raise_skill_attribute) == (2, "intellect")
    assert rules.increase_at_nex == (20, 50, 80, 95)


PERTURBATION = load_config("encounters.yaml")["sampling"]["stat_perturbation"]


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"challenge_ratio_by_nex": {5: [1.5, 0.5]}}, r"0 < low <= high, got \[1.5, 0.5\]"),
        ({"challenge_ratio_by_nex": {5: [0, 0.5]}}, "0 < low <= high"),
        ({"challenge_ratio_by_nex": {}}, "challenge_ratio_by_nex must map NEX to a value"),
        ({"party_size_weights": {0: 1}}, "sizes >= 1"),
        ({"party_size_weights": {2: 0}}, "positive weights"),
        ({"party_size_weights": {}}, "got {}"),
        ({"item_limits_by_nex": {}}, "item_limits_by_nex must map NEX to a value per step"),
        ({"item_limits_by_nex": {5: {0: 1}}}, "categories 1-4 to counts >= 0, got {0: 1}"),
        ({"item_limits_by_nex": {5: {5: 1}}}, "categories 1-4"),
        ({"item_limits_by_nex": {5: {1: -1}}}, "counts >= 0"),
        ({"max_nex": 0}, "max_nex must be an int >= 1, got 0"),
        ({"max_threats": -1}, "max_threats"),
        ({"weapon_choice_top": 0}, "weapon_choice_top"),
        ({"nex_offset_probability": 1.5}, r"\[0, 1\], got 1.5"),
        ({"protection_probability": {"combatant": -0.1}}, "got -0.1"),
        ({"surprise_probability": {"both": 0.1}}, r"among \['party', 'threats'\], got \['both'\]"),
        ({"surprise_probability": {"party": 0.6, "threats": 0.6}}, "sum to at most 1"),
        (
            {
                "boundary_sampling": {
                    "max_abs_log_rounds_ratio": 0,
                    "outside_acceptance_probability": 0,
                }
            },
            "max_abs_log_rounds_ratio must be > 0",
        ),
        (
            {"stat_perturbation": PERTURBATION | {"defense_shift": -1}},
            "defense_shift must be an int >= 0",
        ),
        ({"stat_perturbation": PERTURBATION | {"damage_factor": [2, 1]}}, r"got \[2, 1\]"),
    ],
)
def test_invalid_sampling_settings_are_rejected(overrides: dict[str, Any], message: str) -> None:
    with pytest.raises(ValueError, match=message):
        parse_sampling_settings(sampling_section(**overrides), load_config("rules.yaml"))
