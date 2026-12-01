"""Generalization experiments: VD features dropped, unseen threats (E1), simulation budget (E2).

- VD: the main recipe with and without the three VD features, scored against Monte Carlo.
- E1a: every encounter holding one of ``HELD_OUT_THREATS`` leaves the training side; the
  models are scored on exactly those encounters (test side and Monte Carlo sets).
- E1b: trained on encounters whose strongest threat has VD <= 80, scored on VD 100-140
  (test side) and on the high-VD Monte Carlo sets.
- E2: how far N fresh simulations land from the Monte Carlo reference, next to the model.

Threat ids are not dataset columns: each row's encounter is redrawn from its seed with the
same sampler, which reproduces it exactly (src/ordem_tpk/dataset/generate.py).

Usage:
    uv run python scripts/run_generalization_experiments.py --data data/raw/encounters.parquet \
        --set reference=data/reference/reference.parquet --set high_vd=... \
        --model models/tpk_predictor.joblib --out reports/experiments/generalization
"""

import argparse
import json
import time
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import partial
from multiprocessing import get_context
from pathlib import Path
from random import Random
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd
import yaml

from ordem_tpk.catalog.files import load_catalog
from ordem_tpk.dataset.generate import (
    GenerationJob,
    draw_encounter,
    encounter_seed,
    fight,
)
from ordem_tpk.dataset.sampling import sample_approximated_encounter
from ordem_tpk.dataset.schema import FEATURE_COLUMNS, RISK_DIRECTION_BY_LABEL
from ordem_tpk.dataset.settings import parse_sampling_settings
from ordem_tpk.experiments.experiment_tracking import log_report
from ordem_tpk.experiments.feature_sets import mask_features
from ordem_tpk.model.artifact_files import read_parquet
from ordem_tpk.model.columns import feature_matrix
from ordem_tpk.model.estimators import (
    MainModelSearch,
    build_logistic,
    build_random_forest,
    fit_main_model,
    positive_probability,
)
from ordem_tpk.model.evaluation import evaluate_probabilities
from ordem_tpk.model.predictor import TpkPredictor, bounded
from ordem_tpk.model.splitting import grouped_folds, split_by_encounter
from ordem_tpk.model.training import DEFAULT_BOOSTING_GRID
from ordem_tpk.tracking_mlflow import MlflowTracker

REPO = Path(__file__).parents[1]
VD_FEATURES = ("challenge_value_sum", "challenge_value_max", "challenge_to_nex_ratio")
HELD_OUT_THREATS = frozenset(
    {"feral_hog", "jaguar", "blood_lady", "police_chief", "blood_titan", "kerberos"}
)
LOW_VD_MAX, HIGH_VD_RANGE = 80, (100, 140)
SIMULATION_BUDGETS = (1, 5, 10, 30, 100)
type Scorer = Callable[[pd.DataFrame], npt.NDArray[np.float64]]


def jobs(threats: Path) -> dict[str, GenerationJob]:
    """The generation job behind each kind of set, to redraw any row from its seed."""
    rules = yaml.safe_load((REPO / "configs/rules.yaml").read_text(encoding="utf-8"))
    encounters_path = REPO / "configs/encounters.yaml"
    encounters = yaml.safe_load(encounters_path.read_text(encoding="utf-8"))
    settings = parse_sampling_settings(encounters["sampling"], rules)
    catalog = load_catalog(REPO / "configs/rules.yaml", threats, encounters_path)
    training = GenerationJob(catalog, settings, 0)
    printed = replace(training, settings=replace(settings, perturbation=None))
    high_vd = replace(printed, sampler=sample_approximated_encounter)
    return {
        "training": training,
        "reference": printed,
        "high_vd_boundary": high_vd,
        "high_vd": replace(high_vd, settings=replace(printed.settings, boundary=None)),
    }


def threat_ids_of(job: GenerationJob, seed: int) -> tuple[str, ...]:
    return draw_encounter(Random(seed), job).spec.threat_ids


def monte_carlo_estimate(job: GenerationJob, simulations: int, seed: int) -> float:
    # Fresh runs: seeds past the 1000 the reference sets use.
    drawn = draw_encounter(Random(seed), job)
    runs = [
        fight(Random(encounter_seed(seed, 10_000 + run)), drawn.catalog, drawn.spec).tpk
        for run in range(simulations)
    ]
    return sum(runs) / simulations


def parallel_map(task: Callable[[int], Any], seeds: list[int]) -> list[Any]:
    with ProcessPoolExecutor(mp_context=get_context("spawn")) as pool:
        return list(pool.map(task, seeds, chunksize=64))


