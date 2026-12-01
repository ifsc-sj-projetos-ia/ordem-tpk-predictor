"""Hybrid proof of concept: the model fed k quick simulations of the encounter as features.

For every encounter, ``max(K_VALUES)`` quick combats run on their own seeds, apart from the
combats that make the training label (which run on the encounter's own generator, as in
``make data``) and from the combats behind the reference rates. p̂_k is the TPK and death
fraction over the first k of them. Per k, on the same reference set, the script scores:

- ``model``: the production recipe on the stat-block features alone;
- ``monte_carlo``: p̂_k alone;
- ``hybrid``: the same booster with p̂_k (TPK and death) as two more features, both under an
  increasing monotonic constraint;
- ``blend``: w * model + (1 - w) * p̂_k, w fitted on the held-out test side's combats.

and times one prediction of each (k combats + model + SHAP) on this machine (docs/adr/0022).

Usage:
    uv run python scripts/hybrid_experiment.py --n 8000 --workers 6 --work /tmp/hybrid
"""

import argparse
import json
import time
from collections.abc import Callable, Sequence
from dataclasses import replace
from functools import partial
from pathlib import Path
from random import Random

import numpy as np
import numpy.typing as npt
import pandas as pd
import yaml
from sklearn.ensemble import HistGradientBoostingClassifier
from threadpoolctl import threadpool_limits  # type: ignore[import-untyped]

from ordem_tpk.catalog.files import load_catalog
from ordem_tpk.dataset.generate import (
    DatasetRow,
    GenerationJob,
    draw_encounter,
    encounter_seed,
    fight,
    generate_reference_rows,
    generate_rows,
    run_indexed,
)
from ordem_tpk.dataset.schema import FEATURE_COLUMNS, LABEL_COLUMNS, RISK_DIRECTION_BY_LABEL
from ordem_tpk.dataset.settings import parse_sampling_settings
from ordem_tpk.model.estimators import build_boosting, monotonic_constraints
from ordem_tpk.model.evaluation import evaluate_probabilities, reference_mean_absolute_error
from ordem_tpk.model.explanation import BoostingExplainer
from ordem_tpk.model.predictor import bounded
from ordem_tpk.model.splitting import split_by_encounter
from ordem_tpk.model.training import (
    REFERENCE_PROBABILITY_COLUMNS,
    simulations_equivalent,
    unseen_reference,
)

REPO = Path(__file__).parents[1]
K_VALUES = (1, 2, 4, 8, 16)
LABEL_COMBATS = 20
# Quick combats seed past the reference's runs (0-499) and E2's fresh ones (10,000+).
QUICK_SEED_OFFSET = 2_000_000
# The production optimum of the grid (src/ordem_tpk/model/training.py).
PRODUCTION_PARAMS = {"learning_rate": 0.025, "max_leaf_nodes": 15, "max_iter": 1200}
QUICK_COLUMNS = {"tpk": "p_tpk_quick", "any_agent_death": "p_death_quick"}
MID_BAND = (0.1, 0.9)
TIMED_ROWS = 40
type Outcomes = tuple[list[int], list[int]]
type Probabilities = npt.NDArray[np.float64]
type Scores = dict[str, float]


def quick_outcomes(job: GenerationJob, runs: int, index: int) -> Outcomes:
    """TPK and death of ``runs`` quick combats of encounter ``index``, on their own seeds.

    The encounter is redrawn from its seed, which reproduces it exactly.
    ``quick_outcomes(job, 16, index=3)[0]``
    """
    seed = encounter_seed(job.base_seed, index)
    drawn = draw_encounter(Random(seed), job)
    results = [
        fight(Random(encounter_seed(seed, QUICK_SEED_OFFSET + run)), drawn.catalog, drawn.spec)
        for run in range(runs)
    ]
    return [int(result.tpk) for result in results], [
        int(result.any_agent_death) for result in results
    ]


def quick_fractions(outcomes: Sequence[Outcomes], k: int) -> pd.DataFrame:
    """p̂_k per encounter: the TPK and death fraction over the first ``k`` quick combats.

    >>> quick_fractions([([1, 0, 0], [1, 1, 0])], 2).iloc[0].tolist()
    [0.5, 1.0]
    """
    return pd.DataFrame(
        {
            QUICK_COLUMNS["tpk"]: [sum(tpk[:k]) / k for tpk, _ in outcomes],
            QUICK_COLUMNS["any_agent_death"]: [sum(death[:k]) / k for _, death in outcomes],
        }
    )


