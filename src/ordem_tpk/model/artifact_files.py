"""File I/O adapter for trained models and reports: joblib, JSON and parquet.

Kept thin and out of coverage (see pyproject.toml); everything it reads or writes is
built and checked by covered code.
"""

import json
from pathlib import Path

import joblib
import pandas as pd


def dump_object(value: object, path: Path) -> None:
    """Pickle ``value`` with joblib, creating parent folders.

    >>> dump_object(predictor, Path("models/tpk_predictor.joblib"))  # doctest: +SKIP
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(value, path)


def load_object(path: Path) -> object:
    """Unpickle a joblib file. Only load files this project wrote: unpickling runs code.

    >>> load_object(Path("models/tpk_predictor.joblib"))  # doctest: +SKIP
    """
    loaded: object = joblib.load(path)
    return loaded


def write_json(document: object, path: Path) -> None:
    """Write ``document`` as indented UTF-8 JSON, creating parent folders.

    >>> write_json({"tpk": {}}, Path("reports/metrics.json"))  # doctest: +SKIP
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2, ensure_ascii=False), encoding="utf-8")


def read_parquet(path: Path) -> pd.DataFrame:
    """Read a parquet table.

    >>> read_parquet(Path("data/raw/combats.parquet"))  # doctest: +SKIP
    """
    return pd.read_parquet(path)
