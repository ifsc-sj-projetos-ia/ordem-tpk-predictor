import pandas as pd
import pytest

from ordem_tpk.model.splitting import RowIndex, grouped_folds, split_by_encounter
from tests.model.synthetic import synthetic_dataset

DATASET = synthetic_dataset(n_encounters=100, combats_per_encounter=4, seed=3)


def encounters_at(frame: pd.DataFrame, rows: RowIndex) -> set[int]:
    return set(frame["encounter_id"].iloc[rows])


def test_no_encounter_lands_on_both_sides() -> None:
    split = split_by_encounter(DATASET, label="tpk", test_fraction=0.2, seed=0)
    assert encounters_at(DATASET, split.train).isdisjoint(encounters_at(DATASET, split.test))


def test_split_covers_every_row_once() -> None:
    split = split_by_encounter(DATASET, label="tpk", test_fraction=0.25, seed=0)
    assert sorted([*split.train, *split.test]) == list(range(len(DATASET)))


def test_test_side_holds_about_the_requested_fraction() -> None:
    split = split_by_encounter(DATASET, label="tpk", test_fraction=0.2, seed=0)
    assert len(split.test) / len(DATASET) == pytest.approx(0.2, abs=0.05)


def test_split_is_repeatable_for_a_seed() -> None:
    first = split_by_encounter(DATASET, label="tpk", test_fraction=0.2, seed=7)
    second = split_by_encounter(DATASET, label="tpk", test_fraction=0.2, seed=7)
    assert list(first.test) == list(second.test)


def test_stratification_keeps_label_rate_close_on_both_sides() -> None:
    split = split_by_encounter(DATASET, label="tpk", test_fraction=0.2, seed=0)
    rates = [DATASET["tpk"].iloc[rows].mean() for rows in (split.train, split.test)]
    assert rates[0] == pytest.approx(rates[1], abs=0.1)


def test_folds_keep_encounters_whole() -> None:
    for train, held_out in grouped_folds(DATASET, label="tpk", n_folds=3, seed=0):
        assert encounters_at(DATASET, train).isdisjoint(encounters_at(DATASET, held_out))


@pytest.mark.parametrize("fraction", [0.0, 0.6])
def test_rejects_test_fraction_outside_range(fraction: float) -> None:
    with pytest.raises(ValueError, match="test_fraction"):
        split_by_encounter(DATASET, label="tpk", test_fraction=fraction, seed=0)


def test_rejects_frame_without_encounter_id() -> None:
    with pytest.raises(ValueError, match="encounter_id"):
        grouped_folds(DATASET.drop(columns="encounter_id"), label="tpk", n_folds=3, seed=0)
