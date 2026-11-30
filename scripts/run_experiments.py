"""Run the RF17 experiments (learning curve, ablation, seed stability) and write a summary.

CPU only, seeded: the same parquet files and seed give the same tables. With the default
grid it takes a few minutes on a laptop.

Usage (``make experiments`` runs this on the default paths):
    uv run python scripts/run_experiments.py --data data/raw/encounters.parquet \
        --reference data/reference/reference.parquet --out reports/experiments
"""

import argparse
import random
import time
from pathlib import Path

from ordem_tpk.experiments.experiment_tracking import log_rf17_experiments
from ordem_tpk.experiments.protocols import (
    LEARNING_CURVE_SIZES,
    STABILITY_SEEDS,
    ExperimentInputs,
    run_ablation,
    run_learning_curve,
    run_stability,
)
from ordem_tpk.experiments.summary import summary_document, summary_markdown
from ordem_tpk.model.artifact_files import read_parquet, write_json
from ordem_tpk.model.training import TrainingConfig
from ordem_tpk.tracking_mlflow import MlflowTracker


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Read the command line.

    >>> parse_arguments(["--data", "a.parquet", "--reference", "b.parquet"]).seed
    0
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, required=True, help="simulated combats (parquet)")
    parser.add_argument("--reference", type=Path, required=True, help="Monte Carlo reference")
    parser.add_argument("--out", type=Path, default=Path("reports/experiments"))
    parser.add_argument("--seed", type=int, default=0, help="split, folds and subsampling")
    parser.add_argument("--jobs", type=int, default=-1, help="CPU workers, -1 uses all cores")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    arguments = parse_arguments(argv)
    inputs = ExperimentInputs(
        combats=read_parquet(arguments.data),
        reference=read_parquet(arguments.reference),
        config=TrainingConfig(seed=arguments.seed, n_jobs=arguments.jobs),
    )
    started = time.perf_counter()
    curve = run_learning_curve(inputs, LEARNING_CURVE_SIZES, random.Random(arguments.seed))
    ablation = run_ablation(inputs)
    stability = run_stability(inputs, STABILITY_SEEDS)
    elapsed = time.perf_counter() - started
    markdown = summary_markdown(curve, ablation, stability)
    arguments.out.mkdir(parents=True, exist_ok=True)
    (arguments.out / "summary.md").write_text(markdown, encoding="utf-8")
    write_json(summary_document(curve, ablation, stability), arguments.out / "summary.json")
    scores = {"learning_curve": curve, "ablation": ablation, "stability": stability.scores}
    artifacts = [arguments.out / "summary.md", arguments.out / "summary.json"]
    log_rf17_experiments(MlflowTracker("experiments"), scores, artifacts)
    print(markdown)
    print(f"elapsed: {elapsed:.0f}s; written: {arguments.out}/summary.md, summary.json")


if __name__ == "__main__":
    main()
