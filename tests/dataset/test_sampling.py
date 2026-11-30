from collections import Counter
from dataclasses import replace
from random import Random

import pytest

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.sampling import (
    MAX_ENCOUNTER_ATTEMPTS,
    EncounterSpec,
    sample_approximated_encounter,
    sample_encounter,
    sample_party_nex,
    sample_surprise,
    sample_tactics,
    sample_threat_ids,
)
from ordem_tpk.dataset.settings import TacticsSampling
from ordem_tpk.rules.being import Side
from ordem_tpk.rules.policy import OPTIMAL
from tests.tiny_catalog import NEX_LEVELS, tiny_catalog, tiny_settings

SEEDS = range(300)
CHALLENGE = {"zombie": 20, "caiman": 40}


def encounters() -> list[EncounterSpec]:
    catalog, settings = tiny_catalog(), tiny_settings()
    return [sample_encounter(Random(seed), catalog, settings) for seed in SEEDS]


def test_same_seed_same_encounter() -> None:
    catalog, settings = tiny_catalog(), tiny_settings()
    first = sample_encounter(Random(9), catalog, settings)
    assert sample_encounter(Random(9), catalog, settings) == first


def test_party_sizes_come_from_the_weights() -> None:
    sizes = {len(encounter.party) for encounter in encounters()}
    assert sizes == {1, 2, 3, 4}


def test_party_shares_a_nex_within_one_level() -> None:
    for encounter in encounters():
        indices = [NEX_LEVELS.index(build.nex) for build in encounter.party]
        assert max(indices) - min(indices) <= 2
        assert max(build.nex for build in encounter.party) <= 50


def test_agents_get_distinct_names() -> None:
    for encounter in encounters():
        names = [build.name for build in encounter.party]
        assert len(set(names)) == len(names)


def test_threats_are_sampleable_and_bounded() -> None:
    for encounter in encounters():
        assert 1 <= len(encounter.threat_ids) <= 12
        assert set(encounter.threat_ids) <= set(CHALLENGE)


def test_realised_ratios_span_easy_to_deadly() -> None:
    ratios = [
        sum(CHALLENGE[tid] for tid in e.threat_ids) / sum(b.nex for b in e.party)
        for e in encounters()
    ]
    assert min(ratios) < 0.5
    assert max(ratios) > 1.5


def test_high_nex_parties_draw_from_their_own_ratio_range() -> None:
    steps = ((5, (2.0, 2.0)), (30, (0.5, 0.5)))
    settings = tiny_settings(challenge_ratio_by_nex=steps, nex_offset_probability=0.0)
    for seed in SEEDS:
        encounter = sample_encounter(Random(seed), tiny_catalog(), settings)
        nex_sum = sum(build.nex for build in encounter.party)
        ceiling = 0.5 if nex_sum / len(encounter.party) >= 30 else 2.0
        assert sum(CHALLENGE[tid] for tid in encounter.threat_ids) <= ceiling * nex_sum


def test_threats_fill_the_budget_without_exceeding_it() -> None:
    for seed in SEEDS:
        chosen = sample_threat_ids(Random(seed), tiny_catalog(), budget=130.0, max_threats=12)
        total = sum(CHALLENGE[tid] for tid in chosen)
        assert 130 - 20 < total <= 130  # stops only once even the zombie no longer fits


def test_budget_below_every_threat_is_rejected() -> None:
    with pytest.raises(ValueError, match="lowest threat VD 20, got 3.0"):
        sample_threat_ids(Random(1), tiny_catalog(), budget=3.0, max_threats=12)


def test_realised_ratio_never_exceeds_the_drawn_range() -> None:
    # Regression: a budget below the lowest VD used to force a VD-20 threat on a NEX 5 agent,
    # a realised ratio of 4 from a drawn ratio as low as 0.25.
    for encounter in encounters():
        challenge = sum(CHALLENGE[tid] for tid in encounter.threat_ids)
        assert challenge <= 2.25 * sum(build.nex for build in encounter.party)


def test_low_budgets_are_redrawn_not_forced() -> None:
    settings = tiny_settings(max_nex=5, party_size_weights={1: 1.0, 4: 1.0})
    for seed in SEEDS:
        encounter = sample_encounter(Random(seed), tiny_catalog(), settings)
        assert len(encounter.party) == 4  # one NEX 5 agent never affords a VD 20 zombie


def test_unreachable_budget_raises_after_bounded_attempts() -> None:
    settings = tiny_settings(max_nex=5, party_size_weights={1: 1.0})
    with pytest.raises(ValueError, match=f"lowest threat VD 20 in {MAX_ENCOUNTER_ATTEMPTS}"):
        sample_encounter(Random(1), tiny_catalog(), settings)


def test_threat_count_is_capped() -> None:
    chosen = sample_threat_ids(Random(1), tiny_catalog(), budget=10_000.0, max_threats=3)
    assert len(chosen) == 3


