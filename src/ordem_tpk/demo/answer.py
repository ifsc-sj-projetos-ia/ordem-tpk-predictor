"""Which number the demo puts on top: the model's, or Monte Carlo's when the model falls short.

Monte Carlo leads when there is no usable model (missing, failed, or outside its training
region, all passed as ``None``) or when the two disagree beyond the RF01.h threshold.
"""

from dataclasses import dataclass

from ordem_tpk.demo.messages import monte_carlo_leads, monte_carlo_text
from ordem_tpk.demo.risk import RiskEstimate
from ordem_tpk.demo.simulation import MonteCarloEstimate


@dataclass(frozen=True)
class MainAnswer:
    """The headline probabilities, where they come from, and the Monte Carlo interval if any."""

    p_tpk: float
    p_any_death: float
    source: str
    interval: str | None


def main_answer(
    prediction: RiskEstimate | None, estimate: MonteCarloEstimate | None
) -> MainAnswer | None:
    """The headline answer, or None when neither model nor Monte Carlo has run.

    ``main_answer(None, estimate).source == "simulação Monte Carlo"``
    """
    model_p = prediction.p_tpk if prediction is not None else None
    simulated_p = estimate.p_tpk if estimate is not None else None
    if estimate is not None and monte_carlo_leads(model_p, simulated_p):
        return MainAnswer(
            estimate.p_tpk,
            estimate.p_any_death,
            "simulação Monte Carlo",
            monte_carlo_text(estimate.p_tpk, estimate.simulations),
        )
    if prediction is not None:
        return MainAnswer(prediction.p_tpk, prediction.p_any_death, "estimativa do modelo", None)
    return None
