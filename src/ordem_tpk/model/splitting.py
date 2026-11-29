"""Train/test and cross-validation splits that keep every encounter on one side.

The dataset holds several simulated combats per encounter, all with identical features
and labels drawn from the same TPK probability. A plain row split would put copies of
an encounter on both sides, so the test score would measure memorisation of encounters
the model already saw, not generalisation to new ones. Splits therefore group rows by
``encounter_id``.

They are also stratified on the label (``StratifiedGroupKFold``): TPK is a minority
outcome, and an unlucky grouped split could leave a fold with almost no positives,
which makes ROC-AUC, PR-AUC and isotonic calibration on that fold unstable.
"""

from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

GROUP_COLUMN = "encounter_id"

type RowIndex = npt.NDArray[np.intp]
type FoldIndices = list[tuple[RowIndex, RowIndex]]


@dataclass(frozen=True)
class GroupSplit:
    """Positional row indices of the train and test sides."""

    train: RowIndex
    test: RowIndex


def grouped_folds(frame: pd.DataFrame, *, label: str, n_folds: int, seed: int) -> FoldIndices:
    """Stratified folds over whole encounters, as (train, validation) positional indices.

    The list can be passed as ``cv=`` to any scikit-learn search or calibrator.

    >>> folds = grouped_folds(frame, label="tpk", n_folds=3, seed=0)  # doctest: +SKIP
    >>> len(folds)  # doctest: +SKIP
    3
    """
    if GROUP_COLUMN not in frame.columns:
        raise ValueError(
            f"grouped split needs a {GROUP_COLUMN!r} column, got {list(frame.columns)}"
        )
    splitter = StratifiedGroupKFold(n_splits=n_folds, shuffle=True, random_state=seed)
    splits = splitter.split(frame, frame[label], groups=frame[GROUP_COLUMN])
    return [(np.asarray(train), np.asarray(held_out)) for train, held_out in splits]


def split_by_encounter(
    frame: pd.DataFrame, *, label: str, test_fraction: float, seed: int
) -> GroupSplit:
    """Hold out roughly ``test_fraction`` of the encounters as the test set.

    The fraction is rounded to one fold of ``round(1 / test_fraction)`` stratified folds.

    >>> split = split_by_encounter(frame, label="tpk", test_fraction=0.2, seed=0)  # doctest: +SKIP
    """
    if not 0.0 < test_fraction <= 0.5:  # noqa: PLR2004 - a test side above half is a mistake
        raise ValueError(f"test_fraction must be in (0, 0.5], got {test_fraction}")
    folds = grouped_folds(frame, label=label, n_folds=round(1 / test_fraction), seed=seed)
    train, test = folds[0]
    return GroupSplit(train=train, test=test)
