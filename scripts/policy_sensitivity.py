"""Sensitivity pilot of the decision policy (docs/adr/0013, 0019): P(TPK) against λ and mercy.

Fixed reference encounters (the dataset sampler with its boundary sampling, printed stat
blocks, generic threats by default so anyone can rerun it) are simulated over a grid of
party λ x GM λ x GM mercy, the same runs per cell. Writes a JSON table and a figure; a
parameter whose effect is small next to the Monte Carlo noise is not worth a model feature.

Usage:
    uv run python scripts/policy_sensitivity.py --out reports/policy_sensitivity
"""

import argparse
import json
import math
from dataclasses import replace
from functools import partial
from itertools import product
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
# λ = 0 is the random GM of docs/adr/0019; mercy only matters for the GM.
GM_GRID = (0.0, *GRID)
MERCY_GRID = (0.0, 0.5, 1.0)
CELLS = tuple(product(GRID, GM_GRID, MERCY_GRID))
# The mercy panel holds the party at the calculator's "atenta" level.
MERCY_PANEL_PARTY = 5.0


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
    """P(TPK) of encounter ``index // len(CELLS)`` at one (party λ, GM λ, GM mercy) cell."""
    encounter, cell = divmod(index, len(CELLS))
    party_tactics, gm_tactics, gm_mercy = CELLS[cell]
    seed = encounter_seed(job.base_seed, encounter)
    drawn = draw_encounter(Random(seed), job)
    spec = replace(
        drawn.spec, party_tactics=party_tactics, gm_tactics=gm_tactics, gm_mercy=gm_mercy
    )
    tpk = sum(
        fight(Random(encounter_seed(seed, run)), drawn.catalog, spec).tpk
        for run in range(simulations)
    )
    return {
        "encounter": encounter,
        "party_tactics": party_tactics,
        "gm_tactics": gm_tactics,
        "gm_mercy": gm_mercy,
        "p_tpk": tpk / simulations,
        "nex_mean": drawn.features["nex_mean"],
        "challenge_to_nex_ratio": drawn.features["challenge_to_nex_ratio"],
    }


def name(tactics: float) -> str:
    return "inf" if tactics == OPTIMAL else f"{tactics:g}"


def cell_mean(rows: list[DatasetRow], party: float, gm: float, mercy: float) -> float:
    return fmean(
        row["p_tpk"]
        for row in rows
        if (row["party_tactics"], row["gm_tactics"], row["gm_mercy"]) == (party, gm, mercy)
    )


def swing(values: list[float]) -> float:
    return max(values) - min(values)


def summarize(rows: list[DatasetRow], encounters: int, simulations: int) -> dict[str, object]:
    """Mean P(TPK) per cell, the swing of each parameter and the Monte Carlo noise.

    The party x GM λ table is the focus-fire GM (mercy 0), as in docs/adr/0013; the GM λ x
    mercy table holds the party at ``MERCY_PANEL_PARTY``.
    """
    table = {
        name(party): {name(gm): cell_mean(rows, party, gm, 0.0) for gm in GM_GRID} for party in GRID
    }
    mercy_table = {
        name(gm): {f"{m:g}": cell_mean(rows, MERCY_PANEL_PARTY, gm, m) for m in MERCY_GRID}
        for gm in GM_GRID
    }
    # Standard error of a cell mean: binomial per encounter, averaged over the encounters.
    noise = math.sqrt(
        fmean(row["p_tpk"] * (1 - row["p_tpk"]) for row in rows) / simulations / encounters
    )
    return {
        "grid": [name(tactics) for tactics in GRID],
        "gm_grid": [name(tactics) for tactics in GM_GRID],
        "mercy_grid": list(MERCY_GRID),
        "encounters": encounters,
        "simulations": simulations,
        "p_tpk_by_party_then_gm": table,
        "p_tpk_by_gm_then_mercy": mercy_table,
        "mercy_panel_party_tactics": name(MERCY_PANEL_PARTY),
        "cell_standard_error": noise,
        "party_swing_by_gm": {
            name(gm): swing([table[name(p)][name(gm)] for p in GRID]) for gm in GM_GRID
        },
        "gm_swing_by_party": {name(p): swing(list(table[name(p)].values())) for p in GRID},
        "mercy_swing_by_gm": {
            name(gm): swing(list(mercy_table[name(gm)].values())) for gm in GM_GRID
        },
        "rows": [
            row
            | {"party_tactics": name(row["party_tactics"]), "gm_tactics": name(row["gm_tactics"])}
            for row in rows
        ],
    }


def plot(summary: dict[str, object], path: Path) -> None:
    table = summary["p_tpk_by_party_then_gm"]
    mercy_table = summary["p_tpk_by_gm_then_mercy"]
    assert isinstance(table, dict) and isinstance(mercy_table, dict)
    party_labels = [str(label) for label in summary["grid"]]  # type: ignore[attr-defined]
    gm_labels = [str(label) for label in summary["gm_grid"]]  # type: ignore[attr-defined]
    figure = Figure(figsize=(11, 4.2))
    heat, lines = figure.subplots(1, 2)
    values = [[table[party][gm] for gm in gm_labels] for party in party_labels]
    image = heat.imshow(values, cmap="magma_r", vmin=0, origin="lower")
    for i, row in enumerate(values):
        for j, value in enumerate(row):
            heat.text(j, i, f"{value:.2f}", ha="center", va="center", fontsize=8, color="gray")
    heat.set(xticks=range(len(gm_labels)), xticklabels=gm_labels)
    heat.set(yticks=range(len(party_labels)), yticklabels=party_labels)
    heat.set(xlabel="λ do mestre", ylabel="λ dos agentes", title="P(TPK) média, piedade 0")
    figure.colorbar(image, ax=heat)
    for mercy in mercy_table[gm_labels[0]]:
        series = [mercy_table[gm][mercy] for gm in gm_labels]
        lines.plot(gm_labels, series, marker="o", label=f"piedade {mercy}")
    party = summary["mercy_panel_party_tactics"]
    lines.set(xlabel="λ do mestre", ylabel="P(TPK) média", title=f"Piedade (agentes λ {party})")
    lines.legend(fontsize=8)
    save_figure(figure, path)


def main() -> None:
    args = parse_arguments()
    job = make_job(args.threats, args.seed)
    count = args.encounters * len(CELLS)
    rows = run_indexed(partial(cell_rate, job, args.simulations), count, args.workers)
    summary = summarize(rows, args.encounters, args.simulations)
    summary["threats"] = args.threats.name
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.with_suffix(".json").write_text(json.dumps(summary, indent=1) + "\n")
    plot(summary, args.out.with_suffix(".png"))
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=1))


if __name__ == "__main__":
    main()
