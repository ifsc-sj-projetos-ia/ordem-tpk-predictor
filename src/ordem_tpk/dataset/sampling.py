"""Random encounters: a legal party against threats sized by a target VD/NEX ratio.

Every choice comes from the injected ``random.Random``, so one seed fixes one encounter.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from random import Random

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.characters import sample_agent_build
from ordem_tpk.dataset.settings import SamplingSettings
from ordem_tpk.rules.agents import AgentBuild


@dataclass(frozen=True)
class EncounterSpec:
    """A sampled encounter, before any being is built: party builds and threat ids.

    ``threat_ids`` may repeat an id; each repeat is another copy of that threat.
    """

    party: tuple[AgentBuild, ...]
    threat_ids: tuple[str, ...]


def sample_encounter(rng: Random, catalog: Catalog, settings: SamplingSettings) -> EncounterSpec:
    """Draw a party, then threats until their summed VD approaches ratio x summed NEX.

    ``sample_encounter(Random(42), catalog, settings).threat_ids``
    """
    sizes = sorted(settings.party_size_weights)
    weights = [settings.party_size_weights[size] for size in sizes]
    party_size = rng.choices(sizes, weights)[0]
    levels = sample_party_nex(rng, catalog.nex_levels, settings, party_size)
    party = tuple(
        sample_agent_build(rng, catalog, settings, f"agent{index}", nex)
        for index, nex in enumerate(levels, start=1)
    )
    ratio = rng.uniform(*settings.challenge_ratio_range)
    budget = ratio * sum(levels)
    return EncounterSpec(party, sample_threat_ids(rng, catalog, budget, settings.max_threats))


def sample_party_nex(
    rng: Random, nex_levels: Sequence[int], settings: SamplingSettings, party_size: int
) -> list[int]:
    """A shared party NEX up to ``max_nex``; each agent may sit one level off it.

    ``sample_party_nex(rng, [5, 10, 15], settings, party_size=3) -> [10, 10, 15]``
    """
    allowed = [nex for nex in nex_levels if nex <= settings.max_nex]
    if not allowed:
        raise ValueError(
            f"no NEX level <= max_nex {settings.max_nex}; expected one of {list(nex_levels)}"
        )
    shared = rng.randrange(len(allowed))
    return [allowed[_offset_level(rng, shared, len(allowed), settings)] for _ in range(party_size)]


def _offset_level(rng: Random, shared: int, count: int, settings: SamplingSettings) -> int:
    if rng.random() >= settings.nex_offset_probability:
        return shared
    return min(max(shared + rng.choice((-1, 1)), 0), count - 1)


def sample_threat_ids(
    rng: Random, catalog: Catalog, budget: float, max_threats: int
) -> tuple[str, ...]:
    """Sampleable threats, with replacement, that fit the remaining VD budget.

    Stops when no threat fits or ``max_threats`` is reached. The first draw always happens: if
    nothing fits the budget at all, it comes from the lowest-VD threats.
    ``sample_threat_ids(rng, catalog, budget=60.0, max_threats=12) -> ("zombie", "caiman")``
    """
    pool = sorted(catalog.sampleable_threats.items())
    if not pool:
        raise ValueError(f"catalog has no sampleable threats; excluded {catalog.excluded_threats}")
    lowest = min(spec.challenge_value for _, spec in pool)
    chosen: list[str] = []
    remaining = max(budget, lowest)
    while len(chosen) < max_threats:
        fitting = [(tid, spec) for tid, spec in pool if spec.challenge_value <= remaining]
        if not fitting:
            break
        threat_id, spec = rng.choice(fitting)
        chosen.append(threat_id)
        remaining -= spec.challenge_value
    return tuple(chosen)
