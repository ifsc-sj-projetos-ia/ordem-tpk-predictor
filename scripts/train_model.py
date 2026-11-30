"""Train the surrogate on a simulated dataset and write the predictor, metrics and figures.

CPU only, seeded: the same parquet and seed give the same model on any machine.

Usage (``make train`` runs this on the default paths):
    uv run python scripts/train_model.py --data data/raw/encounters.parquet \
        --reference data/reference/reference.parquet --out models --reports reports
"""

import argparse
from pathlib import Path

from ordem_tpk.model.artifact_files import read_parquet, write_json
from ordem_tpk.model.report_figures import save_report_figures
from ordem_tpk.model.reporting import metrics_table, report_document
from ordem_tpk.model.training import TrainingConfig, train_surrogate
from ordem_tpk.model.training_tracking import TrainingFiles, log_training
from ordem_tpk.tracking_mlflow import MlflowTracker

PREDICTOR_FILENAME = "tpk_predictor.joblib"


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Read the command line.

    >>> parse_arguments(["--data", "combats.parquet"]).out
    PosixPath('models')
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, required=True, help="simulated combats (parquet)")
    parser.add_argument("--reference", type=Path, help="Monte Carlo reference set (parquet)")
    parser.add_argument("--out", type=Path, default=Path("models"), help="predictor folder")
    parser.add_argument(
        "--model-name",
        default=PREDICTOR_FILENAME,
        help="predictor file name; the generic catalog's model is tpk_predictor_generic.joblib",
    )
    parser.add_argument("--reports", type=Path, default=Path("reports"), help="reports folder")
    parser.add_argument("--seed", type=int, default=0, help="seed for splits and models")
    parser.add_argument("--jobs", type=int, default=-1, help="CPU workers, -1 uses all cores")
    parser.add_argument(
        "--catalog-source", default="unspecified", help="threats file the dataset was drawn from"
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    arguments = parse_arguments(argv)
    combats = read_parquet(arguments.data)
    reference = read_parquet(arguments.reference) if arguments.reference else None
    config = TrainingConfig(seed=arguments.seed, n_jobs=arguments.jobs)
    trained = train_surrogate(combats, config, reference)
    print(metrics_table(trained.report))
    predictor_path = arguments.out / arguments.model_name
    arguments.out.mkdir(parents=True, exist_ok=True)
    trained.predictor.save(predictor_path)
    write_json(report_document(trained.report), arguments.reports / "metrics.json")
    figures = save_report_figures(trained.report, arguments.reports / "figures")
    files = TrainingFiles(
        dataset=arguments.data,
        reference=arguments.reference,
        catalog_source=arguments.catalog_source,
        artifacts=[arguments.reports / "metrics.json", *figures, predictor_path],
    )
    log_training(MlflowTracker("training"), trained, config, files)
    print(f"\npredictor: {predictor_path}")
    print(f"metrics:   {arguments.reports / 'metrics.json'}")
    print("figures:   " + ", ".join(str(path) for path in figures))


if __name__ == "__main__":
    main()
