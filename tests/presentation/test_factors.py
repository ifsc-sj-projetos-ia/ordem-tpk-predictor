from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.presentation.factors import factor_effect, factor_fact, why_lines

FEATURES = {column: 1.0 for column in FEATURE_COLUMNS} | {
    "rounds_for_threats_to_drop_party": 2.44,
    "rounds_for_party_to_drop_threats": 6.0,
    "challenge_value_max": 60.0,
    "threat_defense_mean": 18.25,
}


def test_facts_speak_table_language() -> None:
    assert factor_fact("rounds_for_threats_to_drop_party", 2.44) == (
        "As ameaças derrubam o grupo em cerca de 2,4 rodadas"
    )
    assert factor_fact("party_hit_points_min", 13.6) == "O agente mais frágil tem 14 PV"


def test_unlisted_feature_falls_back_to_its_label() -> None:
    assert factor_fact("challenge_to_nex_ratio", 1.0) == "Razão VD/NEX: 1,0"


def test_no_feature_name_or_jargon_reaches_the_screen() -> None:
    sentences = [factor_fact(column, 1.0) for column in FEATURE_COLUMNS]
    assert not [sentence for sentence in sentences if "_" in sentence or "SHAP" in sentence]


def test_effect_has_direction_and_size() -> None:
    assert factor_effect(1.0) == "aumenta muito o perigo"
    assert factor_effect(0.2) == "aumenta um pouco o perigo"
    assert factor_effect(-2.0) == "reduz muito o perigo"


def test_why_starts_with_the_race_even_without_a_model() -> None:
    assert why_lines([], FEATURES) == [
        "As ameaças derrubam o grupo em cerca de 2,4 rodadas",
        "O grupo derruba as ameaças em cerca de 6,0 rodadas",
    ]


def test_why_adds_model_effects_without_repeating_the_race() -> None:
    factors = [("rounds_for_party_to_drop_threats", 1.5), ("threat_defense_mean", -0.3)]
    assert why_lines(factors, FEATURES) == [
        "As ameaças derrubam o grupo em cerca de 2,4 rodadas",
        "O grupo derruba as ameaças em cerca de 6,0 rodadas: aumenta muito o perigo",
        "A Defesa média das ameaças é 18,2: reduz um pouco o perigo",
    ]
