"""Does the out-of-distribution score rise where the model is wrong? Score against model error.

Two sets: the Monte Carlo reference set (drawn like the training set) and encounters built
around each threat whose abilities the simulator approximates (the high-VD threats), each
against a high-NEX party and simulated here. Prints one table and writes one scatter plot.

Usage (after ``make train``; the real catalog needs livro/creatures.yaml):
    uv run python scripts/evaluate_ood.py --model models/tpk_predictor.joblib \
        --reference data/reference/reference.parquet --figure reports/figures/ood_vs_error.png
"""

import argparse
from collections.abc import Iterable
from dataclasses import replace
from pathlib import Path
from random import Random

import numpy as np
import pandas as pd
from matplotlib.figure import Figure
from sklearn.metrics import roc_auc_score

from ordem_tpk.catalog.files import read_yaml
from ordem_tpk.dataset.generate import encounter_seed, spec_features
from ordem_tpk.dataset.sampling import EncounterSpec, sample_encounter
from ordem_tpk.demo.files import load_demo_context
from ordem_tpk.demo.simulation import estimate_by_simulation
from ordem_tpk.demo.sources import REAL_THREATS, DemoContext, catalog_source
from ordem_tpk.model.predictor import TpkPredictor
from ordem_tpk.model.report_figures import save_figure
from ordem_tpk.sheets.approximated_threats import parse_approximated_threats

REPO = Path(__file__).parents[1]
ENCOUNTERS = REPO / "configs" / "encounters.yaml"
# An error above this many probability points is "the model is wrong here" for the AUROC.
WRONG = 0.10
BOTH_CLASSES = 2


def parse_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    """Read the command line.

    >>> parse_arguments([]).parties
    3
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", type=Path, default=Path("models/tpk_predictor.joblib"))
    parser.add_argument("--reference", type=Path, default=Path("data/reference/reference.parquet"))
    parser.add_argument("--figure", type=Path, default=Path("reports/figures/ood_vs_error.png"))
    parser.add_argument("--parties", type=int, default=3, help="high-NEX parties per threat")
    parser.add_argument("--min-nex", type=int, default=35, help="lowest NEX in those parties")
    parser.add_argument("--simulations", type=int, default=300, help="Monte Carlo runs each")
    return parser.parse_args(argv)


def high_nex_parties(arguments: argparse.Namespace, demo: DemoContext) -> list[EncounterSpec]:
    """Sampled encounters whose whole party sits at ``--min-nex`` or above (threats replaced)."""
    found: list[EncounterSpec] = []
    for index in range(100_000):
        spec = sample_encounter(Random(encounter_seed(7, index)), demo.catalog, demo.settings)
        if min(agent.nex for agent in spec.party) >= arguments.min_nex:
            found.append(spec)
        if len(found) == arguments.parties:
            return found
    raise ValueError(f"no {arguments.parties} parties with NEX >= {arguments.min_nex}")


def approximated_threat_ids(available: Iterable[str]) -> list[str]:
    """The approximated threats among ``available``; none means the generic catalog is active.

    >>> approximated_threat_ids({"angel", "not_a_threat"})
    ['angel']
    """
    found = sorted(parse_approximated_threats(read_yaml(ENCOUNTERS)) & set(available))
    if not found:
        # Without this, an empty frame reached the model and failed as "lacks columns".
        raise ValueError(f"no approximated threat in this catalog; this needs {REAL_THREATS}")
    return found


def approximated_rows(arguments: argparse.Namespace) -> pd.DataFrame:
    """Features and Monte Carlo TPK of each approximated threat against each high-NEX party."""
    demo = load_demo_context(catalog_source(REPO))
    catalog = demo.catalog
    threat_ids = approximated_threat_ids(catalog.threats)
    rows = []
    for party in high_nex_parties(arguments, demo):
        for threat_id in threat_ids:
            spec = replace(party, threat_ids=(threat_id,))
            estimate = estimate_by_simulation(catalog, spec, arguments.simulations, seed=11)
            features = spec_features(catalog, spec)
            rows.append(features | {"p_tpk_mc": estimate.p_tpk})
    return pd.DataFrame(rows)


def scored(predictor: TpkPredictor, frame: pd.DataFrame) -> pd.DataFrame:
    """``frame`` with the OOD score and the model's absolute TPK error against Monte Carlo."""
    if predictor.ood is None:
        raise ValueError("the model has no OOD detector; retrain it with make train")
    model = predictor.probabilities(frame)["tpk"]
    return pd.DataFrame(
        {"ood_score": predictor.ood.scores(frame), "error": np.abs(model - frame["p_tpk_mc"])}
    )


def summary_line(name: str, frame: pd.DataFrame) -> str:
    """One table row: size, flagged share, mean error inside/outside, rank correlation, AUROC."""
    flagged = frame["ood_score"] > 1
    wrong = frame["error"] > WRONG
    auroc = (
        roc_auc_score(wrong, frame["ood_score"])
        if wrong.nunique() == BOTH_CLASSES
        else float("nan")
    )
    inside = frame.loc[~flagged, "error"].mean()
    outside = frame.loc[flagged, "error"].mean()
    rho = frame["ood_score"].corr(frame["error"], method="spearman")
    return (
        f"{name:<14}{len(frame):>5}{frame['ood_score'].median():>8.2f}{flagged.mean():>9.1%}"
        f"{frame['error'].mean():>8.3f}{inside:>9.3f}{outside:>9.3f}{rho:>8.2f}{auroc:>8.2f}"
    )


def plot(sets: dict[str, pd.DataFrame], path: Path) -> None:
    """Scatter of absolute error against OOD score, one colour per set, threshold marked."""
    figure = Figure(figsize=(6, 4.5))
    ax = figure.subplots()
    for name, frame in sets.items():
        ax.scatter(frame["ood_score"], frame["error"], s=12, alpha=0.6, label=name)
    ax.axvline(1.0, color="grey", linestyle="--", linewidth=1)
    ax.set_xscale("log")
    ax.set_xlabel("Distância ao treino (escore OOD; 1 = limiar)")
    ax.set_ylabel("Erro absoluto do modelo no P(TPK)")
    ax.legend()
    save_figure(figure, path)


def main(argv: list[str] | None = None) -> None:
    arguments = parse_arguments(argv)
    predictor = TpkPredictor.load(arguments.model)
    sets = {
        "reference": scored(predictor, pd.read_parquet(arguments.reference)),
        "approximated": scored(predictor, approximated_rows(arguments)),
    }
    print(
        f"{'set':<14}{'n':>5}{'median':>8}{'flagged':>9}{'MAE':>8}{'MAE in':>9}"
        f"{'MAE out':>9}{'rho':>8}{'AUROC':>8}"
    )
    for name, frame in sets.items():
        print(summary_line(name, frame))
    print(summary_line("both", pd.concat(sets.values())))
    print(f"(AUROC: score separating errors above {WRONG:.0%}; rho: Spearman score vs error)")
    plot(sets, arguments.figure)
    print(f"figure: {arguments.figure}")


if __name__ == "__main__":
    main()
