import math
from dataclasses import replace
from pathlib import Path

import numpy as np
import numpy.typing as npt
import pandas as pd
import pytest

from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.model.artifact_files import dump_object
from ordem_tpk.model.columns import feature_matrix
from ordem_tpk.model.estimators import MainModel
from ordem_tpk.model.predictor import PROBABILITY_BOUNDS, TpkPredictor
from tests.model.synthetic import synthetic_encounter_features

ENCOUNTERS = synthetic_encounter_features(40, seed=41)


def features_of(row: int) -> dict[str, float]:
    return {column: float(ENCOUNTERS[column].iloc[row]) for column in FEATURE_COLUMNS}


def test_prediction_gives_probabilities(small_predictor: TpkPredictor) -> None:
    prediction = small_predictor.predict(features_of(0))
    assert 0.0 <= prediction.p_tpk <= 1.0
    assert 0.0 <= prediction.p_any_death <= 1.0


def test_prediction_names_top_factors(small_predictor: TpkPredictor) -> None:
    factors = small_predictor.predict(features_of(1)).top_factors
    assert len(factors) == small_predictor.top_k
    assert {name for name, _ in factors} <= set(FEATURE_COLUMNS)


def test_prediction_ranks_every_feature_contribution(small_predictor: TpkPredictor) -> None:
    prediction = small_predictor.predict(features_of(1))
    names = [name for name, _ in prediction.contributions]
    assert sorted(names) == sorted(FEATURE_COLUMNS)
    magnitudes = [abs(value) for _, value in prediction.contributions]
    assert magnitudes == sorted(magnitudes, reverse=True)
    assert prediction.top_factors == prediction.contributions[: small_predictor.top_k]


def test_waterfall_adds_up_to_the_booster_log_odds(small_predictor: TpkPredictor) -> None:
    prediction = small_predictor.predict(features_of(2))
    shap_sum = sum(value for _, value in prediction.contributions)
    row = feature_matrix(ENCOUNTERS.iloc[[2]])
    (raw_log_odds,) = small_predictor.tpk.booster.decision_function(row)
    assert prediction.base_log_odds + shap_sum == pytest.approx(raw_log_odds, abs=1e-6)
    ((_, raw_p),) = small_predictor.tpk.booster.predict_proba(row)
    assert prediction.raw_p_tpk == pytest.approx(raw_p, abs=1e-9)


def test_batch_scores_match_single_predictions(small_predictor: TpkPredictor) -> None:
    rows = [features_of(row) for row in range(4)]
    batch = small_predictor.predict_many(rows)
    singles = [small_predictor.predict(row) for row in rows]
    expected = [value for one in singles for value in (one.p_tpk, one.p_any_death)]
    assert [value for pair in batch for value in pair] == pytest.approx(expected)


def test_harder_encounter_scores_higher_risk(small_predictor: TpkPredictor) -> None:
    easy = features_of(2) | {"challenge_to_nex_ratio": 0.3}
    hard = features_of(2) | {"challenge_to_nex_ratio": 1.8}
    assert small_predictor.predict(hard).p_tpk > small_predictor.predict(easy).p_tpk


def test_prediction_ignores_key_order(small_predictor: TpkPredictor) -> None:
    shuffled = dict(reversed(list(features_of(3).items())))
    assert small_predictor.predict(shuffled) == small_predictor.predict(features_of(3))


def test_missing_and_extra_keys_are_named(small_predictor: TpkPredictor) -> None:
    features = features_of(0)
    del features["nex_min"]
    features["rounds"] = 3.0
    with pytest.raises(ValueError, match=r"missing \['nex_min'\] and unexpected \['rounds'\]"):
        small_predictor.predict(features)


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_non_finite_values_are_named(small_predictor: TpkPredictor, value: float) -> None:
    features = features_of(0) | {"party_hit_points_min": value}
    with pytest.raises(ValueError, match=rf"'party_hit_points_min': -?{value!r}.*not finite"):
        small_predictor.predict(features)