def test_catalog_without_sampleable_threats_is_rejected() -> None:
    catalog = replace(tiny_catalog(), excluded_threats=frozenset({"zombie", "caiman", "ghost"}))
    with pytest.raises(ValueError, match="no sampleable threats"):
        sample_threat_ids(Random(1), catalog, budget=50.0, max_threats=3)


def test_offset_nex_stays_inside_allowed_levels() -> None:
    settings = tiny_settings(max_nex=5, nex_offset_probability=1.0)
    for seed in SEEDS:
        assert sample_party_nex(Random(seed), NEX_LEVELS, settings, 4) == [5, 5, 5, 5]


def test_offsets_happen_with_their_probability() -> None:
    settings = tiny_settings(nex_offset_probability=1.0)
    levels = [sample_party_nex(Random(seed), NEX_LEVELS, settings, 4) for seed in SEEDS]
    assert any(len(set(party)) > 1 for party in levels)


def test_max_nex_below_every_level_is_rejected() -> None:
    with pytest.raises(ValueError, match="max_nex 1"):
        sample_party_nex(Random(1), NEX_LEVELS, tiny_settings(max_nex=1), 2)


def test_surprise_is_drawn_with_its_probability() -> None:
    settings = tiny_settings(surprise_probability={Side.PARTY: 0.2, Side.THREATS: 0.3})
    draws = Counter(sample_surprise(Random(seed), settings) for seed in range(2000))
    assert 0.15 < draws[Side.PARTY] / 2000 < 0.25
    assert 0.25 < draws[Side.THREATS] / 2000 < 0.35


def test_sampled_encounters_carry_a_surprise() -> None:
    settings = tiny_settings(surprise_probability={Side.THREATS: 1.0})
    assert sample_encounter(Random(3), tiny_catalog(), settings).surprise is Side.THREATS


def approximated_catalog() -> Catalog:
    return replace(tiny_catalog(), approximated_threats={"caiman": "reason"})


def test_approximated_encounters_lead_with_an_approximated_threat() -> None:
    catalog, settings = approximated_catalog(), tiny_settings()
    specs = [sample_approximated_encounter(Random(seed), catalog, settings) for seed in SEEDS]
    assert all(spec.threat_ids[0] == "caiman" and spec.party for spec in specs)
    assert any(len(spec.threat_ids) > 1 for spec in specs)
    assert all(len(spec.threat_ids) <= settings.max_threats for spec in specs)


def test_approximated_encounter_with_room_for_one_threat_has_only_the_anchor() -> None:
    settings = tiny_settings(max_threats=1, challenge_ratio_by_nex=((5, (3.0, 3.0)),))
    spec = sample_approximated_encounter(Random(1), approximated_catalog(), settings)
    assert spec.threat_ids == ("caiman",)


def test_approximated_encounter_needs_an_approximated_threat() -> None:
    with pytest.raises(ValueError, match="no approximated_threats"):
        sample_approximated_encounter(Random(1), tiny_catalog(), tiny_settings())


def test_tactics_are_optimal_without_settings_and_drawn_log_uniform_with_them() -> None:
    assert {spec.party_tactics for spec in encounters()} == {OPTIMAL}
    settings = tiny_settings(tactics=TacticsSampling((1.0, 20.0), 0.1))
    draws = [sample_tactics(Random(seed), settings)[:2] for seed in range(2000)]
    optimal = [pair for pair in draws if pair == (OPTIMAL, OPTIMAL)]
    finite = [value for pair in draws if pair not in optimal for value in pair]
    assert 150 < len(optimal) < 250
    assert all(1.0 <= value <= 20.0 for value in finite)
    # Log-uniform: half the draws below the geometric middle, sqrt(20) ~ 4.5.
    assert 0.45 < sum(value < 20**0.5 for value in finite) / len(finite) < 0.55
    spec = sample_encounter(Random(3), tiny_catalog(), settings)
    assert spec.party == sample_encounter(Random(3), tiny_catalog(), tiny_settings()).party


def test_gm_style_draws_random_gms_and_mostly_moderate_mercy() -> None:
    assert sample_tactics(Random(1), tiny_settings(tactics=TacticsSampling((1, 20), 0)))[2] == 0
    settings = tiny_settings(tactics=TacticsSampling((1.0, 20.0), 0.1, 0.1, (2.0, 2.0)))
    draws = [sample_tactics(Random(seed), settings) for seed in range(2000)]
    finite = [draw for draw in draws if draw[1] != OPTIMAL]
    random_gm = [draw for draw in finite if draw[1] == 0.0]
    assert all(draw[2] == 0.0 for draw in random_gm)
    assert 140 < len(random_gm) < 220
    mercy = [draw[2] for draw in finite if draw[1] > 0]
    assert all(0 < value < 1 for value in mercy)
    # Beta(2, 2): about 69% of the tables between 0.25 and 0.75.
    assert 0.63 < sum(0.25 < value < 0.75 for value in mercy) / len(mercy) < 0.75
    assert all(draw[2] == 0.0 for draw in draws if draw[1] == OPTIMAL)
