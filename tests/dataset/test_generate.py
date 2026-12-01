from dataclasses import replace
from functools import partial
from random import Random

import pytest

from ordem_tpk.dataset.generate import (
    MAX_BOUNDARY_ATTEMPTS,
    GenerationJob,
    accepts_balance,
    balance_log_ratio,
    build_encounter,
    draw_encounter,
    encounter_rows,
    encounter_seed,
    generate_rows,
    run_indexed,
    spec_features,
)
from ordem_tpk.dataset.sampling import EncounterSpec, sample_encounter
from ordem_tpk.dataset.schema import FEATURE_COLUMNS, LABEL_COLUMNS, METADATA_COLUMNS
from ordem_tpk.dataset.settings import BoundarySampling, StatPerturbation, TacticsSampling
from ordem_tpk.model.features import TACTICS_FEATURE_CAP
from ordem_tpk.rules.being import Status
from tests.tiny_catalog import tiny_catalog, tiny_settings


def job(base_seed: int = 11) -> GenerationJob:
    return GenerationJob(tiny_catalog(), tiny_settings(), base_seed)


def test_rows_carry_exactly_the_schema_columns() -> None:
    row = encounter_rows(job(), 1, 0)[0]
    assert list(row) == [*FEATURE_COLUMNS, *LABEL_COLUMNS, *METADATA_COLUMNS]


def test_row_metadata_matches_its_index_and_seed() -> None:
    row = encounter_rows(job(), 1, 5)[0]
    assert row["encounter_id"] == 5
    assert row["seed"] == encounter_seed(11, 5)
    assert row["tpk"] in {0, 1}
    assert row["any_agent_death"] >= row["tpk"]


def test_seeds_differ_by_base_and_index() -> None:
    seeds = {encounter_seed(base, index) for base in range(5) for index in range(50)}
    assert len(seeds) == 250
    assert all(0 <= seed < 2**64 for seed in seeds)


def test_row_is_reproducible_from_its_index() -> None:
    assert encounter_rows(job(), 1, 3)[0] == encounter_rows(job(), 1, 3)[0]
    assert encounter_rows(job(), 1, 3)[0] != encounter_rows(job(base_seed=12), 1, 3)[0]


def test_one_and_two_workers_give_identical_rows() -> None:
    inline = generate_rows(job(), 40, workers=1)
    pooled = generate_rows(job(), 40, workers=2)
    assert pooled == inline
    assert [row["encounter_id"] for row in inline] == list(range(40))


def test_default_workers_use_the_cpu_count() -> None:
    assert generate_rows(job(), 3) == generate_rows(job(), 3, workers=1)


def test_both_outcomes_appear() -> None:
    rows = generate_rows(job(), 200, workers=1)
    tpk_rate = sum(row["tpk"] for row in rows) / len(rows)
    assert 0.05 < tpk_rate < 0.95


def test_zero_encounters_give_no_rows() -> None:
    assert generate_rows(job(), 0, workers=1) == []


def test_repeated_simulations_share_the_encounter_and_vary_the_outcome() -> None:
    rows = encounter_rows(job(), 30, 4)
    features = {tuple(row[column] for column in FEATURE_COLUMNS) for row in rows}
    assert len(rows) == 30
    assert len(features) == 1
    assert {(row["encounter_id"], row["seed"]) for row in rows} == {(4, encounter_seed(11, 4))}
    assert len({row["rounds"] for row in rows}) > 1


def test_first_of_several_simulations_is_the_single_combat_row() -> None:
    assert encounter_rows(job(), 3, 2)[0] == encounter_rows(job(), 1, 2)[0]


def test_dataset_holds_simulations_rows_per_encounter() -> None:
    rows = generate_rows(job(), 5, simulations=4, workers=1)
    assert [row["encounter_id"] for row in rows] == [index for index in range(5) for _ in range(4)]


def test_training_set_needs_at_least_one_simulation() -> None:
    with pytest.raises(ValueError, match="got 0"):
        generate_rows(job(), 5, simulations=0, workers=1)


