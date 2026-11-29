"""Numbers for the demo screen: the model-vs-simulation table and the timing caption."""

from ordem_tpk.demo.formatting import format_count, format_decimal, format_probability
from ordem_tpk.demo.messages import rate_with_interval
from ordem_tpk.demo.risk import RiskEstimate
from ordem_tpk.demo.simulation import MonteCarloEstimate

NOT_AVAILABLE = "—"


def comparison_table(
    model: RiskEstimate | None, simulated: MonteCarloEstimate
) -> dict[str, list[str]]:
    """Columns for the side-by-side table; the model column shows a dash when there is none.

    Monte Carlo cells carry their 95% interval (RF01.g); the header carries N.

    ``comparison_table(prediction, estimate)["Simulação Monte Carlo"]``
    """
    model_column = (
        [format_probability(model.p_tpk), format_probability(model.p_any_death)]
        if model is not None
        else [NOT_AVAILABLE, NOT_AVAILABLE]
    )
    return {
        "Medida": ["P(TPK)", "P(pelo menos uma morte)"],
        "Modelo": model_column,
        f"Simulação Monte Carlo ({format_count(simulated.simulations)}, IC 95%)": [
            rate_with_interval(simulated.p_tpk, simulated.simulations),
            rate_with_interval(simulated.p_any_death, simulated.simulations),
        ],
    }


def timing_caption(simulated: MonteCarloEstimate) -> str:
    """How long the live simulation took, for the caption under the table.

    >>> timing_caption(MonteCarloEstimate(0.1, 0.2, 1000, 0.334))
    '1.000 simulações em 0,33 s (0,33 ms por combate)'
    """
    per_combat = simulated.seconds * 1000 / simulated.simulations
    total = format_decimal(simulated.seconds)
    each = format_decimal(per_combat)
    return f"{format_count(simulated.simulations)} simulações em {total} s ({each} ms por combate)"
