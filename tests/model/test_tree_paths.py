import math

import numpy as np
import pytest

from ordem_tpk.model.columns import feature_matrix
from ordem_tpk.model.predictor import TpkPredictor
from ordem_tpk.model.tree_paths import DEFAULT_PATH_TREES, sampled_tree_paths, tree_path
from tests.model.synthetic import synthetic_encounter_features

ENCOUNTERS = synthetic_encounter_features(6, seed=43)


def test_leaves_on_the_way_add_up_to_the_booster_log_odds(small_predictor: TpkPredictor) -> None:
    booster = small_predictor.tpk.booster
    row = feature_matrix(ENCOUNTERS.iloc[[2]])
    leaves = sum(tree_path(booster, row, tree).leaf_value for tree in range(1, booster.n_iter_ + 1))
    (log_odds,) = booster.decision_function(row)
    assert booster._baseline_prediction[0, 0] + leaves == pytest.approx(log_odds, abs=1e-9)


def test_each_step_follows_the_encounter_value(small_predictor: TpkPredictor) -> None:
    row = feature_matrix(ENCOUNTERS.iloc[[0]])
    for step in tree_path(small_predictor.tpk.booster, row, 1).steps:
        assert (row[step.feature].iloc[0] <= step.threshold) == step.went_left


def test_missing_value_takes_the_side_the_tree_learned(small_predictor: TpkPredictor) -> None:
    booster = small_predictor.tpk.booster
    row = feature_matrix(ENCOUNTERS.iloc[[1]]).astype(float)
    root = booster._predictors[0][0].nodes[0]
    row.iloc[0, root["feature_idx"]] = math.nan
    first = tree_path(booster, row, 1).steps[0]
    assert first.went_left == bool(root["missing_go_to_left"])
    assert np.isnan(row[first.feature].iloc[0])


def test_samples_the_first_middle_and_last_tree(small_predictor: TpkPredictor) -> None:
    paths = small_predictor.tpk_tree_paths(dict(ENCOUNTERS.iloc[3]))
    trees = [path.tree for path in paths]
    assert trees[0] == 1
    assert trees[-1] == small_predictor.tpk.booster.n_iter_
    assert len(trees) == DEFAULT_PATH_TREES
    assert paths == sampled_tree_paths(
        small_predictor.tpk.booster, feature_matrix(ENCOUNTERS.iloc[[3]])
    )
