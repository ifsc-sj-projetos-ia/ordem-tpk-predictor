"""MLflow adapter for :class:`ordem_tpk.tracking.Tracker`, plus the git state runs are tagged with.

Kept thin and out of coverage (see pyproject.toml): it only forwards calls to MLflow and git.
The store is ``mlflow.db`` (SQLite) with artifacts under ``mlruns/`` at the repo root, unless
``MLFLOW_TRACKING_URI`` points elsewhere.
"""

import os
import subprocess
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path

import mlflow

from ordem_tpk.tracking import GitState, provenance_tags

REPO = Path(__file__).parents[2]


class MlflowTracker:
    """Logs to one MLflow experiment; every run it opens carries ``tags``.

    >>> tracker = MlflowTracker("training", REPO)  # doctest: +SKIP
    >>> with tracker.run("train"): tracker.log_metrics({"auc": 0.9})  # doctest: +SKIP
    """

    def __init__(self, experiment: str, repo: Path = REPO) -> None:
        self._tags = provenance_tags(repo, read_git_state(repo))
        if "MLFLOW_TRACKING_URI" in os.environ:
            mlflow.set_experiment(experiment)
            return
        mlflow.set_tracking_uri(f"sqlite:///{repo / 'mlflow.db'}")
        if mlflow.get_experiment_by_name(experiment) is None:
            mlflow.create_experiment(experiment, (repo / "mlruns" / experiment).as_uri())
        mlflow.set_experiment(experiment)

    @contextmanager
    def run(self, name: str) -> Iterator[None]:
        nested = mlflow.active_run() is not None
        with mlflow.start_run(run_name=name, nested=nested, tags=self._tags):
            yield

    def log_params(self, params: Mapping[str, str]) -> None:
        mlflow.log_params(dict(params))

    def log_metrics(self, metrics: Mapping[str, float], step: int | None = None) -> None:
        mlflow.log_metrics(dict(metrics), step=step)

    def log_artifact(self, path: Path) -> None:
        mlflow.log_artifact(str(path))

    def set_tags(self, tags: Mapping[str, str]) -> None:
        mlflow.set_tags(dict(tags))


def read_git_state(repo: Path) -> GitState:
    """HEAD's SHA and whether ``git status`` lists any change; "unknown" outside a checkout."""
    try:
        commit = _git(repo, "rev-parse", "HEAD").strip()
        dirty = bool(_git(repo, "status", "--porcelain").strip())
    except (OSError, subprocess.CalledProcessError):
        return GitState(commit="unknown", dirty=True)
    return GitState(commit=commit, dirty=dirty)


def _git(repo: Path, *arguments: str) -> str:
    return subprocess.run(
        ["git", *arguments], cwd=repo, capture_output=True, text=True, check=True
    ).stdout
