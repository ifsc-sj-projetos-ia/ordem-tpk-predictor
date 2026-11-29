"""The region of feature space the model was trained on, and the warning for leaving it.

Bounds are percentiles of each feature over the simulated training set, written to
configs/training_region.yaml by scripts/compute_training_region.py. An encounter with any
feature outside them is "fora do que o modelo viu no treino" (RF02.f): the model only
interpolates between simulated combats, so there the Monte Carlo becomes the main answer.
"""

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ordem_tpk.demo.labels import FEATURE_LABELS, label

# Each bound leaves out 0.5% of the training encounters: about 6% of them have some feature
# beyond one bound, while the 1st-99th band flagged 13% of the training set itself.
DEFAULT_QUANTILES = (0.005, 0.995)

type TrainingRegion = Mapping[str, tuple[float, float]]

OUT_OF_TRAINING_HEADLINE = (
    "Fora do que o modelo viu no treino: em pelo menos uma medida, este encontro sai da faixa "
    "que cobre 99% dos combates simulados usados para treinar o modelo, e ali a previsão "
    "instantânea pode errar. A resposta principal passa a ser a simulação Monte Carlo."
)


@dataclass(frozen=True)
class OutOfRange:
    """One feature of an encounter outside its training bounds."""

    feature: str
    value: float
    low: float
    high: float


def quantile(values: Sequence[float], fraction: float) -> float:
    """The ``fraction`` quantile with linear interpolation (numpy's and pandas' default).

    >>> quantile([1.0, 2.0, 3.0, 4.0], 0.5)
    2.5
    """
    if not values or not 0 <= fraction <= 1:
        raise ValueError(
            f"quantile needs values and a fraction in [0, 1]; got {len(values)} values "
            f"and fraction {fraction!r}"
        )
    ordered = sorted(values)
    position = fraction * (len(ordered) - 1)
    below = math.floor(position)
    above = min(below + 1, len(ordered) - 1)
    return ordered[below] + (ordered[above] - ordered[below]) * (position - below)


def training_region(
    columns: Mapping[str, Sequence[float]], quantiles: tuple[float, float] = DEFAULT_QUANTILES
) -> dict[str, tuple[float, float]]:
    """``feature -> (low, high)`` percentile bounds of each training column.

    ``training_region({"threat_count": counts})["threat_count"] == (1.0, 7.0)``
    """
    low, high = quantiles
    return {
        name: (quantile(values, low), quantile(values, high)) for name, values in columns.items()
    }


def training_maxima(columns: Mapping[str, Sequence[float]]) -> dict[str, float]:
    """``feature -> largest value`` of each training column, untrimmed.

    The percentile bounds trim the tails; a hard limit such as "the most threats any training
    encounter had" needs the real maximum.
    >>> training_maxima({"threat_count": [1.0, 10.0, 3.0]})
    {'threat_count': 10.0}
    """
    return {name: max(values) for name, values in columns.items()}


def region_document(
    region: TrainingRegion,
    quantiles: tuple[float, float],
    source: str,
    maxima: Mapping[str, float] | None = None,
) -> dict[str, Any]:
    """The YAML-ready mapping written to configs/training_region.yaml.

    ``parse_training_region(region_document(region, (0.005, 0.995), "x.parquet")) == region``
    """
    document: dict[str, Any] = {
        "source": source,
        "quantiles": list(quantiles),
        "bounds": {
            name: {"low": round(low, 4), "high": round(high, 4)}
            for name, (low, high) in region.items()
        },
    }
    if maxima is not None:
        document["maxima"] = {name: round(value, 4) for name, value in maxima.items()}
    return document


def parse_training_maxima(document: object) -> dict[str, float]:
    """The untrimmed ``maxima`` of a training-region document; ValueError when malformed.

    ``parse_training_maxima(yaml.safe_load(text))["threat_count"] == 10.0``
    """
    maxima = document.get("maxima") if isinstance(document, dict) else None
    if not isinstance(maxima, dict) or not all(
        isinstance(value, int | float) for value in maxima.values()
    ):
        raise ValueError(
            f"training region must have a 'maxima' mapping of feature: number, got {document!r}"
        )
    return {str(name): float(value) for name, value in maxima.items()}


def parse_training_region(document: object) -> dict[str, tuple[float, float]]:
    """The bounds of a training-region document; ValueError naming a malformed entry.

    ``parse_training_region(yaml.safe_load(text))["threat_count"]``
    """
    bounds = document.get("bounds") if isinstance(document, dict) else None
    if not isinstance(bounds, dict):
        raise ValueError(f"training region must have a 'bounds' mapping, got {document!r}")
    return {str(name): _bound_pair(name, entry) for name, entry in bounds.items()}


def _bound_pair(name: object, entry: object) -> tuple[float, float]:
    if not isinstance(entry, dict) or not all(
        isinstance(entry.get(key), int | float) for key in ("low", "high")
    ):
        raise ValueError(f"bounds of {name!r} must be {{low: number, high: number}}, got {entry!r}")
    low, high = float(entry["low"]), float(entry["high"])
    if low > high:
        raise ValueError(f"bounds of {name!r} must have low <= high, got {entry!r}")
    return low, high


def outside_training(features: Mapping[str, float], region: TrainingRegion) -> list[OutOfRange]:
    """The features outside their training bounds, in region order; empty when inside.

    ``outside_training({"threat_count": 12.0, ...}, region)[0].feature == "threat_count"``
    """
    return [
        OutOfRange(name, features[name], low, high)
        for name, (low, high) in region.items()
        if name in features and not low <= features[name] <= high
    ]


def _number(value: float) -> str:
    shown = f"{value:.0f}" if float(value).is_integer() else f"{value:.1f}"
    return shown.replace(".", ",")


def out_of_training_lines(outside: Sequence[OutOfRange]) -> list[str]:
    """One plain-Portuguese line per feature out of range, for under the headline.

    ``out_of_training_lines([OutOfRange("threat_count", 12, 1, 7)])``
    -> ``["Número de ameaças: 12 (no treino: de 1 a 7)"]``
    """
    return [
        f"{label(FEATURE_LABELS, item.feature)}: {_number(item.value)} "
        f"(no treino: de {_number(item.low)} a {_number(item.high)})"
        for item in outside
    ]
