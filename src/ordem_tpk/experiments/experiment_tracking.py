"""Record experiments in the injected tracker: a parent run with the reports, a child per
experiment tagged with its name.

The RF17 experiments log their scores per model (the learning curve and the seeds as steps);
the evaluation and generalization scripts hand over their JSON results, whose numbers are
logged under their dotted paths.
"""

from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

from ordem_tpk.experiments.runs import RunScore
from ordem_tpk.experiments.summary import METRIC_NAMES
from ordem_tpk.tracking import Tracker, flatten_params, numeric_leaves


def score_metrics(score: RunScore, prefix: str = "") -> dict[str, float]:
    """The metrics of one score keyed ``<prefix><model>.<metric>``.

    >>> score_metrics(score)["main.brier"]  # doctest: +SKIP
    0.12
    """
    return {f"{prefix}{score.model}.{name}": getattr(score, name) for name in METRIC_NAMES}


def log_artifacts(tracker: Tracker, paths: Iterable[Path]) -> None:
    """Attach every file in ``paths`` to the open run."""
    for path in paths:
        tracker.log_artifact(path)


def log_stepped_scores(tracker: Tracker, name: str, scores: Sequence[RunScore], step: str) -> None:
    """A child run for one experiment whose variants are steps (``train_rows`` or ``seed``)."""
    with tracker.run(name):
        tracker.set_tags({"experiment": name})
        for score in scores:
            tracker.log_metrics(score_metrics(score), step=getattr(score, step))


def log_rf17_experiments(
    tracker: Tracker,
    scores: Mapping[str, Sequence[RunScore]],
    artifacts: Sequence[Path],
) -> None:
    """Learning curve, ablation and stability as children of one ``experiments`` run.

    ``scores`` maps ``learning_curve``, ``ablation`` and ``stability`` to their rows.

    >>> log_rf17_experiments(tracker, {"ablation": rows, ...}, [summary])  # doctest: +SKIP
    """
    with tracker.run("experiments"):
        log_artifacts(tracker, artifacts)
        log_stepped_scores(tracker, "learning_curve", scores["learning_curve"], "train_rows")
        with tracker.run("ablation"):
            tracker.set_tags({"experiment": "ablation"})
            for score in scores["ablation"]:
                tracker.log_metrics(score_metrics(score, f"{score.variant}."))
        log_stepped_scores(tracker, "stability", scores["stability"], "seed")


def log_report(
    tracker: Tracker, name: str, results: Mapping[str, object], artifacts: Sequence[Path]
) -> None:
    """A run per report with its files; a child per top-level section with its numbers.

    Top-level values that are not sections (a list of threats, a flag) become params.

    >>> log_report(tracker, "generalization", results, [report_md])  # doctest: +SKIP
    """
    sections = {key: value for key, value in results.items() if isinstance(value, Mapping)}
    settings = {key: value for key, value in results.items() if key not in sections}
    with tracker.run(name):
        tracker.set_tags({"experiment": name})
        tracker.log_params(flatten_params(settings))
        log_artifacts(tracker, artifacts)
        for section, values in sections.items():
            with tracker.run(section):
                tracker.set_tags({"experiment": name})
                tracker.log_metrics(numeric_leaves(values))
