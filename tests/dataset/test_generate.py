from functools import partial
from random import Random

import pytest

from ordem_tpk.dataset.generate import (
    GenerationJob,
    build_encounter,
    encounter_row,
    encounter_seed,
    generate_rows,
    run_indexed,
)
from ordem_tpk.dataset.sampling import EncounterSpec, sample_encounter
from ordem_tpk.dataset.schema import FEATURE_COLUMNS, LABEL_COLUMNS, METADATA_COLUMNS
from ordem_tpk.rules.being import Status
from tests.tiny_catalog import tiny_catalog, tiny_settings


def job(base_seed: int = 11) -> GenerationJob:
    return GenerationJob(tiny_catalog(), tiny_settings(), base_seed)


def test_rows_carry_exactly_the_schema_columns() -> None:
    row = encounter_row(job(), 0)
    assert list(row) == [*FEATURE_COLUMNS, *LABEL_COLUMNS, *METADATA_COLUMNS]


def test_row_metadata_matches_its_index_and_seed() -> None:
    row = encounter_row(job(), 5)
    assert row["encounter_id"] == 5
    assert row["seed"] == encounter_seed(11, 5)
    assert row["tpk"] in {0, 1}
    assert row["any_agent_death"] >= row["tpk"]


def test_seeds_differ_by_base_and_index() -> None:
    seeds = {encounter_seed(base, index) for base in range(5) for index in range(50)}
    assert len(seeds) == 250
    assert all(0 <= seed < 2**64 for seed in seeds)


def test_row_is_reproducible_from_its_index() -> None:
    assert encounter_row(job(), 3) == encounter_row(job(), 3)
    assert encounter_row(job(), 3) != encounter_row(job(base_seed=12), 3)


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


def test_negative_count_is_rejected() -> None:
    with pytest.raises(ValueError, match="got -1"):
        run_indexed(partial(encounter_row, job()), -1, workers=1)


def test_repeated_threats_get_numbered_copies() -> None:
    spec = EncounterSpec((), ("zombie", "caiman", "zombie"))
    _, threats = build_encounter(tiny_catalog(), spec)
    assert [being.name for _, being in threats] == ["zombie#1", "caiman#1", "zombie#2"]


def test_built_beings_are_fresh() -> None:
    spec = sample_encounter(Random(4), tiny_catalog(), tiny_settings())
    party, threats = build_encounter(tiny_catalog(), spec)
    beings = [being for _, being in [*party, *threats]]
    assert all(b.status is Status.ACTIVE and b.hit_points == b.max_hit_points for b in beings)
