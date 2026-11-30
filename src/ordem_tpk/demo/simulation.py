"""Live Monte Carlo check of one encounter, to set beside the model's prediction.

Runs inline on one CPU core: 1000 combats of a typical encounter take well under a second,
so the demo needs no worker processes on unknown machines.
"""

import time
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from random import Random

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.generate import encounter_seed, fight
from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.rules.being import Status
from ordem_tpk.rules.combat import CombatResult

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
    # Per agent, in party order: share of combats it went down in (dying, dead or insane), and
    # died in.
    p_down: tuple[float, ...] = ()
    p_dead: tuple[float, ...] = ()
    # Per threat id, in order of first appearance: its share of all damage the party took.
    damage_share: tuple[tuple[str, float], ...] = ()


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
        p_down=_status_rates(results, (Status.DYING, Status.DEAD, Status.INSANE)),
        p_dead=_status_rates(results, (Status.DEAD,)),
        damage_share=damage_shares(spec.threat_ids, results),
    )


def _status_rates(
    results: Sequence[CombatResult], statuses: tuple[Status, ...]
) -> tuple[float, ...]:
    per_agent = zip(*(result.agent_statuses for result in results), strict=True)
    return tuple(sum(s in statuses for s in agent) / len(results) for agent in per_agent)


def damage_shares(
    threat_ids: Sequence[str], results: Sequence[CombatResult]
) -> tuple[tuple[str, float], ...]:
    """Each threat id's share of the damage dealt over all ``results``, copies summed.

    With no damage at all every share is 0.
    >>> damage_shares(["zombie", "rat", "zombie"], [CombatResult(
    ...     True, 0, 3, False, 1, threat_damage=(5, 10, 5))])
    (('zombie', 0.5), ('rat', 0.5))
    """
    dealt: Counter[str] = Counter()
    for result in results:
        for threat_id, damage in zip(threat_ids, result.threat_damage, strict=True):
            dealt[threat_id] += damage
    total = sum(dealt.values())
    return tuple(
        (threat_id, dealt[threat_id] / total if total else 0.0)
        for threat_id in dict.fromkeys(threat_ids)
    )
