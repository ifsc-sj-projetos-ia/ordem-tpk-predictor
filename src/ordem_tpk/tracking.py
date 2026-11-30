"""The experiment-tracking interface the scripts log through, and the values every run shares.

The scripts inject a tracker (``tracking_mlflow.MlflowTracker`` in practice); nothing here
imports MLflow, so the API and the demo never load it.
"""

import hashlib
from collections.abc import Iterable, Mapping
from contextlib import AbstractContextManager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

# Folders whose contents define what the simulator produces; their hash tags every run.
SIMULATOR_SOURCES: tuple[str, ...] = ("configs", "src/ordem_tpk/rules")


class Tracker(Protocol):
    """The slice of an experiment tracker this project uses.

    Inside ``run(...)`` every log goes to that run; a run opened inside another is its child.
    """

    def run(self, name: str) -> AbstractContextManager[None]: ...

    def log_params(self, params: Mapping[str, str]) -> None: ...

    def log_metrics(self, metrics: Mapping[str, float], step: int | None = None) -> None: ...

    def log_artifact(self, path: Path) -> None: ...

    def set_tags(self, tags: Mapping[str, str]) -> None: ...


@dataclass(frozen=True)
class GitState:
    """The commit a run started from and whether the working tree had uncommitted changes."""

    commit: str
    dirty: bool


def flatten_params(values: Mapping[Any, object], prefix: str = "") -> dict[str, str]:
    """Nested mappings as dotted keys and text values, the form tracker params take.

    New settings show up as new params with no code change.

    >>> flatten_params({"boundary": {"band": 0.5}, "max_nex": 99})
    {'boundary.band': '0.5', 'max_nex': '99'}
    """
    flat: dict[str, str] = {}
    for key, value in values.items():
        name = f"{prefix}{getattr(key, 'value', key)}"
        if isinstance(value, Mapping):
            flat.update(flatten_params(value, f"{name}."))
        elif isinstance(value, set | frozenset):
            flat[name] = str(sorted(value))  # set order changes between interpreter runs
        else:
            flat[name] = str(value)
    return flat


def numeric_leaves(values: Mapping[str, object], prefix: str = "") -> dict[str, float]:
    """Every number of a nested results document under its dotted path; text is skipped.

    >>> numeric_leaves({"final": {"mae": 0.1, "name": "x"}, "n": 3})
    {'final.mae': 0.1, 'n': 3.0}
    """
    flat: dict[str, float] = {}
    for key, value in values.items():
        if isinstance(value, Mapping):
            flat.update(numeric_leaves(value, f"{prefix}{key}."))
        elif isinstance(value, int | float) and not isinstance(value, bool):
            flat[f"{prefix}{key}"] = float(value)
    return flat


def files_sha256(paths: Iterable[Path], root: Path) -> str:
    """SHA-256 over the files' paths relative to ``root`` and their bytes, in path order.

    A folder stands for every file under it; bytecode caches are skipped.

    >>> files_sha256([Path("configs")], Path("."))  # doctest: +SKIP
    '3f1c...'
    """
    digest = hashlib.sha256()
    for path in sorted(_files_under(paths)):
        digest.update(path.relative_to(root).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _files_under(paths: Iterable[Path]) -> set[Path]:
    found: set[Path] = set()
    for path in paths:
        candidates = path.rglob("*") if path.is_dir() else [path]
        found.update(p for p in candidates if p.is_file() and "__pycache__" not in p.parts)
    return found


def file_sha256(path: Path) -> str:
    """SHA-256 of one file's bytes, the same digest ``sha256sum`` prints.

    >>> file_sha256(Path("data/raw/encounters.parquet"))  # doctest: +SKIP
    '9a0b...'
    """
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def provenance_tags(repo: Path, git: GitState) -> dict[str, str]:
    """Tags every run carries: the commit, the dirty flag and the simulator version.

    >>> provenance_tags(Path("."), GitState("abc", dirty=False))["git_commit"]  # doctest: +SKIP
    'abc'
    """
    return {
        "git_commit": git.commit,
        "git_dirty": str(git.dirty).lower(),
        "simulator_version": files_sha256([repo / source for source in SIMULATOR_SOURCES], repo),
    }
