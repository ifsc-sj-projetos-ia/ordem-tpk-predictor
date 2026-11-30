"""Score trained predictors against Monte Carlo sets: error by regime, noise floor, calibration.

For each predictor and each Monte Carlo set it reports the mean absolute error to the Monte
Carlo P(TPK), split into saturated (p <= 0.02 or >= 0.98) and mid-range encounters, the
mid-band error (p in [0.1, 0.9]) with a bootstrap 95% interval, and the excess Brier over
the noise floor mean p(1 - p): the part of the Brier score the model could still remove.
Each figure comes twice: the shipped probabilities and the raw booster's (they match for a
predictor trained without isotonic calibration; older ones carry the isotonic map).
With ``--data`` it also scores the predictor on the test side of the reported split.

Usage:
    uv run python scripts/evaluate_surrogate.py \
        --model after=models/tpk_predictor.joblib --data after=data/raw/encounters.parquet \
        --set reference=data/reference/reference.parquet \
        --set high_vd=data/reference/high_vd.parquet --out reports/experiments/evaluation
"""

import argparse
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd

from ordem_tpk.experiments.experiment_tracking import log_report
from ordem_tpk.model.artifact_files import read_parquet
from ordem_tpk.model.columns import feature_matrix
from ordem_tpk.model.estimators import positive_probability
from ordem_tpk.model.evaluation import evaluate_probabilities
from ordem_tpk.model.predictor import TpkPredictor, bounded
from ordem_tpk.model.splitting import split_by_encounter
from ordem_tpk.tracking_mlflow import MlflowTracker

SATURATED = 0.02
MID_BAND = (0.1, 0.9)
BOOTSTRAP_DRAWS = 2000
# model -> calibration -> set name (or "test") -> metric -> value
type Results = dict[str, dict[str, dict[str, dict[str, Any]]]]
type Scorer = Callable[[pd.DataFrame], npt.NDArray[np.float64]]


def named_paths(pairs: list[str]) -> dict[str, Path]:
    """``["a=x.parquet"]`` -> ``{"a": Path("x.parquet")}``.

    >>> named_paths(["after=m.joblib"])
    {'after': PosixPath('m.joblib')}
    """
    return {name: Path(path) for name, path in (pair.split("=", 1) for pair in pairs)}


def scorers(predictor: TpkPredictor) -> dict[str, Scorer]:
    """The shipped probabilities and the raw booster's, clipped alike."""
    return {
        "shipped": lambda frame: predictor.probabilities(frame)["tpk"],
        "raw": lambda frame: bounded(
            positive_probability(predictor.tpk.booster, feature_matrix(frame))
        ),
    }


def bootstrap_interval(errors: npt.NDArray[np.float64], seed: int = 0) -> tuple[float, float]:
    """Percentile 95% interval of the mean of ``errors`` over resampled encounters."""
    if len(errors) == 0:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    means = rng.choice(errors, (BOOTSTRAP_DRAWS, len(errors))).mean(axis=1)
    low, high = np.percentile(means, [2.5, 97.5])
    return float(low), float(high)


def monte_carlo_scores(predicted: npt.NDArray[np.float64], expected: pd.Series) -> dict[str, float]:
    """Error to the Monte Carlo probability by regime, mid-band interval and excess Brier."""
    truth = expected.to_numpy(dtype=float)
    errors = np.abs(predicted - truth)
    saturated = (truth <= SATURATED) | (truth >= 1 - SATURATED)
    mid_band = (truth >= MID_BAND[0]) & (truth <= MID_BAND[1])
    low, high = bootstrap_interval(errors[mid_band])
    return {
        "n": len(truth),
        "mae": float(errors.mean()),
        "n_saturated": int(saturated.sum()),
        "mae_saturated": float(errors[saturated].mean()) if saturated.any() else float("nan"),
        "n_mid": int((~saturated).sum()),
        "mae_mid": float(errors[~saturated].mean()) if (~saturated).any() else float("nan"),
        "n_mid_band": int(mid_band.sum()),
        "mae_mid_band": float(errors[mid_band].mean()) if mid_band.any() else float("nan"),
        "mae_mid_band_ci_low": low,
        "mae_mid_band_ci_high": high,
        "noise_floor": float((truth * (1 - truth)).mean()),
        # Expected Brier on one combat per encounter = floor + mean squared gap to the truth.
        "excess_brier": float(((predicted - truth) ** 2).mean()),
    }


