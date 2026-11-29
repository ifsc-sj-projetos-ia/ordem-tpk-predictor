"""Numbers for the demo screen: Brazilian percentages and the model-vs-simulation table."""

from ordem_tpk.demo.risk import RiskEstimate
from ordem_tpk.demo.simulation import MonteCarloEstimate

NOT_AVAILABLE = "—"


def format_probability(probability: float) -> str:
    """A probability as a Brazilian percentage with one decimal.

    >>> format_probability(0.2734)
    '27,3%'
    """
    return f"{probability * 100:.1f}%".replace(".", ",")


def comparison_table(
    model: RiskEstimate | None, simulated: MonteCarloEstimate
) -> dict[str, list[str]]:
    """Columns for the side-by-side table; the model column shows a dash when there is none.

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
        f"Simulação Monte Carlo ({simulated.simulations})": [
            format_probability(simulated.p_tpk),
            format_probability(simulated.p_any_death),
        ],
    }


def timing_caption(simulated: MonteCarloEstimate) -> str:
    """How long the live simulation took, for the caption under the table.

    >>> timing_caption(MonteCarloEstimate(0.1, 0.2, 1000, 0.334))
    '1000 simulações em 0,33 s (0,33 ms por combate)'
    """
    per_combat = simulated.seconds * 1000 / simulated.simulations
    total = f"{simulated.seconds:.2f}".replace(".", ",")
    each = f"{per_combat:.2f}".replace(".", ",")
    return f"{simulated.simulations} simulações em {total} s ({each} ms por combate)"
