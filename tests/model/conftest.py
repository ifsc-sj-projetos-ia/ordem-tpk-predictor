"""Model fixtures trained once per session on synthetic encounters, to keep tests fast."""

import pytest

from ordem_tpk.model.predictor import TpkPredictor
from ordem_tpk.model.training import TrainedSurrogate, TrainingConfig, train_surrogate
from tests.model.synthetic import synthetic_dataset, synthetic_reference

SMALL_CONFIG = TrainingConfig(
    seed=0,
    test_fraction=0.25,
    n_folds=3,
    boosting_grid={"learning_rate": [0.1], "max_iter": [40]},
    forest_trees=20,
    n_jobs=None,
)


@pytest.fixture(scope="session")
def small_training() -> TrainedSurrogate:
    combats = synthetic_dataset(n_encounters=200, combats_per_encounter=3, seed=31)
    reference = synthetic_reference(n_encounters=60, seed=32)
    return train_surrogate(combats, SMALL_CONFIG, reference)


@pytest.fixture(scope="session")
def small_predictor(small_training: TrainedSurrogate) -> TpkPredictor:
    return small_training.predictor
