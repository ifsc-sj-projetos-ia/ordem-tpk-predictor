"""Candidate models for one label: the rulebook baseline, two references and the main model.

All of them take the feature columns of the dataset contract as a DataFrame, so every
model sees features by name and none depends on column order.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Protocol

import numpy as np
import numpy.typing as npt
import pandas as pd
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from ordem_tpk.dataset.schema import FEATURE_COLUMNS, TPK_RISK_DIRECTION
from ordem_tpk.model.splitting import FoldIndices

# The rulebook p. 177 balances an encounter by summed VD over summed NEX; it is the one
# number a GM computes today, so the baseline sees nothing else.
RULEBOOK_FEATURE = "challenge_to_nex_ratio"

type HyperparameterGrid = Mapping[str, Sequence[float | int]]


class ProbabilisticClassifier(Protocol):
    """The slice of the scikit-learn classifier interface this project relies on."""

    def fit(self, features: pd.DataFrame, labels: pd.Series) -> object: ...

    def predict_proba(self, features: pd.DataFrame) -> npt.NDArray[np.float64]: ...


def require_columns(frame: pd.DataFrame, columns: Sequence[str]) -> None:
    """Raise naming every column of ``columns`` that ``frame`` lacks.

    >>> require_columns(pd.DataFrame({"tpk": [1]}), ["tpk", "encounter_id"])
    Traceback (most recent call last):
    ValueError: frame lacks columns ['encounter_id']; expected all of ['tpk', 'encounter_id']
    """
    missing = [column for column in columns if column not in frame.columns]
    if missing:
        raise ValueError(f"frame lacks columns {missing}; expected all of {list(columns)}")


def feature_matrix(frame: pd.DataFrame) -> pd.DataFrame:
    """The contract's feature columns of ``frame``, in contract order.

    >>> list(feature_matrix(frame).columns) == list(FEATURE_COLUMNS)  # doctest: +SKIP
    True
    """
    require_columns(frame, FEATURE_COLUMNS)
    return frame.loc[:, list(FEATURE_COLUMNS)]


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


def monotonic_constraints() -> list[int]:
    """Risk direction of each feature in contract order, as HistGradientBoosting expects.

    >>> len(monotonic_constraints()) == len(FEATURE_COLUMNS)
    True
    """
    return [TPK_RISK_DIRECTION[column] for column in FEATURE_COLUMNS]


def build_boosting(seed: int) -> HistGradientBoostingClassifier:
    """Gradient boosting constrained so more threat never lowers risk, nor more party raises it.

    The same directions serve ``any_agent_death``: whatever makes a TPK likelier also
    makes losing one agent likelier.

    Early stopping is off: scikit-learn's ``"auto"`` turns it on above 10,000 rows and
    then holds out a random, ungrouped slice, so copies of one encounter would sit on
    both sides of it. Capacity comes from the grid (``max_iter`` among it) instead.

    >>> build_boosting(seed=0).monotonic_cst[:2]
    [-1, -1]
    """
    return HistGradientBoostingClassifier(
        max_iter=200,
        early_stopping=False,
        monotonic_cst=monotonic_constraints(),
        random_state=seed,
    )


@dataclass(frozen=True)
class MainModelSearch:
    """The small hyperparameter grid tried for the main model, and how to run it."""

    grid: HyperparameterGrid
    seed: int
    n_jobs: int | None = None


@dataclass(frozen=True)
class MainModel:
    """The product model for one label.

    ``calibrated`` gives the probabilities; ``booster`` is the very gradient boosting
    inside it, fit on the whole training set, whose log-odds the isotonic map turns into
    probabilities. SHAP explains ``booster``, so every probability is a monotone function
    of the quantity SHAP decomposes.
    """

    calibrated: ProbabilisticClassifier
    booster: HistGradientBoostingClassifier
    best_params: Mapping[str, float | int]


def fit_main_model(
    features: pd.DataFrame, labels: pd.Series, folds: FoldIndices, search: MainModelSearch
) -> MainModel:
    """Pick hyperparameters by grouped-CV log loss, then calibrate isotonically on the same folds.

    ``ensemble=False`` fits the isotonic map on out-of-fold scores and a single booster on
    all of ``features``; the default ensemble would average one booster and one map per
    fold, and no single tree model would explain its output.

    >>> fit_main_model(features, labels, folds, MainModelSearch(grid, seed=0))  # doctest: +SKIP
    """
    grid_search = GridSearchCV(
        build_boosting(search.seed),
        dict(search.grid),
        scoring="neg_log_loss",
        cv=folds,
        n_jobs=search.n_jobs,
        refit=False,  # the calibrator below fits the one booster that ships
    ).fit(features, labels)
    calibrated = CalibratedClassifierCV(
        build_boosting(search.seed).set_params(**grid_search.best_params_),
        method="isotonic",
        cv=folds,
        ensemble=False,
    ).fit(features, labels)
    (fitted,) = calibrated.calibrated_classifiers_
    return MainModel(
        calibrated=calibrated,
        booster=fitted.estimator,
        best_params=dict(grid_search.best_params_),
    )
