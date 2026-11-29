"""Parquet adapter: writes generated rows to disk with pandas. Left out of coverage (I/O)."""

from collections.abc import Sequence
from pathlib import Path

import pandas as pd

from ordem_tpk.dataset.generate import DatasetRow


def write_rows(rows: Sequence[DatasetRow], columns: Sequence[str], path: Path) -> None:
    """Write ``rows`` to ``path`` as parquet, columns in the given order.

    ``write_rows(rows, [*FEATURE_COLUMNS, *LABEL_COLUMNS, *METADATA_COLUMNS], out)``
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame.from_records(list(rows), columns=list(columns))
    frame.to_parquet(path, index=False)
