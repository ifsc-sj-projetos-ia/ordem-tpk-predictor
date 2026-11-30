"""Sensitivity pilot of the decision policy (docs/adr/0013): P(TPK) against each side's λ.

Fixed reference encounters (the dataset sampler with its boundary sampling, printed stat
blocks, generic threats by default so anyone can rerun it) are simulated over a grid of
party λ x GM λ, the same runs per cell. Writes a JSON table and a figure; a parameter whose
effect is small next to the Monte Carlo noise is not worth a model feature.

Usage:
    uv run python scripts/policy_sensitivity.py --out reports/policy_sensitivity
"""

import argparse
import json
import math
from dataclasses import replace
from functools import partial
from pathlib import Path
from random import Random
from statistics import fmean

import yaml
from matplotlib.figure import Figure

from ordem_tpk.catalog.files import load_catalog
from ordem_tpk.dataset.generate import (
    DatasetRow,
    GenerationJob,
    draw_encounter,
    encounter_seed,
    fight,
    run_indexed,
)
from ordem_tpk.dataset.settings import parse_sampling_settings
from ordem_tpk.model.report_figures import save_figure
from ordem_tpk.rules.policy import OPTIMAL

REPO = Path(__file__).parents[1]
CONFIGS = REPO / "configs"
GRID = (1.0, 2.0, 5.0, 10.0, OPTIMAL)


def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--threats", type=Path, default=CONFIGS / "generic_threats.yaml")
    parser.add_argument("--encounters", type=int, default=20)
    parser.add_argument("--simulations", type=int, default=300)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--out", type=Path, default=REPO / "reports" / "policy_sensitivity")
    return parser.parse_args()


def make_job(threats: Path, seed: int) -> GenerationJob:
    catalog = load_catalog(CONFIGS / "rules.yaml", threats, CONFIGS / "encounters.yaml")
    sampling = yaml.safe_load((CONFIGS / "encounters.yaml").read_text(encoding="utf-8"))
    rules = yaml.safe_load((CONFIGS / "rules.yaml").read_text(encoding="utf-8"))
    settings = parse_sampling_settings(sampling["sampling"], rules)
    return GenerationJob(catalog, replace(settings, perturbation=None), seed)


def cell_rate(job: GenerationJob, simulations: int, index: int) -> DatasetRow:
    """P(TPK) of encounter ``index // len(GRID)**2`` at one (party λ, GM λ) cell."""
    encounter, cell = divmod(index, len(GRID) ** 2)
    party_tactics, gm_tactics = GRID[cell // len(GRID)], GRID[cell % len(GRID)]
    seed = encounter_seed(job.base_seed, encounter)
    drawn = draw_encounter(Random(seed), job)
    spec = replace(drawn.spec, party_tactics=party_tactics, gm_tactics=gm_tactics)
    tpk = sum(
        fight(Random(encounter_seed(seed, run)), drawn.catalog, spec).tpk
        for run in range(simulations)
    )
    return {
        "encounter": encounter,
        "party_tactics": party_tactics,
        "gm_tactics": gm_tactics,
        "p_tpk": tpk / simulations,
        "nex_mean": drawn.features["nex_mean"],
        "challenge_to_nex_ratio": drawn.features["challenge_to_nex_ratio"],
    }


def name(tactics: float) -> str:
    return "inf" if tactics == OPTIMAL else f"{tactics:g}"


def summarize(rows: list[DatasetRow], encounters: int, simulations: int) -> dict[str, object]:
    """Mean P(TPK) per cell, the swing of each parameter and the Monte Carlo noise."""
    table = {
        name(party): {
            name(gm): fmean(
                row["p_tpk"]
                for row in rows
                if row["party_tactics"] == party and row["gm_tactics"] == gm
            )
            for gm in GRID
        }
        for party in GRID
    }
    # Standard error of a cell mean: binomial per encounter, averaged over the encounters.
    noise = math.sqrt(
        fmean(row["p_tpk"] * (1 - row["p_tpk"]) for row in rows) / simulations / encounters
    )
    columns = [[table[name(p)][name(g)] for p in GRID] for g in GRID]
    party_swing = [max(column) - min(column) for column in columns]
    gm_swing = [max(table[name(p)].values()) - min(table[name(p)].values()) for p in GRID]
    return {
        "grid": [name(tactics) for tactics in GRID],
        "encounters": encounters,
        "simulations": simulations,
        "p_tpk_by_party_then_gm": table,
        "cell_standard_error": noise,
        "party_swing_by_gm": dict(zip(map(name, GRID), party_swing, strict=True)),
        "gm_swing_by_party": dict(zip(map(name, GRID), gm_swing, strict=True)),
        "rows": [
            row
            | {"party_tactics": name(row["party_tactics"]), "gm_tactics": name(row["gm_tactics"])}
            for row in rows
        ],
    }


def plot(summary: dict[str, object], path: Path) -> None:
    table = summary["p_tpk_by_party_then_gm"]
    assert isinstance(table, dict)
    labels = [str(label) for label in summary["grid"]]  # type: ignore[attr-defined]
    figure = Figure(figsize=(11, 4.2))
    heat, lines = figure.subplots(1, 2)
    values = [[table[party][gm] for gm in labels] for party in labels]
    image = heat.imshow(values, cmap="magma_r", vmin=0, origin="lower")
    for i, row in enumerate(values):
        for j, value in enumerate(row):
            heat.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=8, color="gray")
    ticks = range(len(labels))
    heat.set(xticks=ticks, xticklabels=labels, yticks=ticks, yticklabels=labels)
    heat.set(xlabel="λ do mestre", ylabel="λ dos agentes", title="P(TPK) média")
    figure.colorbar(image, ax=heat)
    for gm in labels:
        lines.plot(labels, [table[party][gm] for party in labels], marker="o", label=f"mestre {gm}")
    lines.set(xlabel="λ dos agentes", ylabel="P(TPK) média", title="Efeito de cada lado")
    lines.legend(fontsize=8)
    save_figure(figure, path)


def main() -> None:
    args = parse_arguments()
    job = make_job(args.threats, args.seed)
    count = args.encounters * len(GRID) ** 2
    rows = run_indexed(partial(cell_rate, job, args.simulations), count, args.workers)
    summary = summarize(rows, args.encounters, args.simulations)
    summary["threats"] = args.threats.name
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_suffix(".json").write_text(json.dumps(summary, indent=1) + "\n")
    plot(summary, args.out.with_suffix(".png"))
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
