"""Random encounters: a legal party against threats sized by a target VD/NEX ratio.

Every choice comes from the injected ``random.Random``, so one seed fixes one encounter.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from random import Random

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.characters import sample_agent_build
from ordem_tpk.dataset.settings import SamplingSettings, challenge_ratio_range_at
from ordem_tpk.rules.agents import AgentBuild
from ordem_tpk.rules.being import Side
from ordem_tpk.rules.policy import OPTIMAL

# Redraws of party and ratio before giving up. A redraw is rejection sampling: it truncates
# the party-size mix and the ratio at low NEX (a NEX 5 solo agent passes only with ratio >= 2;
# measured rates in docs/adr/0005).
MAX_ENCOUNTER_ATTEMPTS = 100


@dataclass(frozen=True)
class EncounterSpec:
    """A sampled encounter, before any being is built: party builds and threat ids.

    ``threat_ids`` may repeat an id; each repeat is another copy of that threat.
    ``surprise`` is the side that starts surprised, None for neither (rulebook p. 83).
    ``party_tactics`` and ``gm_tactics`` are each side's softmax precision λ (rules.policy);
    ``gm_mercy`` how mercifully the GM picks targets, 0 for focus fire (rules.gm_style).
    """

    party: tuple[AgentBuild, ...]
    threat_ids: tuple[str, ...]
    surprise: Side | None = None
    party_tactics: float = OPTIMAL
    gm_tactics: float = OPTIMAL
    gm_mercy: float = 0.0


def sample_encounter(rng: Random, catalog: Catalog, settings: SamplingSettings) -> EncounterSpec:
    """Draw a party, then threats until their summed VD approaches ratio x summed NEX.

    A party and ratio whose VD budget fits no threat at all are redrawn, up to
    ``MAX_ENCOUNTER_ATTEMPTS`` times, so the drawn ratio is never silently overridden.
    ``sample_encounter(Random(42), catalog, settings).threat_ids``
    """
    lowest = lowest_challenge_value(catalog)
    for _ in range(MAX_ENCOUNTER_ATTEMPTS):
        levels, budget = _draw_levels_and_budget(rng, catalog, settings)
        if budget >= lowest:
            party = sample_party(rng, catalog, settings, levels)
            threat_ids = sample_threat_ids(rng, catalog, budget, settings.max_threats)
            surprise = sample_surprise(rng, settings)
            return EncounterSpec(party, threat_ids, surprise, *sample_tactics(rng, settings))
    raise ValueError(
        f"no VD budget reached the lowest threat VD {lowest} in {MAX_ENCOUNTER_ATTEMPTS} "
        f"draws; expected challenge_ratio_by_nex {settings.challenge_ratio_by_nex} x summed NEX "
        f"to reach it for some party"
    )


def sample_surprise(rng: Random, settings: SamplingSettings) -> Side | None:
    """The side that starts surprised, drawn with ``surprise_probability``; None for neither.

    ``sample_surprise(Random(1), settings)`` is None in most encounters.
    """
    draw = rng.random()
    for side, chance in settings.surprise_probability.items():
        if draw < chance:
            return side
        draw -= chance
    return None


def sample_tactics(rng: Random, settings: SamplingSettings) -> tuple[float, float, float]:
    """The party's λ, the GM's λ and the GM's mercy for one encounter (docs/adr/0013, 0019);
    OPTIMAL, OPTIMAL and 0 with no ``tactics_sampling`` or on the optimal draw. Drawn last,
    and the mercy after both λ, so the rest of the encounter is what the same seed gave before.

    ``sample_tactics(Random(1), settings)`` -> ``(3.7, 12.1, 0.42)``, say.
    """
    tactics = settings.tactics
    if tactics is None or rng.random() < tactics.optimal_probability:
        return OPTIMAL, OPTIMAL, 0.0
    low, high = (math.log(bound) for bound in tactics.tactics_range)
    party, gm = math.exp(rng.uniform(low, high)), math.exp(rng.uniform(low, high))
    if rng.random() < tactics.random_gm_probability:
        return party, 0.0, 0.0
    beta = tactics.gm_mercy_beta
    return party, gm, 0.0 if beta is None else rng.betavariate(*beta)


def sample_approximated_encounter(
    rng: Random, catalog: Catalog, settings: SamplingSettings
) -> EncounterSpec:
    """One approximated threat (docs/adr/0011) against a sampled party, plus whatever other
    threats the rest of the drawn VD budget buys: the high-VD evaluation set.

    ``sample_approximated_encounter(Random(3), catalog, settings).threat_ids[0] == "kerberos"``
    """
    if not catalog.approximated_threats:
        raise ValueError("catalog has no approximated_threats; expected at least one id")
    levels, budget = _draw_levels_and_budget(rng, catalog, settings)
    party = sample_party(rng, catalog, settings, levels)
    anchor = rng.choice(sorted(catalog.approximated_threats))
    remaining = budget - catalog.threats[anchor].challenge_value
    others: tuple[str, ...] = ()
    if remaining >= lowest_challenge_value(catalog) and settings.max_threats > 1:
        others = sample_threat_ids(rng, catalog, remaining, settings.max_threats - 1)
    surprise = sample_surprise(rng, settings)
    return EncounterSpec(party, (anchor, *others), surprise, *sample_tactics(rng, settings))


def sample_party(
    rng: Random, catalog: Catalog, settings: SamplingSettings, levels: Sequence[int]
) -> tuple[AgentBuild, ...]:
    """One sampled agent per NEX in ``levels``, named agent1, agent2...

    ``len(sample_party(Random(1), catalog, settings, [10, 10])) == 2``
    """
    return tuple(
        sample_agent_build(rng, catalog, settings, f"agent{index}", nex)
        for index, nex in enumerate(levels, start=1)
    )


def lowest_challenge_value(catalog: Catalog) -> int:
    """The smallest VD among sampleable threats: the least an encounter can cost.

    ``lowest_challenge_value(catalog) == 10``
    """
    pool = catalog.sampleable_threats
    if not pool:
        raise ValueError(f"catalog has no sampleable threats; excluded {catalog.excluded_threats}")
    return min(spec.challenge_value for spec in pool.values())


def _draw_levels_and_budget(
    rng: Random, catalog: Catalog, settings: SamplingSettings
) -> tuple[list[int], float]:
    sizes = sorted(settings.party_size_weights)
    weights = [settings.party_size_weights[size] for size in sizes]
    party_size = rng.choices(sizes, weights)[0]
    levels = sample_party_nex(rng, catalog.nex_levels, settings, party_size)
    ratio = rng.uniform(*challenge_ratio_range_at(settings, sum(levels) / party_size))
    return levels, ratio * sum(levels)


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

    Stops when no threat fits or ``max_threats`` is reached. The budget must afford the
    lowest-VD threat, so every encounter has at least one threat and never exceeds its budget.
    ``sample_threat_ids(rng, catalog, budget=60.0, max_threats=12) -> ("zombie", "caiman")``
    """
    lowest = lowest_challenge_value(catalog)
    if budget < lowest:
        raise ValueError(f"budget must be >= the lowest threat VD {lowest}, got {budget!r}")
    pool = sorted(catalog.sampleable_threats.items())
    chosen: list[str] = []
    remaining = budget
    while len(chosen) < max_threats:
        fitting = [(tid, spec) for tid, spec in pool if spec.challenge_value <= remaining]
        if not fitting:
            break
        threat_id, spec = rng.choice(fitting)
        chosen.append(threat_id)
        remaining -= spec.challenge_value
    return tuple(chosen)