def with_quick(frame: pd.DataFrame, outcomes: Sequence[Outcomes], k: int) -> pd.DataFrame:
    """``frame`` plus p̂_k, matched on ``encounter_id`` (the index ``outcomes`` follows)."""
    return frame.join(quick_fractions(outcomes, k), on="encounter_id")


def optimal_blend_weight(
    model: npt.ArrayLike, quick: npt.ArrayLike, labels: npt.ArrayLike
) -> float:
    """The w in [0, 1] minimising the Brier score of w * model + (1 - w) * quick.

    Labels drawn apart from ``quick`` make it the w closest to the true probability too.
    >>> optimal_blend_weight([0.5, 0.5], [0.0, 1.0], [0, 1])
    0.0
    """
    m, q, y = (np.asarray(values, dtype=float) for values in (model, quick, labels))
    gap = m - q
    denominator = float(gap @ gap)
    weight = 1.0 if denominator == 0 else float(gap @ (y - q)) / denominator
    return float(np.clip(weight, 0.0, 1.0))


def counted(frame: pd.DataFrame, label: str, columns: Sequence[str]) -> pd.DataFrame:
    """One row per encounter and outcome, ``combats`` counting them (docs/adr/0021)."""
    grouped = frame.groupby([*columns, label], sort=False, dropna=False)
    return grouped.size().rename("combats").reset_index()


def fit_booster(
    frame: pd.DataFrame, label: str, extra: Sequence[str]
) -> HistGradientBoostingClassifier:
    """The production booster on the features plus ``extra``, each extra pushing risk up."""
    columns = [*FEATURE_COLUMNS, *extra]
    rows = counted(frame, label, columns)
    constraints = monotonic_constraints(RISK_DIRECTION_BY_LABEL[label]) + [1] * len(extra)
    booster = build_boosting(0, RISK_DIRECTION_BY_LABEL[label]).set_params(
        **PRODUCTION_PARAMS, monotonic_cst=constraints
    )
    booster.fit(rows[columns], rows[label], sample_weight=rows["combats"].to_numpy())
    return booster


def booster_input(booster: HistGradientBoostingClassifier, frame: pd.DataFrame) -> pd.DataFrame:
    return frame[list(booster.feature_names_in_)]


def predict(booster: HistGradientBoostingClassifier, frame: pd.DataFrame) -> Probabilities:
    return bounded(booster.predict_proba(booster_input(booster, frame))[:, 1])


def errors_on(predicted: Probabilities, reference: pd.DataFrame, label: str) -> Scores:
    """MAE overall and in the mid band, with the Monte Carlo simulations each is worth."""
    expected = reference[REFERENCE_PROBABILITY_COLUMNS[label]]
    band = expected.between(*MID_BAND).to_numpy()
    overall = reference_mean_absolute_error(predicted, expected)
    mid = reference_mean_absolute_error(predicted[band], expected[band])
    return {
        "mae": overall,
        "mae_mid": mid,
        "sims": simulations_equivalent({"x": overall}, reference, label)["x"],
        "sims_mid": simulations_equivalent({"x": mid}, reference[band], label)["x"],
        "mid_encounters": int(band.sum()),
    }


def held_out_brier(predicted: Probabilities, test: pd.DataFrame, label: str) -> float:
    """Brier score against the held-out combats, each weighing once."""
    rows = counted(test.assign(predicted=predicted), label, ["encounter_id", "predicted"])
    return evaluate_probabilities(rows[label], rows["predicted"], rows["combats"]).brier


def shap_share(booster: HistGradientBoostingClassifier, frame: pd.DataFrame) -> float:
    """Share of the mean |SHAP| that goes to the quick-simulation features."""
    contributions = BoostingExplainer(booster).contributions(booster_input(booster, frame))
    magnitude = np.abs(contributions).mean(axis=0)
    quick = [name in QUICK_COLUMNS.values() for name in booster.feature_names_in_]
    return float(magnitude[quick].sum() / magnitude.sum())


def model_ms(booster: HistGradientBoostingClassifier, frame: pd.DataFrame) -> float:
    """Milliseconds per one-row prediction plus its SHAP values, on one thread as the API."""
    features = booster_input(booster, frame)
    explainer = BoostingExplainer(booster)
    explainer.contributions(features.iloc[[0]])
    with threadpool_limits(limits=1, user_api="openmp"):
        started = time.perf_counter()
        for position in range(TIMED_ROWS):
            row = features.iloc[[position]]
            booster.predict_proba(row)
            explainer.contributions(row)
    return (time.perf_counter() - started) / TIMED_ROWS * 1000


