import pytest

from ordem_tpk.dataset.generate import (
    GenerationJob,
    encounter_rows,
    generate_reference_rows,
    reference_row,
)
from ordem_tpk.dataset.schema import (
    FEATURE_COLUMNS,
    REFERENCE_LABEL_COLUMNS,
    REFERENCE_METADATA_COLUMNS,
)
from ordem_tpk.dataset.settings import StatPerturbation
from tests.tiny_catalog import tiny_catalog, tiny_settings


def job(base_seed: int = 21) -> GenerationJob:
    return GenerationJob(tiny_catalog(), tiny_settings(), base_seed)


def test_reference_rows_carry_exactly_the_reference_columns() -> None:
    row = reference_row(job(), 10, 0)
    assert list(row) == [*FEATURE_COLUMNS, *REFERENCE_LABEL_COLUMNS, *REFERENCE_METADATA_COLUMNS]
    assert row["simulations"] == 10


def test_reference_features_match_the_training_row_of_the_same_encounter() -> None:
    # Same (base_seed, index) samples the same encounter in both sets.
    reference = reference_row(job(), 5, 2)
    training = encounter_rows(job(), 1, 2)[0]
    assert {c: reference[c] for c in FEATURE_COLUMNS} == {c: training[c] for c in FEATURE_COLUMNS}


def test_monte_carlo_rates_are_probabilities_with_deaths_above_tpk() -> None:
    for row in generate_reference_rows(job(), 20, 30, workers=1):
        assert 0 <= row["p_tpk_mc"] <= row["p_any_death_mc"] <= 1


def test_simulations_vary_between_runs() -> None:
    rates = {row["p_tpk_mc"] for row in generate_reference_rows(job(), 30, 40, workers=1)}
    assert rates - {0.0, 1.0}


def test_reference_set_is_identical_for_any_worker_count() -> None:
    inline = generate_reference_rows(job(), 6, 10, workers=1)
    assert generate_reference_rows(job(), 6, 10, workers=2) == inline


def test_reference_needs_at_least_one_simulation() -> None:
    with pytest.raises(ValueError, match="got 0"):
        generate_reference_rows(job(), 3, 0, workers=1)


def test_reference_keeps_the_printed_stat_blocks() -> None:
    always = StatPerturbation(1.0, (0.6, 1.6), 3, 3, (0.7, 1.5), 1)
    varied = GenerationJob(tiny_catalog(), tiny_settings(perturbation=always), 21)
    assert generate_reference_rows(varied, 4, 5, workers=1) == generate_reference_rows(
        job(), 4, 5, workers=1
    )
