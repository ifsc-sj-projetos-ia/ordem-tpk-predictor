"""Model fixtures trained once per session on synthetic encounters, to keep tests fast."""

import pytest

from ordem_tpk.model.estimators import MainModel, MainModelSearch, feature_matrix, fit_main_model
from ordem_tpk.model.predictor import TpkPredictor
from ordem_tpk.model.splitting import grouped_folds
from tests.model.synthetic import synthetic_dataset

SMALL_GRID = {"learning_rate": [0.1]}


def fit_small_main_model(label: str) -> MainModel:
    dataset = synthetic_dataset(n_encounters=150, combats_per_encounter=3, seed=31)
    folds = grouped_folds(dataset, label=label, n_folds=3, seed=0)
    search = MainModelSearch(grid=SMALL_GRID, seed=0)
    return fit_main_model(feature_matrix(dataset), dataset[label], folds, search)


@pytest.fixture(scope="session")
def small_predictor() -> TpkPredictor:
    return TpkPredictor(fit_small_main_model("tpk"), fit_small_main_model("any_agent_death"))