def ms_per_combat(job: GenerationJob, seeds: Sequence[int]) -> float:
    """Milliseconds per quick combat of an already drawn encounter, beings built included."""
    drawn = [draw_encounter(Random(seed), job) for seed in seeds]
    started = time.perf_counter()
    for run in range(10):
        for encounter in drawn:
            fight(Random(run), encounter.catalog, encounter.spec)
    return (time.perf_counter() - started) / (10 * len(drawn)) * 1000


def score_label(
    sets: dict[str, pd.DataFrame], outcomes: dict[str, list[Outcomes]], label: str
) -> dict[str, object]:
    """Every model's reference error, test Brier and SHAP share for ``label``, per k."""
    train, test, reference = sets["train"], sets["test"], sets["reference"]
    pure = fit_booster(train, label, [])
    pure_test, pure_reference = predict(pure, test), predict(pure, reference)
    scores: dict[str, object] = {
        "model": errors_on(pure_reference, reference, label)
        | {"brier": held_out_brier(pure_test, test, label), "model_ms": model_ms(pure, reference)}
    }
    for k in K_VALUES:
        scores[f"k{k}"] = score_k(sets, outcomes, label, k, (pure_test, pure_reference))
        print(f"{label} k={k}: {scores[f'k{k}']}", flush=True)
    return scores


def score_k(
    sets: dict[str, pd.DataFrame],
    outcomes: dict[str, list[Outcomes]],
    label: str,
    k: int,
    pure: tuple[Probabilities, Probabilities],
) -> dict[str, Scores]:
    """Monte Carlo, hybrid and blend at one k; ``pure`` is the model on (test, reference)."""
    quick = {name: with_quick(frame, outcomes[name], k) for name, frame in sets.items()}
    column = QUICK_COLUMNS[label]
    test, reference = quick["test"], quick["reference"]
    hybrid = fit_booster(quick["train"], label, list(QUICK_COLUMNS.values()))
    weight = optimal_blend_weight(pure[0], test[column], test[label])
    blend_test = weight * pure[0] + (1 - weight) * test[column].to_numpy()
    blend_reference = weight * pure[1] + (1 - weight) * reference[column].to_numpy()
    return {
        "monte_carlo": errors_on(reference[column].to_numpy(), reference, label)
        | {"brier": held_out_brier(test[column].to_numpy(), test, label)},
        "hybrid": errors_on(predict(hybrid, reference), reference, label)
        | {
            "brier": held_out_brier(predict(hybrid, test), test, label),
            "shap_share": shap_share(hybrid, reference),
            "model_ms": model_ms(hybrid, reference),
        },
        "blend": errors_on(blend_reference, reference, label)
        | {"brier": held_out_brier(blend_test, test, label), "weight": weight},
    }


def table_row(name: str, k: object, score: Scores, latency: float) -> str:
    """One markdown row: MAE, mid-band MAE, sims both ways, Brier, latency, sims per ms.

    >>> table_row("m", 1, {"mae": 0.1, "mae_mid": 0.2, "sims": 4.0, "sims_mid": 3.0,
    ...                    "brier": 0.15}, 8.0)
    '| m | 1 | 0.100 | 0.200 | 4.0 | 3.0 | 0.150 | 8.0 | 0.50 |'
    """
    cells = (
        f"{score['mae']:.3f} | {score['mae_mid']:.3f} | {score['sims']:.1f} | "
        f"{score['sims_mid']:.1f} | {score['brier']:.3f}"
    )
    return f"| {name} | {k} | {cells} | {latency:.1f} | {score['sims'] / latency:.2f} |"


def label_rows(scores: dict[str, dict[str, Scores]], pure: Scores, combat_ms: float) -> list[str]:
    """The pure model's row, then Monte Carlo, blend and hybrid per k."""
    rows = [table_row("modelo", "-", pure, pure["model_ms"])]
    for k in K_VALUES:
        at_k = scores[f"k{k}"]
        rows += [
            table_row("monte carlo", k, at_k["monte_carlo"], k * combat_ms),
            table_row("mistura", k, at_k["blend"], k * combat_ms + pure["model_ms"]),
            table_row("híbrido", k, at_k["hybrid"], k * combat_ms + at_k["hybrid"]["model_ms"]),
        ]
    return rows


