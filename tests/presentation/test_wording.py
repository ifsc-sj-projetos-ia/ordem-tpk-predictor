import pytest

from ordem_tpk.presentation.wording import (
    decimal_text,
    interval_text,
    natural_frequency,
    seconds_text,
    verdict_for,
    verdict_legend,
    wilson_interval,
)


@pytest.mark.parametrize(
    ("p_tpk", "word"),
    [(0.0, "tranquilo"), (0.049, "tranquilo"), (0.05, "tenso"), (0.2, "perigoso"), (1.0, "mortal")],
)
def test_verdict_bands(p_tpk: float, word: str) -> None:
    assert verdict_for(p_tpk).word == word


def test_verdict_always_has_a_color_and_band() -> None:
    verdict = verdict_for(0.9)
    assert verdict.color.startswith("#")
    assert verdict.band == "mais de 35%"


def test_legend_lists_every_band_in_order() -> None:
    assert verdict_legend() == (
        "tranquilo: menos de 5% · tenso: 5% a 15% · perigoso: 15% a 35% · mortal: mais de 35%"
    )


@pytest.mark.parametrize(
    ("probability", "text"),
    [
        (0.0, "cerca de 0 em 100"),
        (0.001, "menos de 1 em 100"),
        (0.123, "cerca de 12 em 100"),
        (0.998, "mais de 99 em 100"),
        (1.0, "cerca de 100 em 100"),
    ],
)
def test_natural_frequency_never_rounds_to_certainty(probability: float, text: str) -> None:
    assert natural_frequency(probability) == text


def test_rejects_probability_outside_unit_interval() -> None:
    with pytest.raises(ValueError, match=r"probability must be a float in \[0, 1\], got 1.2"):
        verdict_for(1.2)


def test_wilson_interval_matches_textbook_value() -> None:
    low, high = wilson_interval(0.5, 1000)
    assert low == pytest.approx(0.4691, abs=1e-4)
    assert high == pytest.approx(0.5309, abs=1e-4)


def test_wilson_interval_stays_inside_unit_interval() -> None:
    low, high = wilson_interval(1.0, 1000)
    assert 0.996 < low < high <= 1.0
    assert wilson_interval(0.0, 1000)[0] == pytest.approx(0.0, abs=1e-12)


def test_wilson_interval_needs_a_trial() -> None:
    with pytest.raises(ValueError, match="trials must be an int >= 1, got 0"):
        wilson_interval(0.5, 0)


def test_texts_use_decimal_comma() -> None:
    assert interval_text(0.5, 1000) == "entre 46,9% e 53,1%"
    assert seconds_text(0.4567) == "0,46 s"
    assert decimal_text(2.345, 1) == "2,3"
