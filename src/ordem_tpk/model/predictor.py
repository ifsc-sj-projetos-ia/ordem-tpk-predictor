"""The demo's single entry point: encounter features in, TPK and death risk out.

Holds the main model of each label; SHAP explains the TPK one.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Self

import numpy as np
import numpy.typing as npt
import pandas as pd
from threadpoolctl import threadpool_limits  # type: ignore[import-untyped]

from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.model.artifact_files import dump_object, load_object
from ordem_tpk.model.columns import feature_matrix
from ordem_tpk.model.estimators import MainModel, positive_probability
from ordem_tpk.model.explanation import BoostingExplainer, FeatureContribution, top_contributions
from ordem_tpk.model.ood import OodDetector
from ordem_tpk.model.trajectory import DEFAULT_TRAJECTORY_POINTS, staged_positive_probability
from ordem_tpk.model.tree_paths import TreePath, sampled_tree_paths

DEFAULT_TOP_FACTORS = 3
# A surrogate trained on finitely many simulated combats cannot back "impossible" or
# "certain", and the GM would read it that way; 0 and 1 also make log-odds infinite.
# Half a percent: the Monte Carlo reference (500 runs per encounter) cannot tell rarer apart.
PROBABILITY_BOUNDS = (0.005, 0.995)


@dataclass(frozen=True)
class Prediction:
    """Risk of one encounter and the features that drive its TPK risk (SHAP, log-odds).

    Both probabilities lie in ``PROBABILITY_BOUNDS``, never exactly 0 or 1, and
    ``p_any_death >= p_tpk``, since a TPK kills every agent.
    """

    p_tpk: float
    p_any_death: float
    # Every feature's SHAP contribution, largest magnitude first.
    contributions: list[FeatureContribution]
    # SHAP expected value of the booster: where the contributions start (log-odds).
    base_log_odds: float
    top_k: int = DEFAULT_TOP_FACTORS

    @property
    def top_factors(self) -> list[FeatureContribution]:
        """The ``top_k`` contributions that move this encounter's risk the most."""
        return self.contributions[: self.top_k]

    @property
    def raw_p_tpk(self) -> float:
        """The booster's own TPK probability before clipping: sigmoid of base plus every SHAP."""
        log_odds = self.base_log_odds + sum(value for _, value in self.contributions)
        return 1.0 / (1.0 + math.exp(-log_odds))


def encounter_frame(features: Mapping[str, float]) -> pd.DataFrame:
    """One-row frame in contract order, rejecting missing or unknown keys and NaN or inf.

    >>> encounter_frame({"party_size": 4})  # doctest: +SKIP
    ValueError: features missing [...]
    """
    return pd.DataFrame([contract_row(features)])


def contract_row(features: Mapping[str, float]) -> dict[str, float]:
    """Every contract feature as a float, in contract order; ValueError as ``encounter_frame``.

    >>> contract_row({"party_size": 4})  # doctest: +SKIP
    ValueError: features missing [...]
    """
    missing = sorted(set(FEATURE_COLUMNS) - set(features))
    extra = sorted(set(features) - set(FEATURE_COLUMNS))
    if missing or extra:
        raise ValueError(
            f"features missing {missing} and unexpected {extra}; "
            f"expected exactly the keys {list(FEATURE_COLUMNS)}"
        )
    values = {column: float(features[column]) for column in FEATURE_COLUMNS}
    non_finite = {column: value for column, value in values.items() if not math.isfinite(value)}
    if non_finite:
        raise ValueError(f"features {non_finite} are not finite; expected a finite number each")
    return values


def bounded(probabilities: npt.NDArray[np.float64]) -> npt.NDArray[np.float64]:
    """Clip probabilities into ``PROBABILITY_BOUNDS``.

    >>> bounded(np.array([0.0, 0.5, 1.0])).tolist()
    [0.005, 0.5, 0.995]
    """
    return np.clip(probabilities, *PROBABILITY_BOUNDS)