def fit_models(train: pd.DataFrame, kept: tuple[str, ...], seed: int) -> dict[str, Scorer]:
    """Logistic, random forest and the main boosting recipe, seeing only ``kept`` features."""
    folds = grouped_folds(train, label="tpk", n_folds=5, seed=seed)
    features = feature_matrix(mask_features(train, kept))
    search = MainModelSearch(DEFAULT_BOOSTING_GRID, RISK_DIRECTION_BY_LABEL["tpk"], seed, -1)
    main = fit_main_model(features, train["tpk"], folds, search)
    logistic, forest = build_logistic(), build_random_forest(n_trees=300, seed=seed, n_jobs=-1)
    logistic.fit(features, train["tpk"])
    forest.fit(features, train["tpk"])

    def scorer(model: object) -> Scorer:
        return lambda frame: bounded(
            positive_probability(model, feature_matrix(mask_features(frame, kept)))  # type: ignore[arg-type]
        )

    return {
        "logistic": scorer(logistic),
        "random_forest": scorer(forest),
        "boosting": scorer(main.booster),
    }


def scores(
    models: dict[str, Scorer], test: pd.DataFrame, sets: dict[str, pd.DataFrame]
) -> dict[str, Any]:
    """Test-side metrics on 0/1 outcomes and MAE to each Monte Carlo set, per model."""
    result: dict[str, dict[str, float]] = {}
    for name, score in models.items():
        entry: dict[str, float] = {"n_test": len(test)}
        if test["tpk"].nunique() == 2:  # noqa: PLR2004 - both classes
            metrics = evaluate_probabilities(test["tpk"], score(test))
            entry |= {
                "roc_auc": metrics.roc_auc,
                "brier": metrics.brier,
                "log_loss": metrics.log_loss,
            }
        for set_name, frame in sets.items():
            if len(frame):
                entry[f"mae_{set_name}"] = float(np.abs(score(frame) - frame["p_tpk_mc"]).mean())
                entry[f"n_{set_name}"] = len(frame)
        result[name] = entry
    return result


def holds_any(frame: pd.DataFrame, ids: frozenset[str]) -> pd.Series:
    return frame["threat_ids"].map(lambda threat_ids: bool(ids & set(threat_ids)))


def run_vd_drop(
    train: pd.DataFrame, test: pd.DataFrame, sets: dict[str, pd.DataFrame]
) -> dict[str, Any]:
    without = tuple(column for column in FEATURE_COLUMNS if column not in VD_FEATURES)
    return {
        "all_features": scores(fit_models(train, FEATURE_COLUMNS, 0), test, sets),
        "without_vd": scores(fit_models(train, without, 0), test, sets),
    }


def run_leave_threats_out(
    train: pd.DataFrame, test: pd.DataFrame, sets: dict[str, pd.DataFrame], kept: tuple[str, ...]
) -> dict[str, Any]:
    held_sets = {name: frame[holds_any(frame, HELD_OUT_THREATS)] for name, frame in sets.items()}
    held_test = test[holds_any(test, HELD_OUT_THREATS)]
    seen = scores(fit_models(train, kept, 0), held_test, held_sets)
    unseen = scores(
        fit_models(train[~holds_any(train, HELD_OUT_THREATS)], kept, 0), held_test, held_sets
    )
    return {"trained_with_them": seen, "held_out": unseen}


def run_vd_extrapolation(
    train: pd.DataFrame, test: pd.DataFrame, sets: dict[str, pd.DataFrame], kept: tuple[str, ...]
) -> dict[str, Any]:
    low, high = HIGH_VD_RANGE
    target = test[test["challenge_value_max"].between(low, high)]
    high_sets = {name: frame for name, frame in sets.items() if name.startswith("high_vd")}
    return {
        "trained_all_vd": scores(fit_models(train, kept, 0), target, high_sets),
        "trained_vd_le_80": scores(
            fit_models(train[train["challenge_value_max"] <= LOW_VD_MAX], kept, 0),
            target,
            high_sets,
        ),
    }


def run_budget(job: GenerationJob, reference: pd.DataFrame, model: Path) -> dict[str, Any]:
    """MAE of N fresh simulations vs the reference, the model's MAE and both costs."""
    seeds = [int(seed) for seed in reference["seed"]]
    expected = reference["p_tpk_mc"].to_numpy()
    result: dict[str, float] = {}
    for budget in SIMULATION_BUDGETS:
        estimates = np.array(parallel_map(partial(monte_carlo_estimate, job, budget), seeds))
        result[f"mae_mc_{budget}"] = float(np.abs(estimates - expected).mean())
    started = time.perf_counter()
    for seed in seeds[:20]:
        monte_carlo_estimate(job, 100, seed)
    result["ms_per_simulation"] = (time.perf_counter() - started) / 2000 * 1000
    predictor = TpkPredictor.load(model)
    result["mae_model"] = float(np.abs(predictor.probabilities(reference)["tpk"] - expected).mean())
    rows = [
        dict(zip(FEATURE_COLUMNS, row, strict=True)) for row in feature_matrix(reference).to_numpy()
    ]
    predictor.predict(rows[0])  # builds the SHAP explainer once, as the API does at start
    started = time.perf_counter()
    for row in rows[:50]:
        predictor.predict(row)
    result["ms_per_prediction_with_shap"] = (time.perf_counter() - started) / 50 * 1000
    return result


