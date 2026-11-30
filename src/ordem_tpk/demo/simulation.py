"""Live Monte Carlo check of one encounter, to set beside the model's prediction.

Runs inline on one CPU core: 1000 combats of a typical encounter take well under a second,
so the demo needs no worker processes on unknown machines.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from random import Random

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.generate import encounter_seed, fight
from ordem_tpk.dataset.sampling import EncounterSpec

DEFAULT_SIMULATIONS = 1000
# RF01.k: the same encounter always gives the same numbers unless the GM changes the seed.
DEFAULT_SEED = 42


@dataclass(frozen=True)
class MonteCarloEstimate:
    """TPK and any-death rates over ``simulations`` combats, and the wall time they took."""

    p_tpk: float
    p_any_death: float
    simulations: int
    seconds: float
    # Rounds each combat lasted, in run order, for the duration summary.
    rounds: tuple[int, ...] = ()
    # Agents down when each combat ended, in run order, for the downed histogram.
    downed: tuple[int, ...] = ()


def estimate_by_simulation(
    catalog: Catalog,
    spec: EncounterSpec,
    simulations: int = DEFAULT_SIMULATIONS,
    seed: int = DEFAULT_SEED,
    clock: Callable[[], float] = time.perf_counter,
) -> MonteCarloEstimate:
    """Simulate ``spec`` with fresh beings each run; one seed fixes every run.

    Run ``i`` draws from ``encounter_seed(seed, i)``, the same scheme as the reference set.
    ``estimate_by_simulation(catalog, spec, simulations=1000, seed=42).p_tpk``
    """
    if simulations < 1:
        raise ValueError(f"simulations must be an int >= 1, got {simulations!r}")
    started = clock()
    results = [
        fight(Random(encounter_seed(seed, run)), catalog, spec) for run in range(simulations)
    ]
    seconds = clock() - started
    return MonteCarloEstimate(
        p_tpk=sum(result.tpk for result in results) / simulations,
        p_any_death=sum(result.any_agent_death for result in results) / simulations,
        simulations=simulations,
        seconds=seconds,
        rounds=tuple(result.rounds for result in results),
        downed=tuple(result.agents_down for result in results),
    )
