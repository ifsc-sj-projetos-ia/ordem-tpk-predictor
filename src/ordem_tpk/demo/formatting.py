"""Numbers written the Brazilian way for the demo: decimal comma, dot between thousands."""


def format_decimal(value: float, digits: int = 2) -> str:
    """``value`` with ``digits`` decimals and a decimal comma.

    >>> format_decimal(1.3333)
    '1,33'
    """
    return f"{value:.{digits}f}".replace(".", ",")


def format_seconds(seconds: float) -> str:
    """Elapsed wall time with a decimal comma.

    >>> format_seconds(0.4567)
    '0,46 s'
    """
    return f"{format_decimal(seconds)} s"


def format_probability(probability: float) -> str:
    """A probability as a Brazilian percentage with one decimal.

    >>> format_probability(0.2734)
    '27,3%'
    """
    return f"{format_decimal(probability * 100, 1)}%"


def format_count(count: int) -> str:
    """An integer with a dot between thousands.

    >>> format_count(1000)
    '1.000'
    """
    return f"{count:,}".replace(",", ".")
