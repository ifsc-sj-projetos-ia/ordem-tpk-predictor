"""Turn experiment scores into Markdown tables, seed spreads and a JSON-ready document.

Headings are Portuguese: the Markdown summary is documentation (docs/relatorio.md links it).
"""

import itertools
import statistics
from collections.abc import Mapping, Sequence
from dataclasses import asdict

import numpy as np
import pandas as pd

from ordem_tpk.experiments.protocols import StabilityResult
from ordem_tpk.experiments.runs import RunScore

METRIC_NAMES: tuple[str, ...] = ("roc_auc", "pr_auc", "brier", "log_loss", "reference_mae")
METRIC_HEADERS: tuple[str, ...] = ("ROC-AUC", "PR-AUC", "Brier", "log loss", "MAE vs MC")
TOP_FEATURES = 5

type Spread = dict[str, dict[str, dict[str, float]]]


def markdown_row(cells: Sequence[str]) -> str:
    """One Markdown table row.

    >>> markdown_row(["a", "b"])
    '| a | b |'
    """
    return "| " + " | ".join(cells) + " |"


def scores_table(scores: Sequence[RunScore]) -> str:
    """Markdown table with one row per variant and model, metrics to three decimals.

    >>> print(scores_table([]))
    | variante | modelo | linhas de treino | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
    |---|---|---|---|---|---|---|---|
    """
    header = ("variante", "modelo", "linhas de treino", *METRIC_HEADERS)
    lines = [markdown_row(header), markdown_row(["---"] * len(header))]
    for score in scores:
        metrics = [f"{getattr(score, name):.3f}" for name in METRIC_NAMES]
        lines.append(markdown_row([score.variant, score.model, str(score.train_rows), *metrics]))
    return "\n".join(lines)


def seed_spread(scores: Sequence[RunScore]) -> Spread:
    """Mean and population standard deviation of each metric per model, across seeds.

    >>> seed_spread([])
    {}
    """
    by_model: dict[str, list[RunScore]] = {}
    for score in scores:
        by_model.setdefault(score.model, []).append(score)
    return {
        model: {
            name: {
                "mean": statistics.fmean(getattr(score, name) for score in runs),
                "std": statistics.pstdev(getattr(score, name) for score in runs),
            }
            for name in METRIC_NAMES
        }
        for model, runs in by_model.items()
    }


def spread_table(spread: Spread) -> str:
    """Markdown table of ``mean ± std`` per model and metric.

    >>> print(spread_table({}))
    | modelo | ROC-AUC | PR-AUC | Brier | log loss | MAE vs MC |
    |---|---|---|---|---|---|
    """
    header = ("modelo", *METRIC_HEADERS)
    lines = [markdown_row(header), markdown_row(["---"] * len(header))]
    for model, metrics in spread.items():
        cells = [f"{metrics[n]['mean']:.3f} ± {metrics[n]['std']:.3f}" for n in METRIC_NAMES]
        lines.append(markdown_row([model, *cells]))
    return "\n".join(lines)


def rank_correlation(first: Mapping[str, float], second: Mapping[str, float]) -> float:
    """Spearman correlation between two feature importance rankings over the same features.

    >>> rank_correlation({"a": 3.0, "b": 2.0, "c": 1.0}, {"a": 0.9, "b": 0.5, "c": 0.1})
    1.0
    """
    if set(first) != set(second):
        raise ValueError(
            f"rankings cover different features: {sorted(set(first) ^ set(second))}; "
            "expected the same feature names in both"
        )
    names = sorted(first)
    ranks_first = pd.Series([first[name] for name in names]).rank()
    ranks_second = pd.Series([second[name] for name in names]).rank()
    return float(np.corrcoef(ranks_first, ranks_second)[0, 1])


def mean_rank_correlation(importance_by_seed: Mapping[int, Mapping[str, float]]) -> float:
    """Mean Spearman correlation over every pair of seeds.

    >>> mean_rank_correlation({0: {"a": 2.0, "b": 1.0}, 1: {"a": 1.0, "b": 2.0}})
    -1.0
    """
    rankings = list(importance_by_seed.values())
    if len(rankings) < 2:  # noqa: PLR2004 - a correlation needs a pair
        raise ValueError(f"need importance rankings from at least 2 seeds, got {len(rankings)}")
    pairs = itertools.combinations(rankings, 2)
    return statistics.fmean(rank_correlation(first, second) for first, second in pairs)


def top_features(importance: Mapping[str, float], k: int = TOP_FEATURES) -> list[str]:
    """The ``k`` features with the largest importance, largest first.

    >>> top_features({"a": 1.0, "b": 3.0, "c": 2.0}, k=2)
    ['b', 'c']
    """
    return sorted(importance, key=lambda name: -importance[name])[:k]


def stability_section(stability: StabilityResult) -> str:
    """Markdown: metric spread across seeds, SHAP top features per seed, rank agreement.

    >>> print(stability_section(result))  # doctest: +SKIP
    """
    lines = [spread_table(seed_spread(stability.scores)), ""]
    for seed, importance in stability.importance_by_seed.items():
        lines.append(f"- semente {seed}: " + ", ".join(top_features(importance)))
    correlation = mean_rank_correlation(stability.importance_by_seed)
    lines.append(f"\nCorrelação de Spearman média entre as ordens SHAP: {correlation:.3f}")
    return "\n".join(lines)


def summary_markdown(
    learning_curve: Sequence[RunScore], ablation: Sequence[RunScore], stability: StabilityResult
) -> str:
    """The whole experiment log as one Markdown document.

    >>> summary_markdown(curve, ablation, stability).startswith("# Experimentos")  # doctest: +SKIP
    True
    """
    sections = [
        "# Experimentos (RF17)",
        "Rótulo: TPK. Teste por encontro, o mesmo split do relatório de métricas.",
        "## Curva de aprendizado",
        scores_table(learning_curve),
        "## Ablação de features",
        scores_table(ablation),
        "## Estabilidade entre sementes",
        stability_section(stability),
    ]
    return "\n\n".join(sections) + "\n"


def summary_document(
    learning_curve: Sequence[RunScore], ablation: Sequence[RunScore], stability: StabilityResult
) -> dict[str, object]:
    """Plain dicts and lists, ready for ``json.dumps``.

    >>> summary_document([], [], result)["learning_curve"]  # doctest: +SKIP
    []
    """
    return {
        "learning_curve": [asdict(score) for score in learning_curve],
        "ablation": [asdict(score) for score in ablation],
        "stability": {
            "scores": [asdict(score) for score in stability.scores],
            "spread": seed_spread(stability.scores),
            "importance_by_seed": {str(k): v for k, v in stability.importance_by_seed.items()},
            "mean_rank_correlation": mean_rank_correlation(stability.importance_by_seed),
        },
    }
