import pandas as pd
import pytest

from ordem_tpk.model.splitting import (
    RowIndex,
    encounter_groups,
    grouped_folds,
    split_by_encounter,
)
from tests.model.synthetic import synthetic_dataset

DATASET = synthetic_dataset(n_encounters=100, combats_per_encounter=4, seed=3)


def one_combat_per_encounter_with_repeats() -> pd.DataFrame:
    """Like the real dataset: one row per ``encounter_id``, some feature vectors drawn twice."""
    unique = synthetic_dataset(n_encounters=90, combats_per_encounter=1, seed=4)
    repeats = unique.head(30).assign(encounter_id=range(90, 120))
    return pd.concat([unique, repeats], ignore_index=True).sample(frac=1.0, random_state=0)


REPEATED = one_combat_per_encounter_with_repeats()


def encounters_at(frame: pd.DataFrame, rows: RowIndex) -> set[int]:
    return set(encounter_groups(frame).iloc[rows])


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


def test_repeated_feature_vectors_stay_on_one_side_despite_distinct_ids() -> None:
    split = split_by_encounter(REPEATED, label="tpk", test_fraction=0.25, seed=0)
    assert encounters_at(REPEATED, split.train).isdisjoint(encounters_at(REPEATED, split.test))
    for train, held_out in grouped_folds(REPEATED, label="tpk", n_folds=3, seed=0):
        assert encounters_at(REPEATED, train).isdisjoint(encounters_at(REPEATED, held_out))


def test_groups_ignore_ids_and_labels_but_not_features() -> None:
    first, copy = REPEATED.loc[[0]], REPEATED.loc[[0]].assign(encounter_id=-1, tpk=1)
    changed = first.assign(nex_min=first["nex_min"] + 1.0)
    keys = encounter_groups(pd.concat([first, copy, changed])).tolist()
    assert keys[0] == keys[1] != keys[2]


def test_rejects_frame_without_a_feature_column() -> None:
    with pytest.raises(ValueError, match="nex_min"):
        grouped_folds(DATASET.drop(columns="nex_min"), label="tpk", n_folds=3, seed=0)
