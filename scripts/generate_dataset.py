"""Simulate random encounters and write the training set or the Monte Carlo reference set.

CPU only, seeded: the same configs, seed and count give identical rows for any worker count.
Threats default to the local real catalog (livro/creatures.yaml, docs/adr/0001) when it
exists, otherwise to the versioned generic table (configs/generic_threats.yaml, ADR 0004).

Usage:
    uv run python scripts/generate_dataset.py --n 20000 --simulations 20 \
        --out data/raw/encounters.parquet
    uv run python scripts/generate_dataset.py --reference --encounters-count 300 \
        --simulations 500 --seed 1 --out data/reference/reference.parquet
    uv run python scripts/generate_dataset.py --reference --high-vd --no-boundary \
        --encounters-count 200 --simulations 1000 --seed 2 --out data/reference/high_vd.parquet
"""

import argparse
import os
import time
from dataclasses import replace
from pathlib import Path

import yaml

from ordem_tpk.catalog.files import load_catalog
from ordem_tpk.dataset.coverage import coverage_report
from ordem_tpk.dataset.generate import (
    DatasetRow,
    GenerationJob,
    generate_reference_rows,
    generate_rows,
)
from ordem_tpk.dataset.generation_tracking import GenerationRecord, log_generation
from ordem_tpk.dataset.parquet import write_rows
from ordem_tpk.dataset.sampling import sample_approximated_encounter
from ordem_tpk.dataset.schema import (
    FEATURE_COLUMNS,
    LABEL_COLUMNS,
    METADATA_COLUMNS,
    REFERENCE_LABEL_COLUMNS,
    REFERENCE_METADATA_COLUMNS,
)
from ordem_tpk.dataset.settings import SamplingSettings, parse_sampling_settings
from ordem_tpk.tracking_mlflow import MlflowTracker

REPO = Path(__file__).parents[1]
REAL_THREATS = REPO / "livro" / "creatures.yaml"
GENERIC_THREATS = REPO / "configs" / "generic_threats.yaml"


def default_threats_path() -> Path:
    """The real catalog when present locally, else the generic table.

    >>> default_threats_path().name in {"creatures.yaml", "generic_threats.yaml"}
    True
    """
    return REAL_THREATS if REAL_THREATS.exists() else GENERIC_THREATS


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Read the command line.

    >>> parse_arguments(["--n", "10"]).out
    PosixPath('data/raw/encounters.parquet')
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--threats", type=Path, default=default_threats_path())
    parser.add_argument("--rules", type=Path, default=REPO / "configs" / "rules.yaml")
    parser.add_argument("--encounters", type=Path, default=REPO / "configs" / "encounters.yaml")
    parser.add_argument("--n", type=int, default=50_000, help="encounters in the training set")
    parser.add_argument("--seed", type=int, default=0, help="base seed of the encounters")
    parser.add_argument("--workers", type=int, help="CPU processes; default all cores")
    parser.add_argument("--out", type=Path, default=Path("data/raw/encounters.parquet"))
    parser.add_argument(
        "--reference", action="store_true", help="write the Monte Carlo reference set instead"
    )
    parser.add_argument("--encounters-count", type=int, default=300, help="reference: K")
    parser.add_argument(
        "--simulations",
        type=int,
        help="combats per encounter: training default 1 (docs/adr/0021), reference default 500",
    )
    parser.add_argument(
        "--high-vd",
        action="store_true",
        help="reference: every encounter around one approximated threat (docs/adr/0011)",
    )
    parser.add_argument(
        "--no-boundary", action="store_true", help="keep every draw, off the boundary or not"
    )
    return parser.parse_args(argv)


def load_settings(rules_path: Path, encounters_path: Path) -> SamplingSettings:
    """The ``sampling:`` section of the encounters config, paired with the creation rules.

    ``load_settings(Path("configs/rules.yaml"), Path("configs/encounters.yaml")).max_nex``
    """
    rules = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
    encounters = yaml.safe_load(encounters_path.read_text(encoding="utf-8"))
    return parse_sampling_settings(encounters["sampling"], rules)


def simulate(arguments: argparse.Namespace, job: GenerationJob) -> list[DatasetRow]:
    """The rows the arguments ask for: training combats or reference encounters.

    ``simulate(parse_arguments(["--n", "100"]), job)``
    """
    if arguments.reference:
        return generate_reference_rows(
            job, arguments.encounters_count, arguments.simulations or 500, arguments.workers
        )
    return generate_rows(job, arguments.n, arguments.simulations or 1, arguments.workers)


def run_name(arguments: argparse.Namespace) -> str:
    """``high_vd``, ``reference`` or ``training``: which kind of set the arguments ask for."""
    if arguments.high_vd:
        return "high_vd"
    return "reference" if arguments.reference else "training"


def main(argv: list[str] | None = None) -> None:
    arguments = parse_arguments(argv)
    catalog = load_catalog(arguments.rules, arguments.threats, arguments.encounters)
    settings = load_settings(arguments.rules, arguments.encounters)
    job = GenerationJob(catalog, settings, arguments.seed)
    if arguments.no_boundary:
        job = replace(job, settings=replace(settings, boundary=None))
    if arguments.high_vd:
        job = replace(job, sampler=sample_approximated_encounter)
    started = time.perf_counter()
    rows = simulate(arguments, job)
    elapsed = time.perf_counter() - started
    labels, metadata = (
        (REFERENCE_LABEL_COLUMNS, REFERENCE_METADATA_COLUMNS)
        if arguments.reference
        else (LABEL_COLUMNS, METADATA_COLUMNS)
    )
    write_rows(rows, [*FEATURE_COLUMNS, *labels, *metadata], arguments.out)
    record = GenerationRecord(
        run_name(arguments), vars(arguments), job.settings, rows, elapsed, arguments.out
    )
    log_generation(MlflowTracker("dataset"), record)
    workers = arguments.workers or os.cpu_count()
    print(f"threats: {arguments.threats}")
    print(f"rows:    {len(rows)} in {elapsed:.1f}s with {workers} workers")
    print(f"written: {arguments.out}")
    print(coverage_report(rows))


if __name__ == "__main__":
    main()
