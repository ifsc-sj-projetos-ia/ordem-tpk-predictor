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
# Combats behind each row: one row can stand for every combat of an encounter that ended the
# same way (docs/adr/0021). None counts each row once.
type CombatCounts = npt.ArrayLike | None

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
    labels: Labels,
    probabilities: Probabilities,
    n_bins: int = DEFAULT_CALIBRATION_BINS,
    combats: CombatCounts = None,
) -> tuple[CalibrationBin, ...]:
    """Group predictions into equal-width bins over [0, 1], skipping empty bins; ``count``
    counts combats.

    >>> calibration_bins([0, 1], [0.1, 0.9], n_bins=2)
    (CalibrationBin(mean_predicted=0.1, observed_rate=0.0, count=1), CalibrationBin(mean_predicted=0.9, observed_rate=1.0, count=1))
    """  # noqa: E501 - doctest output is one line
    outcomes = np.asarray(labels, dtype=float)
    predicted = np.asarray(probabilities, dtype=float)
    weights = combat_weights(combats, len(predicted))
    inner_edges = np.linspace(0.0, 1.0, n_bins + 1)[1:-1]
    bin_of_row = np.digitize(predicted, inner_edges)
    return tuple(
        CalibrationBin(
            mean_predicted=float(np.average(predicted[in_bin], weights=weights[in_bin])),
            observed_rate=float(np.average(outcomes[in_bin], weights=weights[in_bin])),
            count=int(weights[in_bin].sum()),
        )
        for in_bin in (bin_of_row == index for index in np.unique(bin_of_row))
    )


def combat_weights(combats: CombatCounts, rows: int) -> npt.NDArray[np.float64]:
    """Combats per row as floats, one each when ``combats`` is None.

    >>> combat_weights(None, 2).tolist(), combat_weights([3, 17], 2).tolist()
    ([1.0, 1.0], [3.0, 17.0])
    """
    return np.ones(rows) if combats is None else np.asarray(combats, dtype=float)


def confusion_counts(
    labels: Labels, calls: Labels, combats: CombatCounts = None
) -> ConfusionCounts:
    """Confusion counts of 0/1 ``calls`` against 0/1 ``labels``, in combats.

    >>> confusion_counts([0, 0, 1, 1], [0, 1, 1, 1])
    ConfusionCounts(true_negative=1, false_positive=1, false_negative=0, true_positive=2)
    """
    counts = confusion_matrix(labels, calls, labels=[0, 1], sample_weight=combats).ravel()
    return ConfusionCounts(*(round(count) for count in counts))


def evaluate_probabilities(
    labels: Labels, probabilities: Probabilities, combats: CombatCounts = None
) -> ClassificationMetrics:
    """Score predicted probabilities of the positive class against 0/1 outcomes.

    With ``combats``, a row weighs as that many combats, so the scores equal those of the
    combats written out one per row.
    >>> evaluate_probabilities([0, 1, 1], [0.2, 0.7, 0.9]).roc_auc
    1.0
    """
    outcomes = np.asarray(labels)
    if len(np.unique(outcomes)) != 2:  # noqa: PLR2004 - binary labels
        raise ValueError(f"labels need both classes 0 and 1, got {sorted(set(outcomes.tolist()))}")
    predicted = np.asarray(probabilities, dtype=float)
    calls = (predicted >= DECISION_THRESHOLD).astype(int)
    return ClassificationMetrics(
        roc_auc=float(roc_auc_score(outcomes, predicted, sample_weight=combats)),
        pr_auc=float(average_precision_score(outcomes, predicted, sample_weight=combats)),
        brier=float(brier_score_loss(outcomes, predicted, sample_weight=combats)),
        log_loss=float(log_loss(outcomes, predicted, labels=[0, 1], sample_weight=combats)),
        calibration=calibration_bins(outcomes, predicted, combats=combats),
        accuracy=float(accuracy_score(outcomes, calls, sample_weight=combats)),
        f1=float(f1_score(outcomes, calls, zero_division=0.0, sample_weight=combats)),
        confusion=confusion_counts(outcomes, calls, combats),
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


# Combats per encounter tried when matching a model's error to fresh Monte Carlo; above
# 4096 the reference's own noise (M = 500 in `make reference`) hides any further gain.
SIMULATION_GRID: tuple[int, ...] = tuple(2**power for power in range(13))
MONTE_CARLO_REPLICATES = 200


def monte_carlo_error_curve(
    monte_carlo_probabilities: Probabilities,
    reference_simulations: npt.ArrayLike,
    rng: np.random.Generator,
) -> npt.NDArray[np.float64]:
    """Expected MAE vs the reference of a fresh n-combat Monte Carlo run, per n in the grid.

    Each reference rate stands in for the true probability: the fresh run draws
    Binomial(n, p) / n, the reference itself is redrawn as Binomial(M, p) / M, so the curve
    carries the reference's own noise just as the model's error against it does. On the
    reference of reports/experiments/generalization.md it lands within 0.005 of the measured
    E2 rows, a little below them, so the matching count leans low (docs/adr/0021).

    >>> curve = monte_carlo_error_curve([0.5], [10**6], np.random.default_rng(0))
    >>> round(float(curve[0]), 2), bool(curve[-1] < 0.01)
    (0.5, True)
    """
    probability = np.asarray(monte_carlo_probabilities, dtype=float)
    reference_count = np.asarray(reference_simulations, dtype=np.int64)
    shape = (MONTE_CARLO_REPLICATES, len(probability))
    reference = rng.binomial(reference_count, probability, size=shape) / reference_count
    errors = [
        float(np.abs(rng.binomial(count, probability, size=shape) / count - reference).mean())
        for count in SIMULATION_GRID
    ]
    # Draw noise must not let a bigger run look worse than a smaller one.
    return np.minimum.accumulate(np.asarray(errors))


def equivalent_simulations(error: float, curve: npt.NDArray[np.float64]) -> float:
    """How many fresh Monte Carlo combats per encounter reach ``error``, interpolated in log n.

    Clipped to the grid: 1 when the model is no better than a single combat.
    >>> equivalent_simulations(0.3, np.array([0.4, 0.2] + [0.1] * 11))
    1.414...
    """
    log_counts = np.log2(SIMULATION_GRID)
    return float(2 ** np.interp(-error, -curve, log_counts))
