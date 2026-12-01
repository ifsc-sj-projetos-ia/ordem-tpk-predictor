from collections.abc import Callable

import numpy as np
import pandas as pd
import pytest
from sklearn.metrics import roc_auc_score

from ordem_tpk.dataset.schema import (
    ANY_DEATH_RISK_DIRECTION,
    FEATURE_COLUMNS,
    TPK_RISK_DIRECTION,
)
from ordem_tpk.model.columns import feature_matrix
from ordem_tpk.model.estimators import (
    MainModel,
    MainModelSearch,
    ProbabilisticClassifier,
    build_boosting,
    build_logistic,
    build_random_forest,
    build_rulebook_baseline,
    fit_main_model,
    fit_with_combats,
    monotonic_constraints,
    positive_probability,
)
from ordem_tpk.model.splitting import grouped_folds
from tests.model.synthetic import synthetic_dataset

TRAIN = synthetic_dataset(n_encounters=150, combats_per_encounter=3, seed=11)
TEST = synthetic_dataset(n_encounters=60, combats_per_encounter=3, seed=12)
LEARNING_RATES = [0.05, 0.2]


def held_out_auc(model: ProbabilisticClassifier) -> float:
    model.fit(feature_matrix(TRAIN), TRAIN["tpk"])
    return float(roc_auc_score(TEST["tpk"], positive_probability(model, feature_matrix(TEST))))


@pytest.mark.parametrize(
    "model",
    [
        build_rulebook_baseline(),
        build_logistic(),
        build_random_forest(n_trees=30, seed=0, n_jobs=None),
        build_boosting(seed=0, risk_direction=TPK_RISK_DIRECTION),
    ],
    ids=["rulebook", "logistic", "forest", "boosting"],
)
def test_every_candidate_recovers_the_planted_risk(model: ProbabilisticClassifier) -> None:
    assert held_out_auc(model) > 0.7


def test_rulebook_baseline_ignores_everything_but_the_ratio() -> None:
    model = build_rulebook_baseline()
    model.fit(feature_matrix(TRAIN), TRAIN["tpk"])
    altered = feature_matrix(TEST).assign(party_size=99, threat_count=0)
    assert np.allclose(
        positive_probability(model, feature_matrix(TEST)), positive_probability(model, altered)
    )


def test_feature_matrix_puts_columns_in_contract_order() -> None:
    reversed_frame = TRAIN[list(reversed(TRAIN.columns))]
    assert list(feature_matrix(reversed_frame).columns) == list(FEATURE_COLUMNS)


def test_feature_matrix_names_missing_columns() -> None:
    with pytest.raises(ValueError, match="nex_min"):
        feature_matrix(TRAIN.drop(columns="nex_min"))


def test_constraints_follow_risk_direction() -> None:
    constraints = dict(zip(FEATURE_COLUMNS, monotonic_constraints(TPK_RISK_DIRECTION), strict=True))
    assert constraints["challenge_to_nex_ratio"] == 1
    assert constraints["party_hit_points_total"] == -1
    assert constraints["party_size"] == 0  # left free: the data flips its sign


def test_death_boosting_leaves_party_size_free() -> None:
    booster = build_boosting(seed=0, risk_direction=ANY_DEATH_RISK_DIRECTION)
    constraints = dict(zip(FEATURE_COLUMNS, booster.monotonic_cst, strict=True))
    assert (constraints["challenge_to_nex_ratio"], constraints["party_size"]) == (1, 0)


def test_boosting_never_stops_early_on_an_ungrouped_holdout() -> None:
    # "auto" would switch early stopping on above 10,000 rows with a random holdout.
    assert build_boosting(seed=0, risk_direction=TPK_RISK_DIRECTION).early_stopping is False


def ratio_sweep(base: pd.DataFrame) -> pd.DataFrame:
    sweep = pd.concat([base.iloc[[0]]] * 20, ignore_index=True)
    sweep["challenge_to_nex_ratio"] = np.linspace(0.2, 2.0, 20)
    return feature_matrix(sweep)


@pytest.fixture(scope="module")
def main_model() -> MainModel:
    folds = grouped_folds(TRAIN, label="tpk", n_folds=3, seed=0)
    search = MainModelSearch(
        grid={"learning_rate": LEARNING_RATES, "max_iter": [40]},
        risk_direction=TPK_RISK_DIRECTION,
        seed=0,
    )
    return fit_main_model(feature_matrix(TRAIN), TRAIN["tpk"], folds, search)


def test_main_model_picks_params_from_the_grid(main_model: MainModel) -> None:
    assert main_model.best_params["learning_rate"] in LEARNING_RATES


def test_main_model_keeps_every_grid_point_best_first(main_model: MainModel) -> None:
    losses = [point.mean_log_loss for point in main_model.grid]
    assert len(losses) == len(LEARNING_RATES)
    assert losses == sorted(losses)
    assert main_model.grid[0].params == main_model.best_params


def test_shipped_probabilities_come_from_the_explained_booster(main_model: MainModel) -> None:
    assert main_model.calibrated is main_model.booster


def test_main_model_never_lowers_risk_as_the_ratio_grows(main_model: MainModel) -> None:
    for estimator in (main_model.calibrated, main_model.booster):
        risk = positive_probability(estimator, ratio_sweep(TEST))
        assert np.all(np.diff(risk) >= -1e-12)


def test_main_model_beats_chance_on_new_encounters(main_model: MainModel) -> None:
    risk = positive_probability(main_model.calibrated, feature_matrix(TEST))
    assert roc_auc_score(TEST["tpk"], risk) > 0.7


def flipped_copies(frame: pd.DataFrame) -> pd.DataFrame:
    """``frame`` plus each row again with its label flipped, the copies near weightless."""
    flipped = frame.assign(tpk=1 - frame["tpk"], combats=1e-6)
    return pd.concat([frame.assign(combats=1.0), flipped], ignore_index=True)


def test_cross_validation_scores_each_row_by_its_combats() -> None:
    # Unweighted, the flipped copies would drag every fold's log loss to about log 2.
    noisy = flipped_copies(TRAIN)
    folds = grouped_folds(noisy, label="tpk", n_folds=3, seed=0)
    search = MainModelSearch({"max_iter": [40]}, TPK_RISK_DIRECTION, seed=0)
    features, labels = feature_matrix(noisy), noisy["tpk"]
    weighted = fit_main_model(features, labels, folds, search, noisy["combats"])
    unweighted = fit_main_model(features, labels, folds, search)
    assert weighted.grid[0].mean_log_loss < 0.8 * unweighted.grid[0].mean_log_loss


@pytest.mark.parametrize(
    "build",
    [build_logistic, lambda: build_random_forest(n_trees=30, seed=0, n_jobs=None)],
    ids=["pipeline", "forest"],
)
def test_candidates_fit_by_combats(build: Callable[[], ProbabilisticClassifier]) -> None:
    # Unweighted, the flipped copies pull every probability toward one half.
    noisy = flipped_copies(TRAIN)
    weighted, unweighted = build(), build()
    fit_with_combats(weighted, feature_matrix(noisy), noisy["tpk"], noisy["combats"])
    unweighted.fit(feature_matrix(noisy), noisy["tpk"])

    def distance_from_half(model: ProbabilisticClassifier) -> float:
        return float(np.abs(positive_probability(model, feature_matrix(TEST)) - 0.5).mean())

    assert distance_from_half(weighted) > 2 * distance_from_half(unweighted)