def markdown(results: dict[str, object], combat_ms: float) -> str:
    """One table per label; latency is k combats plus one booster with SHAP."""
    header = (
        "| modelo | k | MAE | MAE 0,1-0,9 | sims | sims 0,1-0,9 | Brier teste | ms | sims/ms |\n"
        "|---|---|---|---|---|---|---|---|---|"
    )
    lines = [f"ms por combate rápido: {combat_ms:.2f}", ""]
    for label in LABEL_COLUMNS:
        scores: dict[str, dict[str, Scores]] = results[label]  # type: ignore[assignment]
        pure: Scores = scores["model"]  # type: ignore[assignment]
        lines += [f"## {label}", "", header, *label_rows(scores, pure, combat_ms), ""]
    return "\n".join(lines)


def cached_rows(path: Path, build: Callable[[], list[DatasetRow]]) -> pd.DataFrame:
    """Rows from ``path``, simulated and written there first when missing."""
    if not path.exists():
        pd.DataFrame(build()).to_parquet(path, index=False)
    return pd.read_parquet(path)


def cached_outcomes(path: Path, job: GenerationJob, count: int, workers: int) -> list[Outcomes]:
    """Quick outcomes of encounters ``0..count-1`` of ``job``, cached as JSON."""
    if not path.exists():
        found = run_indexed(partial(quick_outcomes, job, max(K_VALUES)), count, workers)
        path.write_text(json.dumps(found), encoding="utf-8")
    return [(tpk, death) for tpk, death in json.loads(path.read_text(encoding="utf-8"))]


def build_jobs(threats: Path) -> tuple[GenerationJob, GenerationJob]:
    """The training job (varied stat blocks, seed 0) and the reference one (seed 1).

    ``generate_reference_rows`` prints the stat blocks itself; the quick combats of the
    reference need the same printed job, so it is built here.
    """
    rules_path, encounters_path = REPO / "configs/rules.yaml", REPO / "configs/encounters.yaml"
    rules = yaml.safe_load(rules_path.read_text(encoding="utf-8"))
    encounters = yaml.safe_load(encounters_path.read_text(encoding="utf-8"))
    settings = parse_sampling_settings(encounters["sampling"], rules)
    training = GenerationJob(load_catalog(rules_path, threats, encounters_path), settings, 0)
    printed = replace(training, settings=replace(settings, perturbation=None), base_seed=1)
    return training, printed


def load_sets(
    arguments: argparse.Namespace, training: GenerationJob, printed: GenerationJob
) -> tuple[dict[str, pd.DataFrame], dict[str, list[Outcomes]]]:
    """Train/test combats, the unseen reference and the quick outcomes of each, cached."""
    work, workers, count = arguments.work, arguments.workers, arguments.reference_count
    combats = cached_rows(
        work / "combats.parquet",
        partial(generate_rows, training, arguments.n, LABEL_COMBATS, workers),
    )
    reference = cached_rows(
        work / "reference.parquet",
        partial(generate_reference_rows, printed, count, arguments.reference_simulations, workers),
    )
    train_outcomes = cached_outcomes(work / "quick_train.json", training, arguments.n, workers)
    split = split_by_encounter(combats, label="tpk", test_fraction=0.2, seed=0)
    train, test = combats.iloc[split.train], combats.iloc[split.test]
    sets = {"train": train, "test": test, "reference": unseen_reference(reference, train)}
    outcomes = {
        "train": train_outcomes,
        "test": train_outcomes,
        "reference": cached_outcomes(work / "quick_reference.json", printed, count, workers),
    }
    return sets, outcomes


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Read the command line.

    >>> parse_arguments(["--work", "w"]).n
    8000
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--threats", type=Path, default=REPO / "configs/generic_threats.yaml")
    parser.add_argument("--n", type=int, default=8000, help="training encounters")
    parser.add_argument("--reference-count", type=int, default=300)
    parser.add_argument("--reference-simulations", type=int, default=500)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--work", type=Path, required=True, help="scratch dir: data and report")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    arguments = parse_arguments(argv)
    arguments.work.mkdir(parents=True, exist_ok=True)
    training, printed = build_jobs(arguments.threats)
    sets, outcomes = load_sets(arguments, training, printed)
    with threadpool_limits(limits=arguments.workers, user_api="openmp"):
        results: dict[str, object] = {
            label: score_label(sets, outcomes, label) for label in LABEL_COLUMNS
        }
    seeds = [int(seed) for seed in sets["reference"]["seed"][:TIMED_ROWS]]
    combat_ms = ms_per_combat(printed, seeds)
    results |= {"combat_ms": combat_ms, "reference_encounters": len(sets["reference"])}
    (arguments.work / "hybrid.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    report = markdown(results, combat_ms)
    (arguments.work / "hybrid.md").write_text(report, encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
