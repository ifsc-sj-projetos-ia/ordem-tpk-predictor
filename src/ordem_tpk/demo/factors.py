"""Why an encounter is dangerous, in table language: values a GM recognises, not feature names.

Each sentence states the encounter's own value (e.g. "As ameaças derrubam o grupo em cerca
de 2,4 rodadas") and, when the trained model weighed it, whether it raises or lowers the risk.
"""

from collections.abc import Callable, Mapping

from ordem_tpk.demo.formatting import format_decimal
from ordem_tpk.demo.labels import FEATURE_LABELS, label

# A contribution this large (log-odds) moves the risk a lot; smaller ones move it a little.
STRONG_CONTRIBUTION = 1.0


def _whole(value: float) -> str:
    return str(round(value))


def _one_place(value: float) -> str:
    return format_decimal(value, 1)


# Geometric midpoints between the interface's play levels, λ 2 / 5 / 15 (docs/adr/0013).
PLAY_LEVELS = ((10**0.5, "casual"), (75**0.5, "atenta"))


def _play_level(tactics: float) -> str:
    """The interface's name for a tactics level: casual, atenta or otimizada.

    >>> _play_level(2.0), _play_level(5.0), _play_level(50.0)
    ('casual', 'atenta', 'otimizada')
    """
    return next((name for top, name in PLAY_LEVELS if tactics < top), "otimizada")


def _gm_play_level(tactics: float) -> str:
    """A GM at λ 0 picks at random (docs/adr/0019); otherwise the play levels above."""
    return "aleatória" if tactics == 0 else _play_level(tactics)


# Mercy (docs/adr/0019) up to each bound reads as: focus fire, the balanced GM, a gentle one.
MERCY_LEVELS = ((0.2, "não poupa"), (0.65, "poupa um pouco"))


def _mercy_level(mercy: float) -> str:
    """How the GM spares the agents at a given mercy.

    >>> _mercy_level(0.0), _mercy_level(0.5), _mercy_level(1.0)
    ('não poupa', 'poupa um pouco', 'poupa muito')
    """
    return next((name for top, name in MERCY_LEVELS if mercy < top), "poupa muito")


def _percent(share: float) -> str:
    return str(round(100 * share))


def _yes_no(flag: float) -> str:
    return "sim" if flag else "não"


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
    "threat_defense_max": ("A maior Defesa entre as ameaças é {value}", _one_place),
    "party_defense_mean": ("A Defesa média dos agentes é {value}", _one_place),
    "party_damage_per_round_min": (
        "Na ameaça mais resistente, o grupo causa cerca de {value} de dano por rodada",
        _one_place,
    ),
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
    "party_tactics": ("Os agentes jogam de forma {value}", _play_level),
    "gm_tactics": ("O mestre joga as ameaças de forma {value}", _gm_play_level),
    "gm_mercy": ("O mestre {value} os agentes", _mercy_level),
    "party_trail_damage_per_round_min": (
        "Na ameaça mais resistente, as trilhas somam cerca de {value} de dano por rodada",
        _one_place,
    ),
    "party_healing_per_scene": ("O grupo cura cerca de {value} PV na cena", _whole),
    "party_first_aid_chance": ("O melhor socorrista passa em {value}% das vezes", _percent),
    "reaction_damage_saved_per_round_min": (
        "Contra o pior golpe, esquiva e bloqueio evitam cerca de {value} de dano por rodada",
        _one_place,
    ),
    "party_surprised": ("Grupo surpreendido: {value}", _yes_no),
    "threats_surprised": ("Ameaças surpreendidas: {value}", _yes_no),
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
