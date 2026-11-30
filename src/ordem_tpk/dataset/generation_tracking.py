"""Record a dataset generation in the injected tracker: settings, sizes, TPK rate by NEX band.

Every sampling setting is logged by walking the settings dataclass, so a new setting shows
up as a new param without touching this module.
"""

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from ordem_tpk.dataset.generate import DatasetRow
from ordem_tpk.dataset.settings import SamplingSettings
from ordem_tpk.tracking import Tracker, file_sha256, flatten_params

NEX_BAND_WIDTH = 20
# The training set holds one 0/1 outcome per combat; a Monte Carlo set the estimated P(TPK).
TPK_COLUMNS = ("tpk", "p_tpk_mc")


@dataclass(frozen=True)
class GenerationRecord:
    """One finished generation: its command-line arguments, settings, rows and output file."""

    name: str
    arguments: Mapping[str, object]
    settings: SamplingSettings
    rows: Sequence[DatasetRow]
    elapsed_seconds: float
    out: Path


def nex_band(nex_mean: float) -> str:
    """The NEX band a party's mean NEX falls in, as a metric-key fragment.

    >>> nex_band(45.0)
    'nex_40_59'
    """
    low = int(nex_mean // NEX_BAND_WIDTH * NEX_BAND_WIDTH)
    return f"nex_{low:02d}_{low + NEX_BAND_WIDTH - 1:02d}"


def tpk_rate_by_nex_band(rows: Sequence[DatasetRow]) -> dict[str, float]:
    """Mean TPK outcome (or Monte Carlo P(TPK)) overall and per NEX band.

    >>> tpk_rate_by_nex_band([{"nex_mean": 5.0, "tpk": 1}, {"nex_mean": 25.0, "tpk": 0}])
    {'tpk_rate': 0.5, 'tpk_rate.nex_00_19': 1.0, 'tpk_rate.nex_20_39': 0.0}
    """
    if not rows:
        return {}
    (column,) = [name for name in TPK_COLUMNS if name in rows[0]]
    by_band: dict[str, list[float]] = {}
    for row in rows:
        by_band.setdefault(nex_band(row["nex_mean"]), []).append(row[column])
    rates = {f"tpk_rate.{band}": sum(v) / len(v) for band, v in sorted(by_band.items())}
    return {"tpk_rate": sum(row[column] for row in rows) / len(rows), **rates}


def log_generation(tracker: Tracker, record: GenerationRecord) -> None:
    """One run with every argument and sampling setting, the counts and the file digest.

    >>> log_generation(MlflowTracker("dataset"), record)  # doctest: +SKIP
    """
    with tracker.run(record.name):
        tracker.set_tags({"dataset_sha256": file_sha256(record.out)})
        tracker.log_params(
            flatten_params({"arguments": record.arguments, "sampling": asdict(record.settings)})
        )
        tracker.log_metrics(
            {
                "rows": len(record.rows),
                "elapsed_seconds": record.elapsed_seconds,
                **tpk_rate_by_nex_band(record.rows),
            }
        )