def test_negative_count_is_rejected() -> None:
    with pytest.raises(ValueError, match="got -1"):
        run_indexed(partial(encounter_rows, job(), 1), -1, workers=1)


def test_repeated_threats_get_numbered_copies() -> None:
    spec = EncounterSpec((), ("zombie", "caiman", "zombie"))
    _, threats = build_encounter(tiny_catalog(), spec)
    assert [being.name for _, being in threats] == ["zombie#1", "caiman#1", "zombie#2"]


def test_built_beings_are_fresh() -> None:
    spec = sample_encounter(Random(4), tiny_catalog(), tiny_settings())
    party, threats = build_encounter(tiny_catalog(), spec)
    beings = [being for _, being in [*party, *threats]]
    assert all(b.status is Status.ACTIVE and b.hit_points == b.max_hit_points for b in beings)


def rounds(threats_drop_party: float, party_drops_threats: float) -> dict[str, float]:
    return {
        "rounds_for_threats_to_drop_party": threats_drop_party,
        "rounds_for_party_to_drop_threats": party_drops_threats,
    }


def test_balance_is_positive_when_the_party_drops_the_threats_first() -> None:
    assert balance_log_ratio(rounds(8.0, 2.0)) > 0 > balance_log_ratio(rounds(2.0, 8.0))


def test_boundary_keeps_the_band_and_samples_the_tails() -> None:
    never = BoundarySampling(1.5, 0.0)
    always = BoundarySampling(1.5, 1.0)
    assert accepts_balance(Random(1), rounds(9.0, 2.0), None)
    assert accepts_balance(Random(1), rounds(4.0, 2.0), never)
    assert not accepts_balance(Random(1), rounds(50.0, 2.0), never)
    assert accepts_balance(Random(1), rounds(50.0, 2.0), always)


def test_boundary_sampling_redraws_until_inside_the_band() -> None:
    settings = tiny_settings(boundary=BoundarySampling(0.5, 0.0))
    drawn = [
        draw_encounter(Random(seed), GenerationJob(tiny_catalog(), settings, 0))
        for seed in range(30)
    ]
    assert all(abs(balance_log_ratio(encounter.features)) <= 0.5 for encounter in drawn)


def test_boundary_sampling_gives_up_after_bounded_draws() -> None:
    settings = tiny_settings(boundary=BoundarySampling(1e-9, 0.0))
    with pytest.raises(ValueError, match=f"no encounter in {MAX_BOUNDARY_ATTEMPTS} draws"):
        draw_encounter(Random(1), GenerationJob(tiny_catalog(), settings, 0))


def test_training_rows_use_the_varied_stat_blocks() -> None:
    always = StatPerturbation(1.0, (1.6, 1.6), 0, 0, (1.0, 1.0), 0)
    varied = GenerationJob(tiny_catalog(), tiny_settings(perturbation=always), 11)
    printed_hp = encounter_rows(job(), 1, 0)[0]["threat_hit_points_total"]
    assert encounter_rows(varied, 1, 0)[0]["threat_hit_points_total"] > printed_hp


def test_rows_record_each_side_tactics_with_optimal_at_the_cap() -> None:
    settings = tiny_settings(tactics=TacticsSampling((1.0, 20.0), 0.5))
    rows = generate_rows(GenerationJob(tiny_catalog(), settings, 4), 30, workers=1)
    levels = {row["party_tactics"] for row in rows} | {row["gm_tactics"] for row in rows}
    assert TACTICS_FEATURE_CAP in levels
    assert all(1.0 <= level <= 20.0 for level in levels - {TACTICS_FEATURE_CAP})
    spec = EncounterSpec(sample_encounter(Random(1), tiny_catalog(), settings).party, ("zombie",))
    assert spec_features(tiny_catalog(), spec)["gm_tactics"] == TACTICS_FEATURE_CAP
    merciful = spec_features(tiny_catalog(), replace(spec, gm_mercy=0.4))
    assert merciful["gm_mercy"] == 0.4
