from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.demo.factors import factor_effect, factor_fact

FEATURES = {column: 1.0 for column in FEATURE_COLUMNS} | {
    "rounds_for_threats_to_drop_party": 2.44,
    "rounds_for_party_to_drop_threats": 6.0,
    "challenge_value_max": 60.0,
    "threat_defense_max": 18.25,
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


def test_tactics_read_as_the_interface_play_levels() -> None:
    assert factor_fact("party_tactics", 2.0) == "Os agentes jogam de forma casual"
    assert factor_fact("gm_tactics", 5.0) == "O mestre joga as ameaças de forma atenta"
    assert factor_fact("gm_tactics", 50.0) == "O mestre joga as ameaças de forma otimizada"
    assert factor_fact("gm_tactics", 0.0) == "O mestre joga as ameaças de forma aleatória"


def test_gm_mercy_reads_as_how_much_the_gm_spares_the_agents() -> None:
    assert factor_fact("gm_mercy", 0.0) == "O mestre não poupa os agentes"
    assert factor_fact("gm_mercy", 0.5) == "O mestre poupa um pouco os agentes"
