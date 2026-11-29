from ordem_tpk.demo.presentation import comparison_table, timing_caption
from ordem_tpk.demo.simulation import MonteCarloEstimate
from ordem_tpk.model.predictor import Prediction

ESTIMATE = MonteCarloEstimate(p_tpk=0.3, p_any_death=0.45, simulations=1000, seconds=0.5)


def test_table_sets_model_beside_simulation() -> None:
    table = comparison_table(Prediction(0.25, 0.4, []), ESTIMATE)
    assert table == {
        "Medida": ["P(TPK)", "P(pelo menos uma morte)"],
        "Modelo": ["25,0%", "40,0%"],
        "Simulação Monte Carlo (1.000, IC 95%)": ["30,0% (27,2–32,9%)", "45,0% (41,9–48,1%)"],
    }


def test_table_without_model_shows_dashes() -> None:
    assert comparison_table(None, ESTIMATE)["Modelo"] == ["—", "—"]


def test_timing_caption() -> None:
    assert timing_caption(ESTIMATE) == "1.000 simulações em 0,50 s (0,50 ms por combate)"
