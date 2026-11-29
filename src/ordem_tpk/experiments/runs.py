"""Fit the main model and the logistic baseline for one experiment variant and score both.

Every variant uses the reported training recipe (``model.training``): the same grouped
split, the same grouped folds, the same hyperparameter grid and calibration. Only the
rows it trains on or the features it sees change, so differences between variants come
from that change alone.
"""

from collections.abc import Collection
from dataclasses import dataclass

import pandas as pd

from ordem_tpk.dataset.schema import RISK_DIRECTION_BY_LABEL
from ordem_tpk.experiments.feature_sets import mask_features
from ordem_tpk.model.columns import feature_matrix
from ordem_tpk.model.estimators import (
    MainModel,
    MainModelSearch,
    ProbabilisticClassifier,
    build_logistic,
    fit_main_model,
    positive_probability,
)
from ordem_tpk.model.evaluation import evaluate_probabilities, reference_mean_absolute_error
from ordem_tpk.model.splitting import grouped_folds
from ordem_tpk.model.training import (
    MAIN_MODEL_NAME,
    REFERENCE_PROBABILITY_COLUMNS,
    TrainingConfig,
)

LOGISTIC_MODEL_NAME = "logistic"


@dataclass(frozen=True)
class RunTag:
    """Which experiment, variant, seed and training size a score belongs to."""

    experiment: str
    variant: str
    seed: int
    train_rows: int


@dataclass(frozen=True)
class RunScore:
    """Test metrics and Monte Carlo error of one model in one variant."""

    experiment: str
    variant: str
    seed: int
    train_rows: int
    model: str
    roc_auc: float
    pr_auc: float
    brier: float
    log_loss: float
    reference_mae: float


@dataclass(frozen=True)
class EvaluationSet:
    """Held-out combats and Monte Carlo reference encounters scored by every variant."""

    test: pd.DataFrame
    reference: pd.DataFrame
    label: str

    def masked(self, kept: Collection[str]) -> "EvaluationSet":
        """The same rows with the features outside ``kept`` switched off.

        >>> evaluation.masked(RULEBOOK_RATIO)  # doctest: +SKIP
        """
        return EvaluationSet(
            mask_features(self.test, kept), mask_features(self.reference, kept), self.label
        )


@dataclass(frozen=True)
class FittedPair:
    """The main model and the logistic baseline fitted on the same rows and features."""

    main: MainModel
    logistic: ProbabilisticClassifier


def fit_pair(
    train: pd.DataFrame, kept: Collection[str], label: str, config: TrainingConfig
) -> FittedPair:
    """Fit both models on ``train`` seeing only ``kept`` features.

    Folds come from the unmasked rows: masking merges feature vectors, and the folds must
    keep whole encounters together exactly as in the reported run.

    >>> fit_pair(train, FEATURE_COLUMNS, "tpk", TrainingConfig())  # doctest: +SKIP
    """
    folds = grouped_folds(train, label=label, n_folds=config.n_folds, seed=config.seed)
    features = feature_matrix(mask_features(train, kept))
    search = MainModelSearch(
        grid=config.boosting_grid,
        risk_direction=RISK_DIRECTION_BY_LABEL[label],
        seed=config.seed,
        n_jobs=config.n_jobs,
    )
    main = fit_main_model(features, train[label], folds, search)
    logistic = build_logistic()
    logistic.fit(features, train[label])
    return FittedPair(main=main, logistic=logistic)


def score_model(
    model: ProbabilisticClassifier, name: str, tag: RunTag, evaluation: EvaluationSet
) -> RunScore:
    """Test metrics against the 0/1 outcomes and mean error against the Monte Carlo.

    >>> score_model(pair.logistic, "logistic", tag, evaluation).roc_auc  # doctest: +SKIP
    0.96
    """
    test_probability = positive_probability(model, feature_matrix(evaluation.test))
    metrics = evaluate_probabilities(evaluation.test[evaluation.label], test_probability)
    reference_probability = positive_probability(model, feature_matrix(evaluation.reference))
    expected = evaluation.reference[REFERENCE_PROBABILITY_COLUMNS[evaluation.label]]
    return RunScore(
        experiment=tag.experiment,
        variant=tag.variant,
        seed=tag.seed,
        train_rows=tag.train_rows,
        model=name,
        roc_auc=metrics.roc_auc,
        pr_auc=metrics.pr_auc,
        brier=metrics.brier,
        log_loss=metrics.log_loss,
        reference_mae=reference_mean_absolute_error(reference_probability, expected),
    )


def score_pair(pair: FittedPair, tag: RunTag, evaluation: EvaluationSet) -> list[RunScore]:
    """One score per model, main model first.

    >>> [score.model for score in score_pair(pair, tag, evaluation)]  # doctest: +SKIP
    ['boosting_calibrated', 'logistic']
    """
    return [
        score_model(pair.main.calibrated, MAIN_MODEL_NAME, tag, evaluation),
        score_model(pair.logistic, LOGISTIC_MODEL_NAME, tag, evaluation),
    ]
