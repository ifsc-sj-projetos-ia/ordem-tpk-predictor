import random

import pandas as pd
import pytest

from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.experiments.protocols import (
    ExperimentInputs,
    StabilityResult,
    learning_curve_sizes,
    run_learning_curve,
    subsample_rows,
)
from ordem_tpk.experiments.runs import RunScore
from tests.experiments.conftest import TEST_FEATURE_SETS


def test_sizes_are_capped_sorted_and_unique() -> None:
    assert learning_curve_sizes([50, 10, 500, 400], available=300) == [10, 50, 300]


def test_sizes_skip_non_positive_requests() -> None:
    assert learning_curve_sizes([0, -5, 20], available=100) == [20]


def test_sizes_need_available_rows() -> None:
    with pytest.raises(ValueError, match="got 0"):
        learning_curve_sizes([10], available=0)


def test_subsample_is_seeded_and_keeps_order() -> None:
    frame = pd.DataFrame({"row": range(100)})
    first = subsample_rows(frame, 10, random.Random(3))
    again = subsample_rows(frame, 10, random.Random(3))
    assert first["row"].tolist() == again["row"].tolist()
    assert first["row"].is_monotonic_increasing


@pytest.mark.parametrize("size", [0, 11])
def test_subsample_rejects_sizes_outside_the_frame(size: int) -> None:
    with pytest.raises(ValueError, match=f"got {size}"):
        subsample_rows(pd.DataFrame({"row": range(10)}), size, random.Random(0))


def test_learning_curve_scores_both_models_per_size(experiment_inputs: ExperimentInputs) -> None:
    scores = run_learning_curve(experiment_inputs, [60, 10_000], random.Random(0))
    assert [(score.train_rows, score.model) for score in scores] == [
        (60, "boosting_calibrated"),
        (60, "logistic"),
        (240, "boosting_calibrated"),
        (240, "logistic"),
    ]


def test_ablation_covers_every_requested_feature_set(ablation_scores: list[RunScore]) -> None:
    assert {score.variant for score in ablation_scores} == set(TEST_FEATURE_SETS)
    assert all(score.experiment == "ablation" for score in ablation_scores)


def test_masking_hides_the_planted_ratio_from_raw_stats(ablation_scores: list[RunScore]) -> None:
    # The synthetic risk is mostly the rulebook ratio, which the raw stats lack; the
    # reference holds the exact planted probabilities, so its error is noise-free.
    logistic = {score.variant: score for score in ablation_scores if score.model == "logistic"}
    raw_stats, ratio = logistic["only_raw_party_threat_stats"], logistic["only_rulebook_ratio"]
    assert ratio.reference_mae < raw_stats.reference_mae


def test_stability_repeats_per_seed(stability_result: StabilityResult) -> None:
    assert sorted(stability_result.importance_by_seed) == [0, 1]
    assert {score.seed for score in stability_result.scores} == {0, 1}


def test_stability_ranks_every_feature(stability_result: StabilityResult) -> None:
    for importance in stability_result.importance_by_seed.values():
        assert set(importance) == set(FEATURE_COLUMNS)


def test_scores_are_probability_metrics(stability_result: StabilityResult) -> None:
    score: RunScore = stability_result.scores[0]
    assert 0.0 <= score.brier <= 1.0
    assert 0.0 <= score.reference_mae <= 1.0
