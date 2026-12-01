"""The coverage report shows every NEX x VD band, empty ones too, with ratio range and TPK rate."""

import pytest

from ordem_tpk.dataset.coverage import challenge_band, coverage_report


@pytest.mark.parametrize(
    ("challenge_value", "band"),
    [(10, "vd_000_040"), (40, "vd_000_040"), (60, "vd_041_080"), (160, "vd_141_160")],
)
def test_challenge_bands_close_at_their_upper_edge(challenge_value: int, band: str) -> None:
    assert challenge_band(challenge_value) == band


def test_the_last_challenge_band_is_open() -> None:
    assert challenge_band(400) == challenge_band(180) == "vd_161_up"


def test_report_counts_rows_per_cell_and_keeps_empty_bands() -> None:
    rows = [
        {"nex_mean": 5.0, "challenge_value_max": 20, "challenge_to_nex_ratio": 0.5, "tpk": 1},
        {"nex_mean": 10.0, "challenge_value_max": 40, "challenge_to_nex_ratio": 2.5, "tpk": 0},
        {"nex_mean": 99.0, "challenge_value_max": 400, "challenge_to_nex_ratio": 1.0, "tpk": 0},
    ]
    header, *table = coverage_report(rows).splitlines()
    assert header.split() == ["vd_000_040", "vd_041_080", "vd_081_140", "vd_141_160", "vd_161_up"]
    assert table[0].split() == ["nex_00_19", "2", "0", "0", "0", "0"]
    assert table[2].split() == ["nex_40_59", "0", "0", "0", "0", "0"]
    assert table[4].split() == ["nex_80_99", "0", "0", "0", "0", "1"]
    assert table[5:] == ["challenge_to_nex_ratio: 0.50 to 2.50", "tpk_rate: 0.333"]


def test_report_of_no_rows_says_so() -> None:
    assert coverage_report([]) == "coverage: no rows"
