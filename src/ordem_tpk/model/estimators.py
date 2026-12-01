"""Candidate models for one label: the rulebook baseline, two references and the main model.

All of them take the feature columns of the dataset contract as a DataFrame, so every
model sees features by name and none depends on column order.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol

import numpy as np
import numpy.typing as npt
import pandas as pd
from sklearn import config_context
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import get_scorer
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.model.splitting import FoldIndices

# The rulebook p. 177 balances an encounter by summed VD over summed NEX; it is the one
# number a GM computes today, so the baseline sees nothing else.
RULEBOOK_FEATURE = "challenge_to_nex_ratio"

type HyperparameterGrid = Mapping[str, Sequence[float | int]]


class ProbabilisticClassifier(Protocol):
    """The slice of the scikit-learn classifier interface this project relies on."""

    def fit(self, features: pd.DataFrame, labels: pd.Series, **fit_params: Any) -> object: ...

    def predict_proba(self, features: pd.DataFrame) -> npt.NDArray[np.float64]: ...

    def get_params(self, deep: bool = True) -> dict[str, object]: ...


def fit_with_combats(
    model: ProbabilisticClassifier, features: pd.DataFrame, labels: pd.Series, combats: pd.Series
) -> None:
    """Fit ``model`` with each row weighing as ``combats`` combats (docs/adr/0021).

    A pipeline takes the weight in its last step, the classifier; the scaler stays unweighted.
    >>> fit_with_combats(build_logistic(), features, labels, combats)  # doctest: +SKIP
    """
    steps = getattr(model, "steps", None)
    weight_key = "sample_weight" if steps is None else f"{steps[-1][0]}__sample_weight"
    model.fit(features, labels, **{weight_key: combats.to_numpy()})


def positive_probability(
    model: ProbabilisticClassifier, features: pd.DataFrame
) -> npt.NDArray[np.float64]:
    """Probability of the positive class (label 1) for each row.

    >>> positive_probability(model, features)  # doctest: +SKIP
    array([0.12, 0.87])
    """
    return model.predict_proba(features)[:, 1]


def build_rulebook_baseline() -> ProbabilisticClassifier:
    """The rulebook rule as a model: logistic regression on the VD/NEX ratio alone.

    >>> build_rulebook_baseline().fit(features, labels)  # doctest: +SKIP
    """
    ratio_only = ColumnTransformer([("rulebook_ratio", StandardScaler(), [RULEBOOK_FEATURE])])
    pipeline: ProbabilisticClassifier = make_pipeline(ratio_only, LogisticRegression())
    return pipeline


def build_logistic() -> ProbabilisticClassifier:
    """Logistic regression on every feature, scaled so the penalty treats them alike.

    >>> build_logistic().fit(features, labels)  # doctest: +SKIP
    """
    pipeline: ProbabilisticClassifier = make_pipeline(
        StandardScaler(), LogisticRegression(max_iter=1000)
    )
    return pipeline


def build_random_forest(*, n_trees: int, seed: int, n_jobs: int | None) -> ProbabilisticClassifier:
    """Random forest reference; leaves of at least 5 rows keep its probabilities smooth.

    >>> build_random_forest(n_trees=300, seed=0, n_jobs=-1)  # doctest: +SKIP
    """
    forest: ProbabilisticClassifier = RandomForestClassifier(
        n_estimators=n_trees, min_samples_leaf=5, random_state=seed, n_jobs=n_jobs
    )
    return forest


def monotonic_constraints(risk_direction: Mapping[str, int]) -> list[int]:
    """Risk direction of each feature in contract order, as HistGradientBoosting expects.

    >>> from ordem_tpk.dataset.schema import TPK_RISK_DIRECTION
    >>> len(monotonic_constraints(TPK_RISK_DIRECTION)) == len(FEATURE_COLUMNS)
    True
    """
    return [risk_direction[column] for column in FEATURE_COLUMNS]


def build_boosting(seed: int, risk_direction: Mapping[str, int]) -> HistGradientBoostingClassifier:
    """Gradient boosting constrained to push risk along ``risk_direction`` per feature.

    Each label has its own map (``RISK_DIRECTION_BY_LABEL``): a bigger party lowers TPK
    risk but not necessarily the risk that someone dies.

    Early stopping is off: scikit-learn's ``"auto"`` turns it on above 10,000 rows and
    then holds out a random, ungrouped slice, so copies of one encounter would sit on
    both sides of it. Capacity comes from the grid (``max_iter`` among it) instead.

    >>> from ordem_tpk.dataset.schema import TPK_RISK_DIRECTION
    >>> build_boosting(seed=0, risk_direction=TPK_RISK_DIRECTION).monotonic_cst[:2]
    [-1, -1]
    """
    return HistGradientBoostingClassifier(
        max_iter=200,
        early_stopping=False,
        monotonic_cst=monotonic_constraints(risk_direction),
        random_state=seed,
    )


@dataclass(frozen=True)
class MainModelSearch:
    """The small hyperparameter grid tried for the main model, its label's monotonic
    directions, and how to run it."""

    grid: HyperparameterGrid
    risk_direction: Mapping[str, int]
    seed: int
    n_jobs: int | None = None


@dataclass(frozen=True)
class GridPoint:
    """One grid configuration and its grouped-CV log loss across folds."""

    params: Mapping[str, float | int]
    mean_log_loss: float
    std_log_loss: float


def grid_points(cv_results: Mapping[str, Any]) -> tuple[GridPoint, ...]:
    """Every configuration of a ``GridSearchCV.cv_results_``, best (lowest log loss) first.

    >>> grid_points({"params": [{"a": 1}], "mean_test_score": [-0.3], "std_test_score": [0.01]})
    (GridPoint(params={'a': 1}, mean_log_loss=0.3, std_log_loss=0.01),)
    """
    points = (
        GridPoint(params=dict(params), mean_log_loss=-float(mean), std_log_loss=float(std))
        for params, mean, std in zip(
            cv_results["params"],
            cv_results["mean_test_score"],
            cv_results["std_test_score"],
            strict=True,
        )
    )
    return tuple(sorted(points, key=lambda point: point.mean_log_loss))


@dataclass(frozen=True)
class MainModel:
    """The product model for one label.

    ``calibrated`` gives the probabilities and is ``booster`` itself: an isotonic map on top
    changed no error against the Monte Carlo sets (docs/relatorio.md), so the booster's own
    probabilities ship and SHAP decomposes exactly what the GM reads. The name stays for
    the callers and the report key ``boosting_calibrated``. ``grid`` is the whole CV table
    behind ``best_params``; empty in predictors saved before it was kept.
    """

    calibrated: ProbabilisticClassifier
    booster: HistGradientBoostingClassifier
    best_params: Mapping[str, float | int]
    grid: tuple[GridPoint, ...] = ()


def fit_main_model(
    features: pd.DataFrame,
    labels: pd.Series,
    folds: FoldIndices,
    search: MainModelSearch,
    combats: pd.Series | None = None,
) -> MainModel:
    """Pick hyperparameters by grouped-CV log loss, then fit one booster on all ``features``.

    ``combats`` weighs each row as that many combats, in the fit and in the CV log loss alike;
    scikit-learn only hands the weight to the scorer through metadata routing.
    >>> search = MainModelSearch(grid, TPK_RISK_DIRECTION, seed=0)  # doctest: +SKIP
    >>> fit_main_model(features, labels, folds, search, combats)  # doctest: +SKIP
    """
    weights = None if combats is None else combats.to_numpy()
    with config_context(enable_metadata_routing=True):
        unfitted = build_boosting(search.seed, search.risk_direction)
        grid_search = GridSearchCV(
            unfitted.set_fit_request(sample_weight=True),
            dict(search.grid),
            scoring=get_scorer("neg_log_loss").set_score_request(sample_weight=True),
            cv=folds,
            n_jobs=search.n_jobs,
        ).fit(features, labels, sample_weight=weights)
    booster: HistGradientBoostingClassifier = grid_search.best_estimator_
    return MainModel(
        calibrated=booster,
        booster=booster,
        best_params=dict(grid_search.best_params_),
        grid=grid_points(grid_search.cv_results_),
    )
