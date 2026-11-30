import pandas as pd
import pytest

from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.experiments.feature_sets import (
    ABLATION_FEATURE_SETS,
    MECHANICS,
    ROUNDS_TO_DROP,
    mask_features,
)


def full_frame() -> pd.DataFrame:
    frame = pd.DataFrame({column: [1, 2, 3] for column in FEATURE_COLUMNS})
    frame["tpk"] = [0, 1, 0]
    return frame


def test_every_feature_set_names_contract_columns() -> None:
    for kept in ABLATION_FEATURE_SETS.values():
        assert set(kept) <= set(FEATURE_COLUMNS)


def test_without_rounds_drops_exactly_the_two_engineered_rounds() -> None:
    kept = ABLATION_FEATURE_SETS["without_rounds_to_drop"]
    assert set(FEATURE_COLUMNS) - set(kept) == set(ROUNDS_TO_DROP)


def test_without_mechanics_drops_exactly_the_mechanics_features() -> None:
    kept = ABLATION_FEATURE_SETS["without_mechanics"]
    assert set(FEATURE_COLUMNS) - set(kept) == set(MECHANICS)


def test_raw_stats_exclude_every_cross_side_feature() -> None:
    kept = ABLATION_FEATURE_SETS["only_raw_party_threat_stats"]
    assert "challenge_to_nex_ratio" not in kept
    assert not any(column.endswith("_per_round") for column in kept)


def test_mask_keeps_chosen_features_and_flattens_the_rest() -> None:
    masked = mask_features(full_frame(), ["party_size"])
    assert masked["party_size"].tolist() == [1, 2, 3]
    assert masked["nex_mean"].tolist() == [0.0, 0.0, 0.0]


def test_mask_leaves_labels_and_original_untouched() -> None:
    frame = full_frame()
    masked = mask_features(frame, [])
    assert masked["tpk"].tolist() == [0, 1, 0]
    assert frame["nex_mean"].tolist() == [1, 2, 3]


def test_mask_rejects_unknown_feature_names() -> None:
    with pytest.raises(ValueError, match="hit_dice"):
        mask_features(full_frame(), ["hit_dice"])
