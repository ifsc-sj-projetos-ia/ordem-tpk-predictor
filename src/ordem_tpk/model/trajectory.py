"""How the booster's TPK probability moves as its trees are added, for the page to replay.

The interface animates the real path, not a made-up easing: each point is the ensemble's
probability after its first ``trees`` trees, ending on the full model.
"""

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

DEFAULT_TRAJECTORY_POINTS = 32
# The first tree and the full ensemble, at least.
MIN_TRAJECTORY_POINTS = 2


def stage_marks(trees: int, points: int) -> list[int]:
    """Tree counts to sample, evenly spread from the first tree to the last, both included.

    >>> stage_marks(300, 4)
    [1, 101, 200, 300]
    >>> stage_marks(3, 32)
    [1, 2, 3]
    """
    if trees < 1 or points < MIN_TRAJECTORY_POINTS:
        raise ValueError(f"trees={trees}, points={points}; expected trees >= 1 and points >= 2")
    return sorted({round(mark) for mark in np.linspace(1, trees, min(points, trees))})


def staged_positive_probability(
    booster: HistGradientBoostingClassifier, row: pd.DataFrame, points: int
) -> list[tuple[int, float]]:
    """``(trees, probability)`` of the first row of ``row`` at each of ``stage_marks``.

    One ``staged_predict_proba`` pass costs about 20 ms for 300 trees on one row (WSL2,
    2026-11-30), cheap enough to ride along every prediction.
    ``staged_positive_probability(booster, row, 32)[-1][1] == booster.predict_proba(row)[0, 1]``
    """
    marks = set(stage_marks(booster.n_iter_, points))
    stages = enumerate(booster.staged_predict_proba(row), start=1)
    return [(trees, float(proba[0, 1])) for trees, proba in stages if trees in marks]