class TpkPredictor:
    """Trained surrogate for TPK and any-agent-death probability.

    >>> predictor = TpkPredictor.load(Path("models/tpk_predictor.joblib"))  # doctest: +SKIP
    >>> predictor.predict(features).p_tpk  # doctest: +SKIP
    0.27
    """

    def __init__(
        self,
        tpk: MainModel,
        any_death: MainModel,
        top_k: int = DEFAULT_TOP_FACTORS,
        ood: OodDetector | None = None,
    ) -> None:
        self.tpk = tpk
        self.any_death = any_death
        self.top_k = top_k
        self.ood = ood
        self._explainer: BoostingExplainer | None = None

    def __getstate__(self) -> dict[str, object]:
        # The SHAP explainer is rebuilt on demand rather than pickled with the models.
        return {**self.__dict__, "_explainer": None}

    @property
    def explainer(self) -> BoostingExplainer:
        """Tree SHAP over the TPK booster, built on first use."""
        if self._explainer is None:
            self._explainer = BoostingExplainer(self.tpk.booster)
        return self._explainer

    def probabilities(self, frame: pd.DataFrame) -> dict[str, npt.NDArray[np.float64]]:
        """Probabilities per label for each row of ``frame``, clipped to the bounds.

        scikit-learn's boosting starts every OpenMP thread even for one row: 13 s per
        prediction on 12 threads against 0.05 s on one (WSL2, 2026-11-29). The demo predicts
        a handful of rows at a time, so one thread is always the faster choice.
        """
        features = feature_matrix(frame)
        with threadpool_limits(limits=1, user_api="openmp"):
            tpk = bounded(positive_probability(self.tpk.calibrated, features))
            any_death = bounded(positive_probability(self.any_death.calibrated, features))
        # The labels nest (a TPK is also a death), but the two models are fit apart and
        # can cross; the death risk is never below the TPK risk.
        return {"tpk": tpk, "any_agent_death": np.maximum(any_death, tpk)}

    def predict(self, features: Mapping[str, float]) -> Prediction:
        """Risk of one encounter given every contract feature by name."""
        encounter = encounter_frame(features)
        risk = self.probabilities(encounter)
        return Prediction(
            p_tpk=float(risk["tpk"][0]),
            p_any_death=float(risk["any_agent_death"][0]),
            contributions=self._contributions(encounter),
            base_log_odds=self.explainer.base_log_odds,
            top_k=self.top_k,
        )

    def predict_many(self, encounters: Sequence[Mapping[str, float]]) -> list[tuple[float, float]]:
        """``(p_tpk, p_any_death)`` of each encounter, scored in one batch and without SHAP.

        One call for a whole sweep: the per-call overhead of the models, not the
        row count, dominates a handful of rows.
        ``predictor.predict_many([easy, hard])[1][0] > predictor.predict_many([easy, hard])[0][0]``
        """
        risk = self.probabilities(pd.DataFrame([contract_row(row) for row in encounters]))
        return list(zip(risk["tpk"].tolist(), risk["any_agent_death"].tolist(), strict=True))

    def ood_score(self, features: Mapping[str, float]) -> float | None:
        """How far the encounter is from training (``model.ood``): above 1 is out of it.

        None when the artifact predates the detector, so the caller falls back to its own rule.
        ``predictor.ood_score(features) > 1`` means trust Monte Carlo over the model here.
        """
        # Artifacts pickled before the detector existed lack the attribute altogether.
        detector = self.__dict__.get("ood")
        if detector is None:
            return None
        return float(detector.scores(encounter_frame(features))[0])

    def tpk_trajectory(
        self, features: Mapping[str, float], points: int = DEFAULT_TRAJECTORY_POINTS
    ) -> list[tuple[int, float]]:
        """``(trees, p_tpk)`` as the TPK booster's trees are added, clipped like ``predict``.

        The last point is the full ensemble, so it equals ``predict(features).p_tpk``.
        ``predictor.tpk_trajectory(features)[-1][1] == predictor.predict(features).p_tpk``
        """
        row = feature_matrix(encounter_frame(features))
        with threadpool_limits(limits=1, user_api="openmp"):
            stages = staged_positive_probability(self.tpk.booster, row, points)
        clipped = bounded(np.array([p for _, p in stages]))
        return [(trees, float(p)) for (trees, _), p in zip(stages, clipped, strict=True)]

    def tpk_tree_paths(self, features: Mapping[str, float]) -> list[TreePath]:
        """The encounter's route down a few of the TPK booster's trees (``model.tree_paths``).

        ``predictor.tpk_tree_paths(features)[0].tree == 1``
        """
        return sampled_tree_paths(self.tpk.booster, feature_matrix(encounter_frame(features)))

    def _contributions(self, encounter: pd.DataFrame) -> list[FeatureContribution]:
        # SHAP walks the same booster; one OpenMP thread for the same reason as above.
        # One SHAP pass yields every feature, so ranking all of them costs no more than k.
        with threadpool_limits(limits=1, user_api="openmp"):
            return top_contributions(self.explainer, encounter, len(encounter.columns))

    def save(self, path: Path) -> None:
        """Write the predictor to a joblib file."""
        dump_object(self, path)

    @classmethod
    def load(cls, path: Path) -> Self:
        """Read a predictor written by :meth:`save`; only load files this project wrote."""
        loaded = load_object(path)
        if not isinstance(loaded, cls):
            raise TypeError(f"{path} holds a {type(loaded).__name__}, expected {cls.__name__}")
        return loaded
