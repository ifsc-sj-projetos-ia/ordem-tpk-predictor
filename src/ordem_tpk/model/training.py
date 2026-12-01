"""Train every candidate model for every label, score them, and assemble the predictor.

One grouped split serves both labels, so all models are compared on the same unseen
encounters (distinct feature vectors, see ``splitting``). The predictor keeps the main
models fitted on the training side only, and the main model's rows are scored through
``TpkPredictor.probabilities`` (clipped and nested): the reported metrics are then exactly
the metrics of what the demo serves. Reference encounters whose feature vector also sits on
the training side are dropped before the Monte Carlo error, so that error is out of sample.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field, replace

import numpy as np
import numpy.typing as npt
import pandas as pd

from ordem_tpk.dataset.schema import FEATURE_COLUMNS, LABEL_COLUMNS, RISK_DIRECTION_BY_LABEL
from ordem_tpk.model.columns import feature_matrix, require_columns
from ordem_tpk.model.estimators import (
    GridPoint,
    HyperparameterGrid,
    MainModel,
    MainModelSearch,
    ProbabilisticClassifier,
    build_logistic,
    build_random_forest,
    build_rulebook_baseline,
    fit_main_model,
    fit_with_combats,
    positive_probability,
)
from ordem_tpk.model.evaluation import (
    ClassificationMetrics,
    equivalent_simulations,
    evaluate_probabilities,
    monte_carlo_error_curve,
    reference_mean_absolute_error,
)
from ordem_tpk.model.explanation import BoostingExplainer, global_importance
from ordem_tpk.model.ood import fit_ood_detector
from ordem_tpk.model.predictor import TpkPredictor
from ordem_tpk.model.splitting import encounter_groups, grouped_folds, split_by_encounter

MAIN_MODEL_NAME = "boosting_calibrated"
REFERENCE_PROBABILITY_COLUMNS: Mapping[str, str] = {
    "tpk": "p_tpk_mc",
    "any_agent_death": "p_any_death_mc",
}
# Three values per axis so the grouped-CV optimum can land inside each one (early stopping
# is off, so max_iter sets capacity). Tree size brackets at 15 leaves; learning rate and
# rounds trade off along a ridge whose log loss stays within CV noise as the rate falls
# (0.0125 x 2400 rounds gained under a tenth of a standard error), so the grid stops at
# 0.025 x 1200 instead of chasing it.
DEFAULT_BOOSTING_GRID: HyperparameterGrid = {
    "learning_rate": [0.025, 0.05, 0.1],
    "max_leaf_nodes": [7, 15, 31],
    "max_iter": [300, 600, 1200],
}


@dataclass(frozen=True)
class TrainingConfig:
    """Every knob of a training run; the defaults are the reported run."""

    seed: int = 0
    test_fraction: float = 0.2
    n_folds: int = 5
    boosting_grid: HyperparameterGrid = field(default_factory=lambda: DEFAULT_BOOSTING_GRID)
    forest_trees: int = 300
    n_jobs: int | None = -1


@dataclass(frozen=True)
class LabelReport:
    """Results for one label: test metrics and Monte Carlo error per model, SHAP ranking,
    and the main model's grid search table.

    ``equivalent_simulations`` is the E2 measure per model: how many fresh Monte Carlo
    combats per encounter land as close to the reference as the model does.
    """

    test_metrics: dict[str, ClassificationMetrics]
    reference_error: dict[str, float]
    best_params: dict[str, float | int]
    global_importance: dict[str, float]
    grid_search: tuple[GridPoint, ...]
    equivalent_simulations: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class TrainingReport:
    """Sizes of the split and one :class:`LabelReport` per label.

    ``reference_encounters`` counts the reference rows scored for the Monte Carlo error and
    ``reference_dropped`` those left out because the training side holds their feature vector.
    """

    train_encounters: int
    test_encounters: int
    labels: dict[str, LabelReport]
    reference_encounters: int = 0
    reference_dropped: int = 0


@dataclass(frozen=True)
class LabelModels:
    """Fitted models for one label: the main model and the comparison candidates."""

    main: MainModel
    candidates: dict[str, ProbabilisticClassifier]


@dataclass(frozen=True)
class TrainedSurrogate:
    """What a training run produces: the shippable predictor, its report and, for the run
    log, every fitted model per label."""

    predictor: TpkPredictor
    report: TrainingReport
    label_models: dict[str, LabelModels] = field(default_factory=dict)


type ModelProbabilities = dict[str, npt.NDArray[np.float64]]

COMBATS_COLUMN = "combats"
# The binomial draws behind the E2 curve; fixed, so a retrain on the same data reports the same.
EQUIVALENCE_SEED = 0


def combat_counts(frame: pd.DataFrame, label: str) -> pd.DataFrame:
    """One row per encounter and outcome of ``label``, ``combats`` counting how many.

    An encounter fought 20 times becomes at most two rows, its TPKs and the rest, weighing
    as the 20 combats in the log loss (docs/adr/0020). Rows keep their first-seen order.
    >>> combat_counts(combats, "tpk")["combats"].sum() == len(combats)  # doctest: +SKIP
    True
    """
    columns = [*FEATURE_COLUMNS, label]
    grouped = frame.groupby(columns, sort=False, dropna=False)
    return grouped.size().rename(COMBATS_COLUMN).reset_index()


def fit_label_models(train: pd.DataFrame, label: str, config: TrainingConfig) -> LabelModels:
    """Fit the rulebook baseline, both references and the main model on ``train``.

    >>> fit_label_models(train, "tpk", TrainingConfig())  # doctest: +SKIP
    """
    counted = combat_counts(train, label)
    features, labels, combats = feature_matrix(counted), counted[label], counted[COMBATS_COLUMN]
    folds = grouped_folds(counted, label=label, n_folds=config.n_folds, seed=config.seed)
    search = MainModelSearch(
        grid=config.boosting_grid,
        risk_direction=RISK_DIRECTION_BY_LABEL[label],
        seed=config.seed,
        n_jobs=config.n_jobs,
    )
    main = fit_main_model(features, labels, folds, search, combats)
    candidates: dict[str, ProbabilisticClassifier] = {
        "rulebook": build_rulebook_baseline(),
        "logistic": build_logistic(),
        "random_forest": build_random_forest(
            n_trees=config.forest_trees, seed=config.seed, n_jobs=config.n_jobs
        ),
    }
    for model in candidates.values():
        fit_with_combats(model, features, labels, combats)
    return LabelModels(main=main, candidates=candidates)


def model_probabilities(
    models: LabelModels, predictor: TpkPredictor, frame: pd.DataFrame, label: str
) -> ModelProbabilities:
    """Positive-class probabilities of every model; the main one through the predictor.

    >>> model_probabilities(models, predictor, test, "tpk")[MAIN_MODEL_NAME]  # doctest: +SKIP
    """
    features = feature_matrix(frame)
    return {
        **{
            name: positive_probability(model, features) for name, model in models.candidates.items()
        },
        MAIN_MODEL_NAME: predictor.probabilities(frame)[label],
    }


def score_on_test(
    models: LabelModels, predictor: TpkPredictor, test: pd.DataFrame, label: str
) -> LabelReport:
    """Test metrics of every model and the main model's SHAP ranking on ``test``.

    >>> score_on_test(models, predictor, test, "tpk").test_metrics["rulebook"]  # doctest: +SKIP
    """
    counted = combat_counts(test, label)
    metrics = {
        name: evaluate_probabilities(counted[label], probabilities, counted[COMBATS_COLUMN])
        for name, probabilities in model_probabilities(models, predictor, counted, label).items()
    }
    return LabelReport(
        test_metrics=metrics,
        reference_error={},
        best_params=dict(models.main.best_params),
        global_importance=global_importance(
            BoostingExplainer(models.main.booster), feature_matrix(test).drop_duplicates()
        ),
        grid_search=models.main.grid,
    )


def reference_errors(
    models: LabelModels, predictor: TpkPredictor, reference: pd.DataFrame, label: str
) -> dict[str, float]:
    """Mean absolute gap to the Monte Carlo probability, per model.

    >>> reference_errors(models, predictor, reference, "tpk")["rulebook"]  # doctest: +SKIP
    0.12
    """
    expected = reference[REFERENCE_PROBABILITY_COLUMNS[label]]
    return {
        name: reference_mean_absolute_error(probabilities, expected)
        for name, probabilities in model_probabilities(models, predictor, reference, label).items()
    }


def simulations_equivalent(
    errors: Mapping[str, float], reference: pd.DataFrame, label: str
) -> dict[str, float]:
    """Fresh Monte Carlo combats per encounter that match each model's reference error.

    >>> simulations_equivalent({"rulebook": 0.1}, reference, "tpk")  # doctest: +SKIP
    {'rulebook': 1.0}
    """
    curve = monte_carlo_error_curve(
        reference[REFERENCE_PROBABILITY_COLUMNS[label]],
        reference["simulations"],
        np.random.default_rng(EQUIVALENCE_SEED),
    )
    return {name: equivalent_simulations(error, curve) for name, error in errors.items()}


def unseen_reference(reference: pd.DataFrame, train: pd.DataFrame) -> pd.DataFrame:
    """Reference rows whose feature vector never appears on the training side.

    >>> len(unseen_reference(reference, train)) <= len(reference)  # doctest: +SKIP
    True
    """
    seen = set(encounter_groups(train))
    return reference[~encounter_groups(reference).isin(seen).to_numpy()]


def report_label(
    models: LabelModels,
    predictor: TpkPredictor,
    test: pd.DataFrame,
    reference: pd.DataFrame | None,
    label: str,
) -> LabelReport:
    """Score one label on the test side and, when given, on the Monte Carlo reference."""
    report = score_on_test(models, predictor, test, label)
    if reference is None or reference.empty:
        return report
    errors = reference_errors(models, predictor, reference, label)
    return replace(
        report,
        reference_error=errors,
        equivalent_simulations=simulations_equivalent(errors, reference, label),
    )


def train_surrogate(
    frame: pd.DataFrame, config: TrainingConfig, reference: pd.DataFrame | None = None
) -> TrainedSurrogate:
    """Split by feature vector, train and score every model per label, build the predictor.

    ``reference`` holds one row per encounter with the feature columns plus
    ``p_tpk_mc``, ``p_any_death_mc`` and the ``simulations`` behind them.

    >>> trained = train_surrogate(combats, TrainingConfig(), reference)  # doctest: +SKIP
    >>> trained.predictor.save(Path("models/tpk_predictor.joblib"))  # doctest: +SKIP
    """
    require_columns(frame, [*FEATURE_COLUMNS, *LABEL_COLUMNS])
    if reference is not None:
        require_columns(reference, [*REFERENCE_PROBABILITY_COLUMNS.values(), "simulations"])
    split = split_by_encounter(
        frame, label="tpk", test_fraction=config.test_fraction, seed=config.seed
    )
    train, test = frame.iloc[split.train], frame.iloc[split.test]
    models = {label: fit_label_models(train, label, config) for label in LABEL_COLUMNS}
    predictor = TpkPredictor(
        models["tpk"].main, models["any_agent_death"].main, ood=fit_ood_detector(train, test)
    )
    unseen = None if reference is None else unseen_reference(reference, train)
    scored = 0 if unseen is None else len(unseen)
    report = TrainingReport(
        train_encounters=encounter_groups(train).nunique(),
        test_encounters=encounter_groups(test).nunique(),
        labels={
            label: report_label(models[label], predictor, test, unseen, label) for label in models
        },
        reference_encounters=scored,
        reference_dropped=0 if reference is None else len(reference) - scored,
    )
    return TrainedSurrogate(predictor=predictor, report=report, label_models=models)
