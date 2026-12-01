import numpy as np
import pytest

from ordem_tpk.dataset.schema import FEATURE_COLUMNS, LABEL_COLUMNS
from ordem_tpk.model.training import (
    MAIN_MODEL_NAME,
    REFERENCE_PROBABILITY_COLUMNS,
    TrainedSurrogate,
    combat_counts,
    train_surrogate,
)
from tests.model.conftest import SMALL_CONFIG
from tests.model.synthetic import synthetic_dataset, synthetic_reference

MODEL_NAMES = {"rulebook", "logistic", "random_forest", MAIN_MODEL_NAME}


def test_every_label_reports_every_model(small_training: TrainedSurrogate) -> None:
    labels = small_training.report.labels
    assert set(labels) == set(LABEL_COLUMNS)
    for label_report in labels.values():
        assert set(label_report.test_metrics) == MODEL_NAMES
        assert set(label_report.reference_error) == MODEL_NAMES
        assert set(label_report.equivalent_simulations) == MODEL_NAMES


def test_a_closer_model_is_worth_more_simulations(small_training: TrainedSurrogate) -> None:
    tpk = small_training.report.labels["tpk"]
    ranked = sorted(tpk.reference_error, key=tpk.reference_error.__getitem__)
    worth = [tpk.equivalent_simulations[name] for name in ranked]
    assert worth == sorted(worth, reverse=True)
    assert worth[0] > 1


def test_reference_without_simulation_counts_is_rejected() -> None:
    combats = synthetic_dataset(n_encounters=20, combats_per_encounter=2, seed=59)
    reference = synthetic_reference(5, seed=60).drop(columns="simulations")
    with pytest.raises(ValueError, match="simulations"):
        train_surrogate(combats, SMALL_CONFIG, reference)


def test_split_sizes_follow_the_test_fraction(small_training: TrainedSurrogate) -> None:
    report = small_training.report
    assert (report.train_encounters, report.test_encounters) == (150, 50)


def test_main_model_recovers_the_planted_risk(small_training: TrainedSurrogate) -> None:
    tpk = small_training.report.labels["tpk"]
    assert tpk.test_metrics[MAIN_MODEL_NAME].roc_auc > 0.75
    assert tpk.reference_error[MAIN_MODEL_NAME] < 0.2


def test_global_importance_ranks_every_feature(small_training: TrainedSurrogate) -> None:
    importance = small_training.report.labels["tpk"].global_importance
    assert set(importance) == set(FEATURE_COLUMNS)
    assert next(iter(importance)) == "challenge_to_nex_ratio"


def test_best_params_come_from_the_grid(small_training: TrainedSurrogate) -> None:
    assert small_training.report.labels["any_agent_death"].best_params == {
        "learning_rate": 0.1,
        "max_iter": 40,
    }


def test_reference_is_optional() -> None:
    combats = synthetic_dataset(n_encounters=80, combats_per_encounter=2, seed=51)
    report = train_surrogate(combats, SMALL_CONFIG).report
    assert report.labels["tpk"].reference_error == {}


def test_missing_label_column_is_named() -> None:
    combats = synthetic_dataset(n_encounters=20, combats_per_encounter=2, seed=52)
    with pytest.raises(ValueError, match="any_agent_death"):
        train_surrogate(combats.drop(columns="any_agent_death"), SMALL_CONFIG)


def test_reference_without_monte_carlo_columns_is_rejected() -> None:
    combats = synthetic_dataset(n_encounters=20, combats_per_encounter=2, seed=53)
    reference = synthetic_reference(5, seed=54).drop(columns="p_tpk_mc")
    with pytest.raises(ValueError, match="p_tpk_mc"):
        train_surrogate(combats, SMALL_CONFIG, reference)


def test_synthetic_labels_nest_like_the_simulator() -> None:
    combats = synthetic_dataset(n_encounters=50, combats_per_encounter=2, seed=55)
    assert (combats["tpk"] <= combats["any_agent_death"]).all()


@pytest.mark.parametrize("label", LABEL_COLUMNS)
def test_main_model_is_scored_through_the_shipped_predictor(
    small_training: TrainedSurrogate, label: str
) -> None:
    # Regression: the report scored the raw calibrated model, while the demo serves clipped,
    # nested probabilities from TpkPredictor.probabilities.
    reference = synthetic_reference(n_encounters=60, seed=32)
    served = small_training.predictor.probabilities(reference)[label]
    expected = reference[REFERENCE_PROBABILITY_COLUMNS[label]]
    error = small_training.report.labels[label].reference_error[MAIN_MODEL_NAME]
    assert error == pytest.approx(float(np.abs(served - expected).mean()))


def test_reference_rows_seen_in_training_are_dropped() -> None:
    # Same seed: the reference holds exactly the dataset's encounters, so every training-side
    # encounter overlaps and only the test side is scored against Monte Carlo.
    combats = synthetic_dataset(n_encounters=80, combats_per_encounter=2, seed=56)
    reference = synthetic_reference(n_encounters=80, seed=56)
    report = train_surrogate(combats, SMALL_CONFIG, reference).report
    assert report.reference_dropped == report.train_encounters
    assert report.reference_encounters == report.test_encounters


def test_fully_seen_reference_reports_no_monte_carlo_error() -> None:
    combats = synthetic_dataset(n_encounters=80, combats_per_encounter=2, seed=57)
    report = train_surrogate(combats, SMALL_CONFIG, synthetic_reference(5, seed=58)[:0]).report
    assert report.labels["tpk"].reference_error == {}
    assert (report.reference_encounters, report.reference_dropped) == (0, 0)


def test_repeated_combats_shrink_to_one_row_per_encounter_and_outcome() -> None:
    combats = synthetic_dataset(n_encounters=30, combats_per_encounter=20, seed=61)
    counted = combat_counts(combats, "tpk")
    assert counted["combats"].sum() == len(combats)
    assert len(counted) <= 2 * 30
    assert counted.groupby(list(FEATURE_COLUMNS)).ngroups == 30