def with_threat_ids(frame: pd.DataFrame, job: GenerationJob) -> pd.DataFrame:
    # The combats of one encounter share its seed (docs/adr/0021): redraw each encounter once.
    seeds = frame["seed"].astype(int)
    distinct = [int(seed) for seed in seeds.unique()]
    threat_ids = dict(
        zip(distinct, parallel_map(partial(threat_ids_of, job), distinct), strict=True)
    )
    return frame.assign(threat_ids=seeds.map(threat_ids))


SCORE_COLUMNS = (
    "n_test",
    "roc_auc",
    "brier",
    "log_loss",
    "mae_reference",
    "mae_high_vd",
    "mae_high_vd_boundary",
)
EXPERIMENT_TITLES = {
    "vd_drop": "Sem as features de VD (split do relatório)",
    "e1_leave_threats_out": "E1a: ameaças fora do treino (só encontros com elas)",
    "e1_vd_extrapolation": "E1b: treino com VD máximo <= 80, teste em VD 100-140 e VD alto",
}


def cell(value: object) -> str:
    return f"{value:.3f}" if isinstance(value, float) else str(value if value is not None else "")


def markdown(results: dict[str, Any]) -> str:
    """One table per experiment and the simulation budget as a list."""
    lines = ["# Experimentos de generalização", ""]
    for key, title in EXPERIMENT_TITLES.items():
        lines += [
            f"## {title}",
            "",
            "| variante | modelo | " + " | ".join(SCORE_COLUMNS) + " |",
            "| --- | --- |" + " --- |" * len(SCORE_COLUMNS),
        ]
        for variant, models in results[key].items():
            for model, score in models.items():
                row = " | ".join(cell(score.get(column)) for column in SCORE_COLUMNS)
                lines.append(f"| {variant} | {model} | {row} |")
        lines.append("")
    lines += ["## E2: orçamento de simulação equivalente", ""]
    lines += [f"- {name}: {cell(value)}" for name, value in results["e2_simulation_budget"].items()]
    lines += ["", f"Ameaças fora do treino em E1a: {', '.join(results['held_out_threats'])}.", ""]
    return "\n".join(lines)


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Read the command line.

    >>> parse_arguments(["--data", "a.parquet", "--model", "m.joblib", "--out", "o"]).set
    []
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--data", type=Path, required=True, help="simulated combats (parquet)")
    parser.add_argument("--set", action="append", default=[], help="name=monte_carlo.parquet")
    parser.add_argument("--model", type=Path, required=True, help="shipped predictor, for E2")
    parser.add_argument("--threats", type=Path, default=REPO / "livro" / "creatures.yaml")
    parser.add_argument("--kept", choices=["all", "without_vd"], default="all")
    parser.add_argument("--out", type=Path, required=True, help="output path without suffix")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    arguments = parse_arguments(argv)
    by_kind = jobs(arguments.threats)
    combats = with_threat_ids(read_parquet(arguments.data), by_kind["training"])
    sets = {}
    for pair in arguments.set:
        name, path = pair.split("=", 1)
        kind = name if name in by_kind else "reference"
        sets[name] = with_threat_ids(read_parquet(Path(path)), by_kind[kind])
    split = split_by_encounter(combats, label="tpk", test_fraction=0.2, seed=0)
    train, test = combats.iloc[split.train], combats.iloc[split.test]
    kept = (
        FEATURE_COLUMNS
        if arguments.kept == "all"
        else tuple(column for column in FEATURE_COLUMNS if column not in VD_FEATURES)
    )
    results = {
        "vd_drop": run_vd_drop(train, test, sets),
        "e1_leave_threats_out": run_leave_threats_out(train, test, sets, kept),
        "e1_vd_extrapolation": run_vd_extrapolation(train, test, sets, kept),
        "e2_simulation_budget": run_budget(
            by_kind["reference"], sets["reference"], arguments.model
        ),
        "held_out_threats": sorted(HELD_OUT_THREATS),
        "kept_features": arguments.kept,
    }
    arguments.out.parent.mkdir(parents=True, exist_ok=True)
    arguments.out.with_suffix(".json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    arguments.out.with_suffix(".md").write_text(markdown(results), encoding="utf-8")
    reports = [arguments.out.with_suffix(".json"), arguments.out.with_suffix(".md")]
    log_report(MlflowTracker("experiments"), "generalization", results, reports)
    print(markdown(results))


if __name__ == "__main__":
    main()
