"""A training run is recorded as one parent run and one child run per model."""

from dataclasses import replace
from pathlib import Path

from ordem_tpk.model.training import TrainedSurrogate
from ordem_tpk.model.training_tracking import TrainingFiles, log_training, model_metrics
from ordem_tpk.tracking import file_sha256
from tests.fakes import RecordingTracker
from tests.model.conftest import SMALL_CONFIG

MODELS = ["rulebook", "logistic", "random_forest", "boosting_calibrated"]


def files_in(folder: Path, reference: bool = True) -> TrainingFiles:
    for name in ("combats.parquet", "reference.parquet", "metrics.json", "model.joblib"):
        (folder / name).write_bytes(name.encode())
    return TrainingFiles(
        dataset=folder / "combats.parquet",
        reference=folder / "reference.parquet" if reference else None,
        catalog_source="configs/generic_threats.yaml",
        artifacts=[folder / "metrics.json", folder / "model.joblib"],
    )


def logged(trained: TrainedSurrogate, files: TrainingFiles) -> RecordingTracker:
    tracker = RecordingTracker()
    log_training(tracker, trained, SMALL_CONFIG, files)
    return tracker


def test_one_child_run_per_model_under_the_training_run(
    small_training: TrainedSurrogate, tmp_path: Path
) -> None:
    tracker = logged(small_training, files_in(tmp_path))
    assert [(run.name, run.parent) for run in tracker.runs] == [
        ("train", None),
        *((model, "train") for model in MODELS),
    ]


def test_parent_logs_recipe_digests_and_files(
    small_training: TrainedSurrogate, tmp_path: Path
) -> None:
    files = files_in(tmp_path)
    parent = logged(small_training, files).named("train")
    assert parent.params["config.seed"] == "0"
    assert parent.params["config.boosting_grid.max_iter"] == "[40]"
    assert parent.params["config.forest_trees"] == "20"
    assert parent.params["monotonic_cst.tpk.threat_count"] == "1"
    assert parent.params["features"].startswith("party_size,nex_mean,")
    assert parent.params["catalog_source"] == "configs/generic_threats.yaml"
    assert parent.tags == {
        "dataset_sha256": file_sha256(files.dataset),
        "reference_sha256": file_sha256(tmp_path / "reference.parquet"),
    }
    assert parent.metric("test_encounters") == small_training.report.test_encounters
    assert parent.artifacts == list(files.artifacts)


def test_each_model_logs_its_hyperparameters_and_scores_for_both_labels(
    small_training: TrainedSurrogate, tmp_path: Path
) -> None:
    tracker = logged(small_training, files_in(tmp_path))
    boosting, forest = tracker.named("boosting_calibrated"), tracker.named("random_forest")
    assert boosting.params["tpk.max_iter"] == "40"
    assert boosting.params["tpk.monotonic_cst"].startswith("[")
    assert forest.params["any_agent_death.n_estimators"] == "20"
    assert tracker.named("logistic").params["tpk.logisticregression__max_iter"] == "1000"
    expected = small_training.report.labels["tpk"]
    assert forest.metric("tpk.brier") == expected.test_metrics["random_forest"].brier
    assert forest.metric("any_agent_death.mae_vs_mc") > 0
    assert forest.metric("tpk.equivalent_simulations") >= 1
    assert {"tpk.roc_auc", "tpk.pr_auc", "tpk.log_loss"} <= {key for key, _, _ in forest.metrics}


def test_without_a_reference_set_only_the_dataset_is_hashed(
    small_training: TrainedSurrogate, tmp_path: Path
) -> None:
    parent = logged(small_training, files_in(tmp_path, reference=False)).named("train")
    assert set(parent.tags) == {"dataset_sha256"}


def test_without_monte_carlo_errors_no_gap_is_logged(small_training: TrainedSurrogate) -> None:
    report = small_training.report
    labels = {name: replace(scores, reference_error={}) for name, scores in report.labels.items()}
    trained = replace(small_training, report=replace(report, labels=labels))
    assert not [key for key in model_metrics(trained, "rulebook") if key.endswith("mae_vs_mc")]
