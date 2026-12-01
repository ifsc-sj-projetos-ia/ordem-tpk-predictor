"""Probability-quality metrics for a binary label, returned as plain dataclasses.

Ranking (ROC-AUC, PR-AUC) says whether dangerous encounters score above safe ones;
Brier score, log loss and the calibration bins say whether "30%" really means 30%,
which is what a GM reads off the demo. Accuracy, F1 and the confusion counts read the
probabilities as a yes/no call at 0.5, for readers used to classifier tables. The Monte
Carlo reference adds a direct check: how far each predicted probability is from the one
estimated by thousands of simulations.
"""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    roc_auc_score,
)

type Labels = npt.ArrayLike
type Probabilities = npt.ArrayLike

DEFAULT_CALIBRATION_BINS = 10
DECISION_THRESHOLD = 0.5


@dataclass(frozen=True)
class CalibrationBin:
    """One equal-width bin of predicted probability and what actually happened in it."""

    mean_predicted: float
    observed_rate: float
    count: int


@dataclass(frozen=True)
class ConfusionCounts:
    """Rows per (outcome, call) pair when a probability of at least 0.5 calls the label."""

    true_negative: int
    false_positive: int
    false_negative: int
    true_positive: int


@dataclass(frozen=True)
class ClassificationMetrics:
    """Test-set quality of one model's probabilities for one label."""

    roc_auc: float
    pr_auc: float
    brier: float
    log_loss: float
    calibration: tuple[CalibrationBin, ...]
    accuracy: float
    f1: float
    confusion: ConfusionCounts


def calibration_bins(
    labels: Labels, probabilities: Probabilities, n_bins: int = DEFAULT_CALIBRATION_BINS
) -> tuple[CalibrationBin, ...]:
    """Group predictions into equal-width bins over [0, 1], skipping empty bins.

    >>> calibration_bins([0, 1], [0.1, 0.9], n_bins=2)
    (CalibrationBin(mean_predicted=0.1, observed_rate=0.0, count=1), CalibrationBin(mean_predicted=0.9, observed_rate=1.0, count=1))
    """  # noqa: E501 - doctest output is one line
    outcomes = np.asarray(labels, dtype=float)
    predicted = np.asarray(probabilities, dtype=float)
    inner_edges = np.linspace(0.0, 1.0, n_bins + 1)[1:-1]
    bin_of_row = np.digitize(predicted, inner_edges)
    return tuple(
        CalibrationBin(
            mean_predicted=float(predicted[bin_of_row == index].mean()),
            observed_rate=float(outcomes[bin_of_row == index].mean()),
            count=int((bin_of_row == index).sum()),
        )
        for index in np.unique(bin_of_row)
    )


def confusion_counts(labels: Labels, calls: Labels) -> ConfusionCounts:
    """Confusion counts of 0/1 ``calls`` against 0/1 ``labels``.

    >>> confusion_counts([0, 0, 1, 1], [0, 1, 1, 1])
    ConfusionCounts(true_negative=1, false_positive=1, false_negative=0, true_positive=2)
    """
    counts = confusion_matrix(labels, calls, labels=[0, 1]).ravel()
    return ConfusionCounts(*(int(count) for count in counts))


def evaluate_probabilities(labels: Labels, probabilities: Probabilities) -> ClassificationMetrics:
    """Score predicted probabilities of the positive class against 0/1 outcomes.

    >>> evaluate_probabilities([0, 1, 1], [0.2, 0.7, 0.9]).roc_auc
    1.0
    """
    outcomes = np.asarray(labels)
    if len(np.unique(outcomes)) != 2:  # noqa: PLR2004 - binary labels
        raise ValueError(f"labels need both classes 0 and 1, got {sorted(set(outcomes.tolist()))}")
    predicted = np.asarray(probabilities, dtype=float)
    calls = (predicted >= DECISION_THRESHOLD).astype(int)
    return ClassificationMetrics(
        roc_auc=float(roc_auc_score(outcomes, predicted)),
        pr_auc=float(average_precision_score(outcomes, predicted)),
        brier=float(brier_score_loss(outcomes, predicted)),
        log_loss=float(log_loss(outcomes, predicted, labels=[0, 1])),
        calibration=calibration_bins(outcomes, predicted),
        accuracy=float(accuracy_score(outcomes, calls)),
        f1=float(f1_score(outcomes, calls, zero_division=0.0)),
        confusion=confusion_counts(outcomes, calls),
    )


def reference_mean_absolute_error(
    probabilities: Probabilities, monte_carlo_probabilities: Probabilities
) -> float:
    """Mean |predicted - Monte Carlo| probability over the reference encounters.

    >>> reference_mean_absolute_error([0.25, 0.5], [0.5, 0.5])
    0.125
    """
    predicted = np.asarray(probabilities, dtype=float)
    expected = np.asarray(monte_carlo_probabilities, dtype=float)
    if predicted.shape != expected.shape:
        raise ValueError(
            f"predicted and Monte Carlo probabilities differ in shape: "
            f"{predicted.shape} vs {expected.shape}"
        )
    return float(np.abs(predicted - expected).mean())
