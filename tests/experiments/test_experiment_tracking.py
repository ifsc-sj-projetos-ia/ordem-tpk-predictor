"""Experiments are recorded as a parent run with the reports and a child per experiment."""

from pathlib import Path

from ordem_tpk.experiments.experiment_tracking import log_report, log_rf17_experiments
from ordem_tpk.experiments.runs import RunScore
from tests.fakes import RecordingTracker


def score(experiment: str, variant: str, seed: int, train_rows: int) -> RunScore:
    return RunScore(experiment, variant, seed, train_rows, "main", 0.8, 0.5, 0.1, 0.3, 0.05)


SCORES = {
    "learning_curve": [score("learning_curve", f"{n} rows", 0, n) for n in (100, 400)],
    "ablation": [score("ablation", "all_features", 0, 400)],
    "stability": [score("stability", f"seed {s}", s, 400) for s in (0, 1)],
}


def test_rf17_experiments_are_children_tagged_with_their_name() -> None:
    tracker = RecordingTracker()
    log_rf17_experiments(tracker, SCORES, [Path("summary.md"), Path("summary.json")])
    assert [(run.name, run.parent) for run in tracker.runs] == [
        ("experiments", None),
        ("learning_curve", "experiments"),
        ("ablation", "experiments"),
        ("stability", "experiments"),
    ]
    assert tracker.named("experiments").artifacts == [Path("summary.md"), Path("summary.json")]
    assert all(run.tags == {"experiment": run.name} for run in tracker.runs[1:])


def test_learning_curve_points_are_steps_by_training_rows() -> None:
    tracker = RecordingTracker()
    log_rf17_experiments(tracker, SCORES, [])
    curve = tracker.named("learning_curve").metrics
    assert [step for key, _, step in curve if key == "main.brier"] == [100, 400]
    stability = tracker.named("stability").metrics
    assert [step for key, _, step in stability if key == "main.roc_auc"] == [0, 1]
    assert tracker.named("ablation").metric("all_features.main.reference_mae") == 0.05


def test_report_sections_become_children_and_the_rest_params() -> None:
    tracker = RecordingTracker()
    results = {
        "vd_drop": {"all_features": {"main": {"brier": 0.1}}},
        "held_out_threats": ["a", "b"],
    }
    log_report(tracker, "generalization", results, [Path("generalization.md")])
    parent, child = tracker.named("generalization"), tracker.named("vd_drop")
    assert parent.params == {"held_out_threats": "['a', 'b']"}
    assert parent.artifacts == [Path("generalization.md")]
    assert child.parent == "generalization"
    assert child.tags == {"experiment": "generalization"}
    assert child.metric("all_features.main.brier") == 0.1