def test_batch_probabilities_match_single_predictions(small_predictor: TpkPredictor) -> None:
    batch = small_predictor.probabilities(ENCOUNTERS.head(3))
    assert batch["tpk"][1] == pytest.approx(small_predictor.predict(features_of(1)).p_tpk)


def test_saved_predictor_loads_with_the_same_predictions(
    small_predictor: TpkPredictor, tmp_path: Path
) -> None:
    small_predictor.predict(features_of(0))  # builds the explainer, which must not be pickled
    small_predictor.save(tmp_path / "predictor.joblib")
    loaded = TpkPredictor.load(tmp_path / "predictor.joblib")
    assert loaded.predict(features_of(4)) == small_predictor.predict(features_of(4))


def test_loading_another_object_is_refused(tmp_path: Path) -> None:
    dump_object({"not": "a predictor"}, tmp_path / "other.joblib")
    with pytest.raises(TypeError, match="holds a dict, expected TpkPredictor"):
        TpkPredictor.load(tmp_path / "other.joblib")


class FixedProbabilityClassifier:
    """A fitted classifier stand-in that gives every row the same positive probability."""

    def __init__(self, probability: float) -> None:
        self.probability = probability

    def fit(self, features: pd.DataFrame, labels: pd.Series, **fit_params: object) -> object:
        return self

    def predict_proba(self, features: pd.DataFrame) -> npt.NDArray[np.float64]:
        positive = np.full(len(features), self.probability)
        return np.column_stack([1.0 - positive, positive])

    def get_params(self, deep: bool = True) -> dict[str, object]:
        return {"probability": self.probability}


def with_fixed_probability(model: MainModel, probability: float) -> MainModel:
    return replace(model, calibrated=FixedProbabilityClassifier(probability))


@pytest.mark.parametrize(("raw", "expected"), [(0.0, 0.005), (1.0, 0.995)])
def test_certain_outcomes_are_clipped_inside_the_bounds(
    small_predictor: TpkPredictor, raw: float, expected: float
) -> None:
    fixed = with_fixed_probability(small_predictor.tpk, raw)
    prediction = TpkPredictor(fixed, fixed).predict(features_of(5))
    assert (prediction.p_tpk, prediction.p_any_death) == (expected, expected)
    assert PROBABILITY_BOUNDS[0] <= prediction.p_tpk <= PROBABILITY_BOUNDS[1]


def test_death_risk_never_falls_below_tpk_risk(small_predictor: TpkPredictor) -> None:
    tpk = with_fixed_probability(small_predictor.tpk, 0.6)
    any_death = with_fixed_probability(small_predictor.any_death, 0.2)
    prediction = TpkPredictor(tpk, any_death).predict(features_of(6))
    assert (prediction.p_tpk, prediction.p_any_death) == (0.6, 0.6)


def test_trained_predictor_nests_risks_over_many_encounters(
    small_predictor: TpkPredictor,
) -> None:
    risk = small_predictor.probabilities(ENCOUNTERS)
    assert np.all(risk["any_agent_death"] >= risk["tpk"])


def test_ood_score_is_low_on_a_training_like_encounter(small_predictor: TpkPredictor) -> None:
    score = small_predictor.ood_score(features_of(3))
    assert score is not None
    assert 0.0 <= score < 3.0


def test_artifact_without_the_detector_has_no_ood_score(small_predictor: TpkPredictor) -> None:
    legacy = TpkPredictor(small_predictor.tpk, small_predictor.any_death)
    del legacy.__dict__["ood"]
    assert legacy.ood_score(features_of(3)) is None


def test_trajectory_ends_on_the_prediction(small_predictor: TpkPredictor) -> None:
    trajectory = small_predictor.tpk_trajectory(features_of(3), points=8)
    trees = [count for count, _ in trajectory]
    assert trees[0] == 1
    assert trees[-1] == small_predictor.tpk.booster.n_iter_
    assert trees == sorted(set(trees))
    assert len(trajectory) == 8
    assert trajectory[-1][1] == pytest.approx(small_predictor.predict(features_of(3)).p_tpk)
    assert all(PROBABILITY_BOUNDS[0] <= p <= PROBABILITY_BOUNDS[1] for _, p in trajectory)
