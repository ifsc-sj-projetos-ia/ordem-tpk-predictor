"""A dataset generation is recorded as one run with its settings, counts and digest."""

from dataclasses import replace
from pathlib import Path

from ordem_tpk.dataset.generation_tracking import (
    GenerationRecord,
    log_generation,
    nex_band,
    tpk_rate_by_nex_band,
)
from ordem_tpk.dataset.settings import BoundarySampling
from ordem_tpk.tracking import file_sha256
from tests.fakes import RecordingTracker
from tests.tiny_catalog import tiny_settings

ROWS = [
    {"nex_mean": 5.0, "tpk": 1.0},
    {"nex_mean": 15.0, "tpk": 0.0},
    {"nex_mean": 99.0, "tpk": 0.0},
]


def record(tmp_path: Path) -> GenerationRecord:
    out = tmp_path / "rows.parquet"
    out.write_bytes(b"rows")
    settings = replace(tiny_settings(), boundary=BoundarySampling(0.5, 0.2))
    return GenerationRecord("training", {"n": 3, "seed": 0}, settings, ROWS, 1.5, out)


def test_nex_bands_are_twenty_wide() -> None:
    assert [nex_band(nex) for nex in (0, 19.9, 20, 99)] == [
        "nex_00_19",
        "nex_00_19",
        "nex_20_39",
        "nex_80_99",
    ]


def test_monte_carlo_sets_use_their_estimated_probability() -> None:
    rates = tpk_rate_by_nex_band([{"nex_mean": 50.0, "p_tpk_mc": 0.25}])
    assert rates == {"tpk_rate": 0.25, "tpk_rate.nex_40_59": 0.25}


def test_no_rows_give_no_rates() -> None:
    assert tpk_rate_by_nex_band([]) == {}


def test_generation_logs_arguments_settings_counts_and_digest(tmp_path: Path) -> None:
    tracker = RecordingTracker()
    log_generation(tracker, record(tmp_path))
    run = tracker.named("training")
    assert run.params["arguments.n"] == "3"
    assert run.params["sampling.boundary.max_abs_log_rounds_ratio"] == "0.5"
    assert run.params["sampling.max_nex"] == str(tiny_settings().max_nex)
    assert run.metric("rows") == 3
    assert run.metric("elapsed_seconds") == 1.5
    assert run.metric("tpk_rate.nex_00_19") == 0.5
    assert run.metric("tpk_rate.nex_80_99") == 0.0
    assert run.tags == {"dataset_sha256": file_sha256(tmp_path / "rows.parquet")}
