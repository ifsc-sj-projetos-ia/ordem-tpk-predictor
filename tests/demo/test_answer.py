from ordem_tpk.demo.answer import MainAnswer, main_answer
from ordem_tpk.demo.simulation import MonteCarloEstimate
from ordem_tpk.model.predictor import Prediction

CLOSE_MODEL = Prediction(0.28, 0.40, [])
FAR_MODEL = Prediction(0.05, 0.10, [])
ESTIMATE = MonteCarloEstimate(p_tpk=0.3, p_any_death=0.45, simulations=1000, seconds=0.5)
SIMULATED = MainAnswer(0.3, 0.45, "simulação Monte Carlo", "30,0% (27,2–32,9%), 1.000 simulações")


def test_nothing_ran_gives_no_answer() -> None:
    assert main_answer(None, None) is None


def test_model_alone_leads() -> None:
    assert main_answer(CLOSE_MODEL, None) == MainAnswer(0.28, 0.40, "estimativa do modelo", None)


def test_model_close_to_monte_carlo_keeps_leading() -> None:
    answer = main_answer(CLOSE_MODEL, ESTIMATE)
    assert answer is not None
    assert answer.source == "estimativa do modelo"


def test_monte_carlo_leads_without_model() -> None:
    assert main_answer(None, ESTIMATE) == SIMULATED


def test_monte_carlo_leads_on_disagreement() -> None:
    # RF01.h: a 25 p.p. gap is above the 10 p.p. threshold.
    assert main_answer(FAR_MODEL, ESTIMATE) == SIMULATED
