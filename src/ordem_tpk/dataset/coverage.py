"""Coverage of a generated set: rows per party NEX band x strongest-threat VD band, the
VD/NEX ratio range and the TPK rate, printed after every generation so empty regions show.
"""

from collections import Counter
from collections.abc import Sequence

from ordem_tpk.dataset.generate import DatasetRow
from ordem_tpk.dataset.generation_tracking import NEX_BAND_WIDTH, nex_band, tpk_rate_by_nex_band

# Upper edges of the strongest-threat VD bands; the last band is open. The catalog prints VD
# in steps of 20, and 160 has a band of its own: both VD 160 threats are excluded (ADR 0003).
CHALLENGE_BAND_EDGES = (40, 80, 140, 160)
NEX_BANDS = tuple(nex_band(low) for low in range(0, 100, NEX_BAND_WIDTH))


def challenge_band(challenge_value: float) -> str:
    """The VD band of an encounter's strongest threat, as a column label.

    >>> challenge_band(160), challenge_band(180)
    ('vd_141_160', 'vd_161_up')
    """
    low = 0
    for edge in CHALLENGE_BAND_EDGES:
        if challenge_value <= edge:
            return f"vd_{low:03d}_{edge:03d}"
        low = edge + 1
    return f"vd_{low:03d}_up"


def coverage_report(rows: Sequence[DatasetRow]) -> str:
    """The NEX x VD cross-tab, every band shown even when empty, then the ratio range and
    TPK rate.

    ``print(coverage_report(rows))``
    """
    if not rows:
        return "coverage: no rows"
    return "\n".join([*_cross_tab_lines(rows), *_summary_lines(rows)])


def _cross_tab_lines(rows: Sequence[DatasetRow]) -> list[str]:
    columns = [challenge_band(edge) for edge in (*CHALLENGE_BAND_EDGES, 10_000)]
    counts = Counter(
        (nex_band(row["nex_mean"]), challenge_band(row["challenge_value_max"])) for row in rows
    )
    lines = [f"{'':10}" + "".join(f"{column:>12}" for column in columns)]
    for band in NEX_BANDS:
        lines.append(f"{band:10}" + "".join(f"{counts[band, c]:>12}" for c in columns))
    return lines


def _summary_lines(rows: Sequence[DatasetRow]) -> list[str]:
    ratios = [row["challenge_to_nex_ratio"] for row in rows]
    return [
        f"challenge_to_nex_ratio: {min(ratios):.2f} to {max(ratios):.2f}",
        f"tpk_rate: {tpk_rate_by_nex_band(rows)['tpk_rate']:.3f}",
    ]
