"""The three experiments of docs/requisitos.md RF17: learning curve, ablation, seed stability.

Each one returns plain :class:`RunScore` rows; ``summary`` turns them into tables.
"""

import random
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace

import pandas as pd

from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.experiments.feature_sets import ABLATION_FEATURE_SETS
from ordem_tpk.experiments.runs import EvaluationSet, RunScore, RunTag, fit_pair, score_pair
from ordem_tpk.model.columns import feature_matrix
from ordem_tpk.model.explanation import BoostingExplainer, global_importance
from ordem_tpk.model.splitting import split_by_encounter
from ordem_tpk.model.training import TrainingConfig

# docs/requisitos.md RF17 sizes; the full dataset (50k) leaves ~40k rows on the train side.
LEARNING_CURVE_SIZES: tuple[int, ...] = (1_000, 5_000, 10_000, 25_000, 50_000)
STABILITY_SEEDS: tuple[int, ...] = (0, 1, 2)


@dataclass(frozen=True)
class ExperimentInputs:
    """Simulated combats, Monte Carlo reference set, training recipe and label."""

    combats: pd.DataFrame
    reference: pd.DataFrame
    config: TrainingConfig
    label: str = "tpk"


@dataclass(frozen=True)
class StabilityResult:
    """Scores per seed and the main model's SHAP ranking per seed."""

    scores: list[RunScore]
    importance_by_seed: dict[int, dict[str, float]]


def split_sides(inputs: ExperimentInputs, seed: int) -> tuple[pd.DataFrame, EvaluationSet]:
    """The training rows and the evaluation set of the reported split for ``seed``.

    >>> train, evaluation = split_sides(inputs, seed=0)  # doctest: +SKIP
    """
    split = split_by_encounter(
        inputs.combats, label=inputs.label, test_fraction=inputs.config.test_fraction, seed=seed
    )
    test = inputs.combats.iloc[split.test]
    return inputs.combats.iloc[split.train], EvaluationSet(test, inputs.reference, inputs.label)


def learning_curve_sizes(requested: Sequence[int], available: int) -> list[int]:
    """Requested training sizes capped at the rows available, ascending, without repeats.

    >>> learning_curve_sizes([1000, 50000, 5000], available=40000)
    [1000, 5000, 40000]
    """
    if available < 1:
        raise ValueError(f"available training rows must be positive, got {available}")
    return sorted({min(size, available) for size in requested if size > 0})


def subsample_rows(frame: pd.DataFrame, size: int, rng: random.Random) -> pd.DataFrame:
    """``size`` rows of ``frame`` drawn without replacement, kept in their original order.

    >>> len(subsample_rows(pd.DataFrame({"a": range(10)}), 3, random.Random(0)))
    3
    """
    if not 0 < size <= len(frame):
        raise ValueError(f"subsample size must be in [1, {len(frame)}], got {size}")
    return frame.iloc[sorted(rng.sample(range(len(frame)), size))]


def run_learning_curve(
    inputs: ExperimentInputs, sizes: Sequence[int], rng: random.Random
) -> list[RunScore]:
    """Both models trained on growing random slices of the train side, one test set.

    >>> run_learning_curve(inputs, LEARNING_CURVE_SIZES, random.Random(0))  # doctest: +SKIP
    """
    train, evaluation = split_sides(inputs, inputs.config.seed)
    scores: list[RunScore] = []
    for size in learning_curve_sizes(sizes, len(train)):
        rows = subsample_rows(train, size, rng)
        pair = fit_pair(rows, FEATURE_COLUMNS, inputs.label, inputs.config)
        tag = RunTag("learning_curve", f"{size} rows", inputs.config.seed, size)
        scores.extend(score_pair(pair, tag, evaluation))
    return scores


def run_ablation(
    inputs: ExperimentInputs, feature_sets: Mapping[str, Collection[str]] = ABLATION_FEATURE_SETS
) -> list[RunScore]:
    """Both models trained on each feature group of ``feature_sets``.

    >>> run_ablation(inputs)  # doctest: +SKIP
    """
    train, evaluation = split_sides(inputs, inputs.config.seed)
    scores: list[RunScore] = []
    for variant, kept in feature_sets.items():
        pair = fit_pair(train, kept, inputs.label, inputs.config)
        tag = RunTag("ablation", variant, inputs.config.seed, len(train))
        scores.extend(score_pair(pair, tag, evaluation.masked(kept)))
    return scores


def run_stability(inputs: ExperimentInputs, seeds: Sequence[int]) -> StabilityResult:
    """The full recipe repeated per seed: new split, folds and model randomness each time.

    >>> run_stability(inputs, STABILITY_SEEDS).importance_by_seed[0]  # doctest: +SKIP
    """
    scores: list[RunScore] = []
    importance: dict[int, dict[str, float]] = {}
    for seed in seeds:
        seeded = replace(inputs, config=replace(inputs.config, seed=seed))
        train, evaluation = split_sides(seeded, seed)
        pair = fit_pair(train, FEATURE_COLUMNS, seeded.label, seeded.config)
        scores.extend(
            score_pair(pair, RunTag("stability", f"seed {seed}", seed, len(train)), evaluation)
        )
        explainer = BoostingExplainer(pair.main.booster)
        importance[seed] = global_importance(explainer, feature_matrix(evaluation.test))
    return StabilityResult(scores=scores, importance_by_seed=importance)
