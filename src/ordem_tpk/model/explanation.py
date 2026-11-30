"""SHAP explanations of the main model, globally and for a single encounter.

SHAP explains the gradient boosting inside the calibrated model, not the isotonic map on
top: tree SHAP is exact for trees, and the map is a monotone function of that same
booster's log-odds, so it keeps the ranking SHAP explains. Contributions are therefore in
log-odds of the booster, and read as "how much this feature pushes TPK risk up (positive)
or down (negative)".
"""

from typing import cast

import numpy as np
import numpy.typing as npt
import pandas as pd
import shap
from sklearn.ensemble import HistGradientBoostingClassifier

type FeatureContribution = tuple[str, float]


class BoostingExplainer:
    """Tree SHAP over one fitted gradient boosting model.

    >>> BoostingExplainer(booster).contributions(features)  # doctest: +SKIP
    """

    def __init__(self, booster: HistGradientBoostingClassifier) -> None:
        self._explainer = shap.TreeExplainer(booster)

    def contributions(self, features: pd.DataFrame) -> npt.NDArray[np.float64]:
        """SHAP values, one row per encounter and one column per feature (log-odds)."""
        return cast(npt.NDArray[np.float64], np.asarray(self._explainer.shap_values(features)))

    @property
    def base_log_odds(self) -> float:
        """SHAP expected value: the log-odds every encounter's contributions start from."""
        # shap 0.54 gives a one-element array for a binary booster.
        return float(np.ravel(self._explainer.expected_value)[0])


def global_importance(explainer: BoostingExplainer, features: pd.DataFrame) -> dict[str, float]:
    """Mean |SHAP| per feature over ``features``, most important first.

    >>> next(iter(global_importance(explainer, test_features)))  # doctest: +SKIP
    'challenge_to_nex_ratio'
    """
    mean_magnitude = np.abs(explainer.contributions(features)).mean(axis=0)
    ranked = sorted(zip(features.columns, mean_magnitude, strict=True), key=lambda pair: -pair[1])
    return {str(name): float(value) for name, value in ranked}


def top_contributions(
    explainer: BoostingExplainer, encounter: pd.DataFrame, k: int
) -> list[FeatureContribution]:
    """The ``k`` features that move one encounter's risk the most, signed, largest first.

    Feeds the demo line "this encounter is dangerous mostly because ...".

    >>> top_contributions(explainer, one_encounter, k=3)  # doctest: +SKIP
    [('challenge_to_nex_ratio', 1.8), ('party_size', -0.4), ('threat_damage_per_round', 0.3)]
    """
    if len(encounter) != 1:
        raise ValueError(f"expected exactly one encounter row, got {len(encounter)}")
    (values,) = explainer.contributions(encounter)
    ranked = sorted(zip(encounter.columns, values, strict=True), key=lambda pair: -abs(pair[1]))
    return [(str(name), float(value)) for name, value in ranked[:k]]
