import numpy as np
import pytest

from ordem_tpk.model.evaluation import (
    CalibrationBin,
    ConfusionCounts,
    calibration_bins,
    evaluate_probabilities,
    reference_mean_absolute_error,
)


def test_perfect_ranking_scores_full_auc() -> None:
    metrics = evaluate_probabilities([0, 0, 1, 1], [0.1, 0.2, 0.8, 0.9])
    assert (metrics.roc_auc, metrics.pr_auc) == (1.0, 1.0)


def test_brier_is_mean_squared_error_of_probabilities() -> None:
    metrics = evaluate_probabilities([0, 1], [0.2, 0.6])
    assert metrics.brier == pytest.approx((0.2**2 + 0.4**2) / 2)


def test_confident_mistakes_cost_more_log_loss() -> None:
    hedged = evaluate_probabilities([0, 1], [0.4, 0.6])
    confidently_wrong = evaluate_probabilities([0, 1], [0.9, 0.1])
    assert confidently_wrong.log_loss > hedged.log_loss


def test_single_class_labels_are_rejected() -> None:
    with pytest.raises(ValueError, match=r"both classes .* got \[1\]"):
        evaluate_probabilities([1, 1], [0.3, 0.4])


def test_calibration_bins_report_rate_and_count_per_bin() -> None:
    bins = calibration_bins([0, 1, 1, 1], [0.25, 0.25, 0.75, 0.75], n_bins=2)
    assert bins == (
        CalibrationBin(mean_predicted=0.25, observed_rate=0.5, count=2),
        CalibrationBin(mean_predicted=0.75, observed_rate=1.0, count=2),
    )


def test_calibration_bins_skip_empty_ranges() -> None:
    assert len(calibration_bins([0, 1], [0.01, 0.02], n_bins=10)) == 1


def test_probability_one_falls_in_the_last_bin() -> None:
    (only_bin,) = calibration_bins([1], [1.0], n_bins=4)
    assert only_bin.mean_predicted == 1.0


def test_reference_error_is_mean_absolute_difference() -> None:
    assert reference_mean_absolute_error([0.1, 0.9], [0.3, 0.6]) == pytest.approx(0.25)


def test_reference_error_rejects_mismatched_lengths() -> None:
    with pytest.raises(ValueError, match=r"\(2,\) vs \(3,\)"):
        reference_mean_absolute_error([0.1, 0.2], [0.1, 0.2, 0.3])


def test_threshold_metrics_call_the_label_at_one_half() -> None:
    metrics = evaluate_probabilities([0, 0, 1, 1], [0.2, 0.5, 0.49, 0.9])
    assert metrics.confusion == ConfusionCounts(
        true_negative=1, false_positive=1, false_negative=1, true_positive=1
    )
    assert (metrics.accuracy, metrics.f1) == (0.5, 0.5)


def test_combat_counts_score_like_the_combats_written_out() -> None:
    labels, predicted, combats = [0, 1, 0, 1], [0.1, 0.1, 0.6, 0.8], [3, 1, 2, 4]
    written_out = (np.repeat(labels, combats), np.repeat(predicted, combats))
    counted, expected = (
        evaluate_probabilities(labels, predicted, combats),
        evaluate_probabilities(*written_out),
    )
    scores = ("roc_auc", "pr_auc", "brier", "log_loss", "accuracy", "f1")
    assert [getattr(counted, name) for name in scores] == pytest.approx(
        [getattr(expected, name) for name in scores]
    )
    assert (counted.calibration, counted.confusion) == (expected.calibration, expected.confusion)
