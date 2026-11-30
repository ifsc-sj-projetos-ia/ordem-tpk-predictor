"""Portuguese sentences around a risk number: verdict, frequency, intervals and notices.

Pure helpers shared by every demo screen. The wording
follows RF01.j: every number is an estimate under simulated conditions, and no sentence
promises that an encounter is safe or that nobody dies.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from math import floor, sqrt

from ordem_tpk.demo.formatting import format_count, format_decimal, format_probability
from ordem_tpk.demo.labels import BALANCE_LABELS, label

# RF01.h: above this gap in P(TPK) between model and Monte Carlo, Monte Carlo leads. Ten
# percentage points is about three Wilson half-widths at 1000 simulations near 30%, so a
# larger gap is the model being wrong, not simulation noise.
DISAGREEMENT_THRESHOLD = 0.10
# Two-sided 95% normal quantile for the Wilson interval (RF01.g).
Z_95 = 1.96


@dataclass(frozen=True)
class Verdict:
    """One RF01.b band of P(TPK): code name, Portuguese label and written range."""

    name: str
    label: str
    band: str


CALM = Verdict("calm", "Tranquilo", "P(TPK) abaixo de 5%")
TENSE = Verdict("tense", "Tenso", "P(TPK) entre 5% e 15%")
DANGEROUS = Verdict("dangerous", "Perigoso", "P(TPK) entre 15% e 35%")
DEADLY = Verdict("deadly", "Mortal", "P(TPK) acima de 35%")
VERDICT_BANDS_TEXT = (
    "Faixas de P(TPK): tranquilo abaixo de 5%, tenso de 5% a 15%, "
    "perigoso de 15% a 35%, mortal acima de 35%."
)


def verdict_for(p_tpk: float) -> Verdict:
    """The RF01.b band of ``p_tpk``; 5% and 15% open the next band, 35% stays dangerous.

    >>> verdict_for(0.12).label
    'Tenso'
    """
    if p_tpk < 0.05:  # noqa: PLR2004 - band edges are the RF01.b spec, written above
        return CALM
    if p_tpk < 0.15:  # noqa: PLR2004
        return TENSE
    if p_tpk <= 0.35:  # noqa: PLR2004
        return DANGEROUS
    return DEADLY


def per_hundred(probability: float) -> int:
    """``probability`` as a whole count out of 100, rounding halves up.

    >>> per_hundred(0.125)
    13
    """
    return floor(probability * 100 + 0.5)


def _out_of_hundred(probability: float) -> str:
    count = per_hundred(probability)
    # "0 in 100" would read as a promise; below one in a hundred is still a chance.
    return "menos de 1" if count == 0 else f"cerca de {count}"


def tpk_frequency_text(p_tpk: float) -> str:
    """RF01.a: P(TPK) as a natural frequency.

    >>> tpk_frequency_text(0.12)
    'Em 100 combates assim, a party inteira cai em cerca de 12.'
    """
    return f"Em 100 combates assim, a party inteira cai em {_out_of_hundred(p_tpk)}."


def death_frequency_text(p_any_death: float) -> str:
    """RF01.a: P(at least one death) as a natural frequency.

    >>> death_frequency_text(0.3)
    'Em 100 combates assim, pelo menos um agente morre em cerca de 30.'
    """
    return f"Em 100 combates assim, pelo menos um agente morre em {_out_of_hundred(p_any_death)}."


def wilson_interval(successes: int, trials: int, z: float = Z_95) -> tuple[float, float]:
    """Wilson score interval of a binomial rate; stays inside [0, 1] even at 0 or N hits.

    >>> [round(bound, 3) for bound in wilson_interval(120, 1000)]
    [0.101, 0.142]
    """
    if trials < 1 or not 0 <= successes <= trials:
        raise ValueError(
            f"need trials >= 1 and 0 <= successes <= trials, got {successes=} {trials=}"
        )
    rate = successes / trials
    spread = z * z / trials
    center = (rate + spread / 2) / (1 + spread)
    half_width = z * sqrt(rate * (1 - rate) / trials + spread / (4 * trials)) / (1 + spread)
    return max(0.0, center - half_width), min(1.0, center + half_width)


def rate_with_interval(rate: float, simulations: int) -> str:
    """A Monte Carlo rate followed by its 95% Wilson interval.

    ``rate`` is a count over ``simulations``, so the count is recovered by rounding.
    >>> rate_with_interval(0.12, 1000)
    '12,0% (10,1–14,2%)'
    """
    low, high = wilson_interval(round(rate * simulations), simulations)
    return f"{format_probability(rate)} ({format_decimal(low * 100, 1)}–{format_probability(high)})"


def monte_carlo_text(rate: float, simulations: int) -> str:
    """RF01.g: a Monte Carlo rate with its 95% Wilson interval and N.

    >>> monte_carlo_text(0.12, 1000)
    '12,0% (10,1–14,2%), 1.000 simulações'
    """
    return f"{rate_with_interval(rate, simulations)}, {format_count(simulations)} simulações"


@dataclass(frozen=True)
class Limitation:
    """One mechanic the simulator leaves out (RF01.e) and how it usually moves the risk."""

    name: str
    summary: str
    effect: str


LIMITATIONS: tuple[Limitation, ...] = (
    Limitation(
        "ritual",
        "rituais",
        "Ameaças que conjuram rituais tendem a ser mais perigosas do que o número mostra; "
        "agentes com rituais de cura ou de dano tendem a sobreviver mais.",
    ),
    Limitation(
        "sanity",
        "Sanidade/enlouquecer",
        "Criaturas que atacam a Sanidade tendem a ser mais perigosas do que o número mostra.",
    ),
    Limitation(
        "class_power",
        "poderes de classe e trilha",
        "Agentes com poderes e trilha tendem a sobreviver mais, sobretudo em NEX alto.",
    ),
    Limitation(
        "positioning",
        "posicionamento/cobertura/fuga",
        "Uma party que usa cobertura ou foge a tempo tende a sobreviver mais; ameaças que "
        "voam ou emboscam tendem a ser mais perigosas.",
    ),
    Limitation(
        "defensive_reaction",
        "reações defensivas (esquiva, bloqueio)",
        "Agentes com esquiva ou bloqueio tendem a sobreviver mais.",
    ),
    Limitation(
        "special_ability",
        "habilidades especiais das criaturas",
        "Criaturas com habilidades especiais tendem a ser mais perigosas do que o número mostra.",
    ),
)


def limitations_notice(limitations: Sequence[Limitation] = LIMITATIONS) -> str:
    """RF01.e: the short fixed notice of what the simulator does not model.

    ``limitations_notice()`` starts "Estimativa do simulador de combate. Não considera rituais"
    """
    names = [limitation.summary for limitation in limitations]
    listed = ", ".join(names[:-1]) + f" nem {names[-1]}" if len(names) > 1 else names[0]
    return f"Estimativa do simulador de combate. Não considera {listed}."


def limitation_effects(limitations: Sequence[Limitation] = LIMITATIONS) -> list[str]:
    """RF01.e: one line per left-out mechanic with its typical direction of effect.

    ``limitation_effects()[0].startswith("Rituais: ")``
    """
    return [
        f"{limitation.summary[0].upper()}{limitation.summary[1:]}: {limitation.effect}"
        for limitation in limitations
    ]


# Rulebook p. 177 bands that announce a mild fight, and those that announce a hard one.
_BOOK_MILD = frozenset({"very_easy", "easy", "balanced"})
_BOOK_HARD = frozenset({"hard", "very_hard"})


def book_disagreement(balance_category: str, p_tpk: float) -> str | None:
    """RF01.d: one sentence when the rulebook band and the simulated verdict disagree.

    They disagree when the book says at most "balanced" and the verdict is dangerous or
    deadly, or the book says "hard" or worse and the verdict is calm.
    ``book_disagreement("balanced", 0.5)`` starts 'O livro chama este encontro de "Equilibrado"'
    """
    if balance_category not in _BOOK_MILD | _BOOK_HARD:
        raise ValueError(
            f"unknown balance category {balance_category!r}; "
            f"expected one of {sorted(_BOOK_MILD | _BOOK_HARD)}"
        )
    book = label(BALANCE_LABELS, balance_category)
    verdict = verdict_for(p_tpk)
    if balance_category in _BOOK_MILD and verdict in (DANGEROUS, DEADLY):
        return (
            f'O livro chama este encontro de "{book}", mas nas condições simuladas a party '
            f"inteira cai em {format_probability(p_tpk)} dos combates, porque a conta do livro "
            "supõe agentes com poderes de classe e rituais, que o simulador não usa."
        )
    if balance_category in _BOOK_HARD and verdict == CALM:
        return (
            f'O livro chama este encontro de "{book}", mas nas condições simuladas o TPK '
            f"estimado fica em {format_probability(p_tpk)}, porque a conta do livro olha só "
            "VD e NEX, e não a Defesa, os PV e o dano de cada lado."
        )
    return None


def model_disagreement(
    model_p_tpk: float, simulated_p_tpk: float, threshold: float = DISAGREEMENT_THRESHOLD
) -> str | None:
    """RF01.h: a notice when model and Monte Carlo P(TPK) differ by more than ``threshold``.

    ``model_disagreement(0.10, 0.30)`` says Monte Carlo becomes the main answer.
    """
    gap = abs(model_p_tpk - simulated_p_tpk)
    if gap <= threshold:
        return None
    return (
        f"O modelo estima {format_probability(model_p_tpk)} e a simulação "
        f"{format_probability(simulated_p_tpk)}: a diferença de "
        f"{format_decimal(gap * 100, 1)} p.p. passa do limite de "
        f"{format_decimal(threshold * 100, 0)} p.p., então a resposta principal passa a ser "
        "a simulação, que joga os combates de fato."
    )


def monte_carlo_leads(
    model_p_tpk: float | None,
    simulated_p_tpk: float | None,
    threshold: float = DISAGREEMENT_THRESHOLD,
) -> bool:
    """Whether Monte Carlo is the main answer: no usable model, or a disagreement (RF01.h).

    Pass ``model_p_tpk=None`` when the model is missing, failed or the encounter is outside
    its training region (RF02.f).
    >>> monte_carlo_leads(None, None), monte_carlo_leads(0.2, None), monte_carlo_leads(0.1, 0.3)
    (True, False, True)
    """
    if model_p_tpk is None:
        return True
    if simulated_p_tpk is None:
        return False
    return abs(model_p_tpk - simulated_p_tpk) > threshold


OUTSIDE_TRAINING_NOTICE = (
    "Este encontro está fora do que o modelo viu no treino: o modelo só aprendeu com "
    "encontros sorteados dentro dos limites abaixo, então aqui a resposta principal é a "
    "simulação Monte Carlo."
)

# The out-of-distribution detector (model.ood) has no per-feature reason to list.
FAR_FROM_TRAINING_NOTICE = (
    "Este encontro fica longe dos combates simulados que treinaram o modelo. "
    "Aqui vale mais a simulação Monte Carlo."
)


def rulebook_sum_text(challenge_value_sum: float, nex_sum: float) -> str:
    """RF01.c: what the rulebook p. 177 rule compares, with the sum done on screen.

    >>> rulebook_sum_text(80, 60)
    'Livro p. 177: soma do VD das ameaças ÷ soma do NEX dos agentes = 80 ÷ 60 = 1,33.'
    """
    if nex_sum <= 0:
        raise ValueError(f"nex_sum must be > 0 for a party of agents, got {nex_sum!r}")
    ratio = format_decimal(challenge_value_sum / nex_sum)
    return (
        "Livro p. 177: soma do VD das ameaças ÷ soma do NEX dos agentes = "
        f"{challenge_value_sum:g} ÷ {nex_sum:g} = {ratio}."
    )
