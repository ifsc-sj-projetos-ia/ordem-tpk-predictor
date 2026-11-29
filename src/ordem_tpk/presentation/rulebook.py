"""The rulebook p. 177 reading on screen: the sum, its band, and when the simulator disagrees."""

from collections.abc import Mapping

from ordem_tpk.demo.labels import BALANCE_LABELS, label
from ordem_tpk.presentation.wording import decimal_text, natural_frequency, verdict_for

RULE_SENTENCE = "Soma do VD das ameaças ÷ soma do NEX dos agentes (livro p. 177)"
# Rulebook bands that promise a manageable fight, and verdicts that contradict that promise.
GENTLE_BANDS = frozenset({"very_easy", "easy", "balanced"})
HARSH_VERDICTS = frozenset({"perigoso", "mortal"})
HARSH_BANDS = frozenset({"hard", "very_hard"})

LIMITATIONS = (
    "Estimativa nas condições simuladas. O simulador não considera rituais, Sanidade, poderes "
    "de classe e trilha, posicionamento, fuga, reações defensivas nem habilidades especiais das "
    "ameaças: agentes com cura ou reações tendem a sobreviver mais, e ameaças que conjuram "
    "rituais tendem a ser mais perigosas do que o número mostra."
)


def rulebook_arithmetic(challenge_sum: float, nex_sum: float, ratio: float) -> str:
    """The p. 177 sum written out.

    >>> rulebook_arithmetic(60.0, 60.0, 1.0)
    'VD 60 ÷ NEX 60 = 1,00'
    """
    return f"VD {round(challenge_sum)} ÷ NEX {round(nex_sum)} = {decimal_text(ratio)}"


def band_anchors(balance: Mapping[str, float]) -> str:
    """The rulebook's reference ratios, so the audience can place the sum.

    >>> band_anchors({"easy": 0.5, "balanced": 1.0, "hard": 1.5})
    'Fácil 0,5 · Equilibrado 1,0 · Difícil 1,5'
    """
    return " · ".join(
        f"{label(BALANCE_LABELS, band)} {decimal_text(balance[band], 1)}"
        for band in ("easy", "balanced", "hard")
    )


def disagreement(category: str, p_tpk: float) -> str | None:
    """One sentence when the rulebook band and the simulated risk tell different stories.

    >>> disagreement("balanced", 0.85)
    'O livro chama de Equilibrado, mas o grupo inteiro cai em cerca de 85 em 100 combates.'
    >>> disagreement("balanced", 0.10) is None
    True
    """
    word = verdict_for(p_tpk).word
    book = label(BALANCE_LABELS, category)
    frequency = natural_frequency(p_tpk)
    if category in GENTLE_BANDS and word in HARSH_VERDICTS:
        return f"O livro chama de {book}, mas o grupo inteiro cai em {frequency} combates."
    if category in HARSH_BANDS and word == "tranquilo":
        return f"O livro chama de {book}, mas o grupo inteiro cai em só {frequency} combates."
    return None
