"""Numbers in plain Portuguese for the projector: verdict word, frequencies and intervals.

The verdict bands follow docs/requisitos.md RF01.b. ``ordem_tpk.demo`` grows similar helpers
in parallel (demo/messages.py); the two can be unified once both land.
"""

import math
from dataclasses import dataclass

from ordem_tpk.demo.presentation import format_probability

# z for a two-sided 95% interval.
WILSON_Z_95 = 1.959964


@dataclass(frozen=True)
class Verdict:
    """A danger word, its band written out and the color it is shown in (never color alone)."""

    word: str
    band: str
    color: str


# Upper bound of P(TPK) for each verdict, lowest first; the last band has no upper bound.
VERDICT_BANDS: tuple[tuple[float, Verdict], ...] = (
    (0.05, Verdict("tranquilo", "menos de 5%", "#3ddc84")),
    (0.15, Verdict("tenso", "5% a 15%", "#ffd43b")),
    (0.35, Verdict("perigoso", "15% a 35%", "#ff922b")),
    (math.inf, Verdict("mortal", "mais de 35%", "#ff5c5c")),
)


def verdict_for(p_tpk: float) -> Verdict:
    """The verdict of a TPK probability.

    >>> verdict_for(0.2).word
    'perigoso'
    """
    _check_probability(p_tpk)
    return next(verdict for upper, verdict in VERDICT_BANDS if p_tpk < upper)


def verdict_legend() -> str:
    """All bands in one line, so the audience sees what each word means.

    >>> verdict_legend().split(" · ")[0]
    'tranquilo: menos de 5%'
    """
    return " · ".join(f"{verdict.word}: {verdict.band}" for _, verdict in VERDICT_BANDS)


def natural_frequency(probability: float, base: int = 100) -> str:
    """A probability as "x em 100", never rounding a non-zero risk to 0 or a non-certain one to 100.

    >>> natural_frequency(0.123), natural_frequency(0.998), natural_frequency(0.001)
    ('cerca de 12 em 100', 'mais de 99 em 100', 'menos de 1 em 100')
    """
    _check_probability(probability)
    count = round(probability * base)
    if count == base and probability < 1:
        return f"mais de {base - 1} em {base}"
    if count == 0 and probability > 0:
        return f"menos de 1 em {base}"
    return f"cerca de {count} em {base}"


def wilson_interval(rate: float, trials: int, z: float = WILSON_Z_95) -> tuple[float, float]:
    """Wilson score interval of an observed rate; stays inside [0, 1] even at 0 or 1.

    >>> [round(bound, 3) for bound in wilson_interval(0.0, 1000)]
    [0.0, 0.004]
    """
    _check_probability(rate)
    if trials < 1:
        raise ValueError(f"trials must be an int >= 1, got {trials!r}")
    spread = z * z / trials
    centre = (rate + spread / 2) / (1 + spread)
    half = z * math.sqrt(rate * (1 - rate) / trials + spread / (4 * trials)) / (1 + spread)
    return max(0.0, centre - half), min(1.0, centre + half)


def interval_text(rate: float, trials: int) -> str:
    """The 95% Wilson interval as Brazilian percentages.

    >>> interval_text(0.5, 1000)
    'entre 46,9% e 53,1%'
    """
    low, high = wilson_interval(rate, trials)
    return f"entre {format_probability(low)} e {format_probability(high)}"


def seconds_text(seconds: float) -> str:
    """Elapsed wall time with a decimal comma.

    >>> seconds_text(0.4567)
    '0,46 s'
    """
    return f"{seconds:.2f} s".replace(".", ",")


def decimal_text(value: float, places: int = 2) -> str:
    """A number with a decimal comma.

    >>> decimal_text(1.0), decimal_text(2.345, 1)
    ('1,00', '2,3')
    """
    return f"{value:.{places}f}".replace(".", ",")


def _check_probability(probability: float) -> None:
    if not 0.0 <= probability <= 1.0:
        raise ValueError(f"probability must be a float in [0, 1], got {probability!r}")
