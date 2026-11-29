"""Column checks shared by splitting, training and prediction."""

from collections.abc import Sequence

import pandas as pd

from ordem_tpk.dataset.schema import FEATURE_COLUMNS


def require_columns(frame: pd.DataFrame, columns: Sequence[str]) -> None:
    """Raise naming every column of ``columns`` that ``frame`` lacks.

    >>> require_columns(pd.DataFrame({"tpk": [1]}), ["tpk", "any_agent_death"])
    Traceback (most recent call last):
    ValueError: frame lacks columns ['any_agent_death']; expected all of ['tpk', 'any_agent_death']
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
