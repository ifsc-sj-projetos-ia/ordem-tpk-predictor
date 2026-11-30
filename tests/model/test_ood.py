import numpy as np
import pytest

from ordem_tpk.model.ood import FLAGGED_SHARE, NEIGHBORS, fit_ood_detector
from tests.model.synthetic import synthetic_encounter_features

TRAIN = synthetic_encounter_features(2000, seed=51)
HELD_OUT = synthetic_encounter_features(2000, seed=52)
FRESH = synthetic_encounter_features(2000, seed=53)


def test_threshold_flags_about_the_chosen_share_of_new_draws() -> None:
    detector = fit_ood_detector(TRAIN, HELD_OUT)
    assert np.mean(detector.scores(HELD_OUT) > 1) == pytest.approx(FLAGGED_SHARE, abs=0.002)
    assert np.mean(detector.scores(FRESH) > 1) < 3 * FLAGGED_SHARE


def test_a_vector_far_past_the_training_range_scores_above_one() -> None:
    detector = fit_ood_detector(TRAIN, HELD_OUT)
    far = FRESH.iloc[[0]].copy()
    far["challenge_value_sum"] = 50 * TRAIN["challenge_value_sum"].max()
    farther = far.copy()
    farther["challenge_value_sum"] *= 2
    near, out, further = (detector.scores(frame)[0] for frame in (FRESH.iloc[[0]], far, farther))
    assert near < 1 < out < further


def test_repeated_training_vectors_are_indexed_once() -> None:
    repeated = TRAIN.loc[TRAIN.index.repeat(3)]
    detector = fit_ood_detector(repeated, HELD_OUT)
    assert detector.neighbors.n_samples_fit_ == len(TRAIN)


def test_too_few_distinct_training_vectors_are_rejected() -> None:
    with pytest.raises(ValueError, match="distinct training vectors"):
        fit_ood_detector(TRAIN.iloc[[0] * NEIGHBORS], HELD_OUT)


def test_held_out_on_the_training_vectors_still_gives_a_positive_threshold() -> None:
    detector = fit_ood_detector(TRAIN.iloc[:10], TRAIN.iloc[:10].iloc[[0]])
    assert detector.threshold > 0
