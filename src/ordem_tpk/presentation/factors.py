"""Why an encounter is dangerous, in table language: values a GM recognises, not feature names.

Each sentence states the encounter's own value (e.g. "As ameaças derrubam o grupo em cerca
de 2,4 rodadas") and, when the trained model weighed it, whether it raises or lowers the risk.
"""

from collections.abc import Callable, Mapping, Sequence

from ordem_tpk.demo.labels import FEATURE_LABELS, label
from ordem_tpk.presentation.wording import decimal_text

# A contribution this large (log-odds) moves the risk a lot; smaller ones move it a little.
STRONG_CONTRIBUTION = 1.0
RACE_FEATURES = ("rounds_for_threats_to_drop_party", "rounds_for_party_to_drop_threats")


def _whole(value: float) -> str:
    return str(round(value))


def _one_place(value: float) -> str:
    return decimal_text(value, 1)


# feature -> (sentence template with {value}, how to print the value)
FACTOR_SENTENCES: Mapping[str, tuple[str, Callable[[float], str]]] = {
    "rounds_for_threats_to_drop_party": (
        "As ameaças derrubam o grupo em cerca de {value} rodadas",
        _one_place,
    ),
    "rounds_for_party_to_drop_threats": (
        "O grupo derruba as ameaças em cerca de {value} rodadas",
        _one_place,
    ),
    "challenge_value_max": ("A ameaça mais forte tem VD {value}", _whole),
    "challenge_value_sum": ("As ameaças somam VD {value}", _whole),
    "threat_defense_mean": ("A Defesa média das ameaças é {value}", _one_place),
    "party_defense_mean": ("A Defesa média dos agentes é {value}", _one_place),
    "party_damage_per_round": ("O grupo causa cerca de {value} de dano por rodada", _one_place),
    "threat_damage_per_round": (
        "As ameaças causam cerca de {value} de dano por rodada",
        _one_place,
    ),
    "party_hit_points_min": ("O agente mais frágil tem {value} PV", _whole),
    "party_hit_points_total": ("Os agentes somam {value} PV", _whole),
    "threat_hit_points_total": ("As ameaças somam {value} PV", _whole),
    "threat_count": ("São {value} ameaças", _whole),
    "party_size": ("São {value} agentes", _whole),
    "n_combatant": ("Combatentes no grupo: {value}", _whole),
    "n_specialist": ("Especialistas no grupo: {value}", _whole),
    "n_occultist": ("Ocultistas no grupo: {value}", _whole),
    "nex_mean": ("O NEX médio do grupo é {value}%", _whole),
}


def factor_fact(feature: str, value: float) -> str:
    """The encounter's value of one feature as a sentence; unknown features use their label.

    >>> factor_fact("challenge_value_max", 60.0)
    'A ameaça mais forte tem VD 60'
    >>> factor_fact("challenge_to_nex_ratio", 1.0)
    'Razão VD/NEX: 1,0'
    """
    template, printer = FACTOR_SENTENCES.get(
        feature, (f"{label(FEATURE_LABELS, feature)}: {{value}}", _one_place)
    )
    return template.format(value=printer(value))


def factor_effect(contribution: float) -> str:
    """Direction and rough size of a factor's push on the TPK risk.

    >>> factor_effect(1.4), factor_effect(-0.3)
    ('aumenta muito o perigo', 'reduz um pouco o perigo')
    """
    direction = "aumenta" if contribution > 0 else "reduz"
    size = "muito" if abs(contribution) >= STRONG_CONTRIBUTION else "um pouco"
    return f"{direction} {size} o perigo"


def why_lines(factors: Sequence[tuple[str, float]], features: Mapping[str, float]) -> list[str]:
    """Who drops whom first, then the model's other top factors, each with its effect.

    The race between the two sides needs only the features, so it shows even without a model
    (``factors`` empty); a race line the model also weighed gets that factor's effect.
    ``why_lines(prediction.top_factors, assessment.features)[0]``
    """
    weights = dict(factors)
    others = [feature for feature, _ in factors if feature not in RACE_FEATURES]
    return [
        _line(feature, features[feature], weights.get(feature)) for feature in RACE_FEATURES
    ] + [_line(feature, features[feature], weights[feature]) for feature in others]


def _line(feature: str, value: float, contribution: float | None) -> str:
    fact = factor_fact(feature, value)
    return fact if contribution is None else f"{fact}: {factor_effect(contribution)}"