def test_scores(predicted: npt.NDArray[np.float64], labels: pd.Series) -> dict[str, float]:
    """Brier and log loss on simulated 0/1 outcomes of the test side."""
    metrics = evaluate_probabilities(labels, predicted)
    return {"brier": metrics.brier, "log_loss": metrics.log_loss, "roc_auc": metrics.roc_auc}


def evaluate(
    model: Path, sets: dict[str, pd.DataFrame], data: Path | None
) -> dict[str, dict[str, dict[str, Any]]]:
    """Every score of one predictor, per calibration choice."""
    predictor = TpkPredictor.load(model)
    test = None
    if data is not None:
        combats = read_parquet(data)
        test = combats.iloc[
            split_by_encounter(combats, label="tpk", test_fraction=0.2, seed=0).test
        ]
    result: dict[str, dict[str, dict[str, Any]]] = {}
    for calibration, score in scorers(predictor).items():
        entry: dict[str, dict[str, Any]] = {
            name: monte_carlo_scores(score(frame), frame["p_tpk_mc"])
            for name, frame in sets.items()
        }
        if test is not None:
            entry["test"] = test_scores(score(test), test["tpk"])
        result[calibration] = entry
    return result


def entries(results: Results) -> list[tuple[str, str, str, dict[str, Any]]]:
    """``(model, calibration, set name, scores)`` for every scored set, test side included."""
    return [
        (model, calibration, name, scored)
        for model, by_calibration in results.items()
        for calibration, entry in by_calibration.items()
        for name, scored in entry.items()
    ]


def monte_carlo_row(model: str, calibration: str, name: str, s: dict[str, Any]) -> str:
    return (
        f"| {model} | {calibration} | {name} | {s['n']} | {s['mae']:.3f} "
        f"| {s['mae_saturated']:.3f} ({s['n_saturated']}) | {s['mae_mid']:.3f} ({s['n_mid']}) "
        f"| {s['mae_mid_band']:.3f} [{s['mae_mid_band_ci_low']:.3f}; "
        f"{s['mae_mid_band_ci_high']:.3f}] ({s['n_mid_band']}) "
        f"| {s['noise_floor']:.3f} | {s['excess_brier']:.4f} |"
    )


def markdown(results: Results) -> str:
    """One table row per model, calibration and Monte Carlo set, then the test side."""
    rows = entries(results)
    lines = [
        "| modelo | calibração | conjunto | n | MAE | MAE saturados (n) | MAE meio (n) "
        "| MAE faixa 0,1-0,9 [IC 95%] (n) | piso de ruído | Brier excedente |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        *(monte_carlo_row(*row) for row in rows if row[2] != "test"),
        "",
        "| modelo | calibração | Brier teste | log loss teste | ROC-AUC teste |",
        "| --- | --- | --- | --- | --- |",
        *(
            f"| {model} | {calibration} | {t['brier']:.4f} | {t['log_loss']:.4f} "
            f"| {t['roc_auc']:.4f} |"
            for model, calibration, name, t in rows
            if name == "test"
        ),
    ]
    return "\n".join(lines) + "\n"


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Read the command line.

    >>> parse_arguments(["--model", "a=m.joblib", "--set", "r=r.parquet"]).model
    ['a=m.joblib']
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", action="append", required=True, help="name=predictor.joblib")
    parser.add_argument("--set", action="append", required=True, help="name=monte_carlo.parquet")
    parser.add_argument("--data", action="append", default=[], help="model name=combats.parquet")
    parser.add_argument("--out", type=Path, required=True, help="output path without suffix")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    arguments = parse_arguments(argv)
    sets = {name: read_parquet(path) for name, path in named_paths(arguments.set).items()}
    data = named_paths(arguments.data)
    results = {
        name: evaluate(path, sets, data.get(name))
        for name, path in named_paths(arguments.model).items()
    }
    arguments.out.parent.mkdir(parents=True, exist_ok=True)
    arguments.out.with_suffix(".json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    table = markdown(results)
    arguments.out.with_suffix(".md").write_text(table, encoding="utf-8")
    reports = [arguments.out.with_suffix(".json"), arguments.out.with_suffix(".md")]
    log_report(MlflowTracker("experiments"), "evaluation", results, reports)
    print(table)


if __name__ == "__main__":
    main()
