from ordem_tpk.demo.formatting import (
    format_count,
    format_decimal,
    format_probability,
    format_seconds,
)


def test_probability_uses_decimal_comma() -> None:
    assert format_probability(0.2734) == "27,3%"
    assert format_probability(1.0) == "100,0%"


def test_decimal_digits() -> None:
    assert format_decimal(1.3333) == "1,33"
    assert format_decimal(0.26, 1) == "0,3"


def test_count_separates_thousands() -> None:
    assert format_count(1000) == "1.000"
    assert format_count(999) == "999"


def test_format_seconds_uses_a_decimal_comma() -> None:
    assert format_seconds(0.4567) == "0,46 s"
