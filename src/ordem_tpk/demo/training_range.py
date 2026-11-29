"""Whether an encounter lies in the region the model was trained on (RF02.f).

The region is the dataset sampler's own (configs/encounters.yaml, ``sampling:``): every agent
at NEX <= ``max_nex``, a party size from ``party_size_weights``, and summed VD / summed NEX
inside the ``challenge_ratio_by_nex`` range of the party's mean NEX. The sampler never goes
above a range's top, but leftover budget leaves about 6% of encounters below its bottom, down
to about half of it (50k-encounter dataset, Nov 2026), so the bottom is relaxed by
``LOW_RATIO_SLACK``.

The sampler draws one shared NEX for the party and moves each agent at most one level off it,
so no training party spans more than ``MAX_NEX_SPREAD_LEVELS`` levels: NEX [5, 50] was never
seen. The threat count is checked against the most threats any training encounter really had
(``maxima`` in configs/training_region.yaml): the sampler's cap of 12 is never reached, the
VD budget runs out first (at most 10 threats in both catalogs' 50k datasets, Nov 2026).
"""

from dataclasses import dataclass

from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.dataset.settings import SamplingSettings, challenge_ratio_range_at
from ordem_tpk.demo.formatting import format_decimal

LOW_RATIO_SLACK = 0.5
# Shared level minus one to shared level plus one (dataset/sampling.py, sample_party_nex).
MAX_NEX_SPREAD_LEVELS = 2


@dataclass(frozen=True)
class TrainingLimits:
    """What the training set covered: the sampler settings, NEX levels and most threats seen."""

    settings: SamplingSettings
    nex_levels: tuple[int, ...]
    max_threats_seen: int


def outside_training_reasons(
    limits: TrainingLimits, spec: EncounterSpec, ratio: float
) -> list[str]:
    """Why ``spec`` is outside the training region, in Portuguese; empty when inside.

    ``ratio`` is the encounter's summed VD / summed NEX (``challenge_to_nex_ratio``).
    ``outside_training_reasons(limits, spec_with_nex_60, 1.0)[0]`` names NEX 60%.
    """
    settings = limits.settings
    return (
        _nex_reasons(settings, spec)
        + _nex_spread_reasons(limits.nex_levels, spec)
        + _party_size_reasons(settings, spec)
        + _threat_count_reasons(limits.max_threats_seen, spec)
        + _ratio_reasons(settings, spec, ratio)
    )


def _nex_reasons(settings: SamplingSettings, spec: EncounterSpec) -> list[str]:
    above = sorted({agent.nex for agent in spec.party if agent.nex > settings.max_nex})
    if not above:
        return []
    listed = ", ".join(f"{nex}%" for nex in above)
    return [f"NEX {listed}: o treino só teve agentes até NEX {settings.max_nex}%."]


def _nex_spread_reasons(nex_levels: tuple[int, ...], spec: EncounterSpec) -> list[str]:
    levels = [nex_levels.index(agent.nex) for agent in spec.party if agent.nex in nex_levels]
    if not levels or max(levels) - min(levels) <= MAX_NEX_SPREAD_LEVELS:
        return []
    low, high = nex_levels[min(levels)], nex_levels[max(levels)]
    return [
        f"NEX de {low}% a {high}% no mesmo grupo: no treino, os agentes de um grupo ficaram "
        f"a no máximo {MAX_NEX_SPREAD_LEVELS} níveis de NEX um do outro."
    ]


def _party_size_reasons(settings: SamplingSettings, spec: EncounterSpec) -> list[str]:
    sizes = settings.party_size_weights
    if len(spec.party) in sizes:
        return []
    return [
        f"Grupo de {len(spec.party)} agentes: o treino só teve grupos de "
        f"{min(sizes)} a {max(sizes)} agentes."
    ]


def _threat_count_reasons(max_threats_seen: int, spec: EncounterSpec) -> list[str]:
    count = len(spec.threat_ids)
    if count <= max_threats_seen:
        return []
    return [f"{count} ameaças: o treino teve no máximo {max_threats_seen} ameaças por encontro."]


def _ratio_reasons(settings: SamplingSettings, spec: EncounterSpec, ratio: float) -> list[str]:
    nex_mean = sum(agent.nex for agent in spec.party) / len(spec.party)
    low, high = challenge_ratio_range_at(settings, nex_mean)
    low *= LOW_RATIO_SLACK
    if low <= ratio <= high:
        return []
    side = "acima" if ratio > high else "abaixo"
    return [
        f"Razão VD/NEX {format_decimal(ratio)} {side} da faixa do treino para NEX médio "
        f"{format_decimal(nex_mean, 0)}% ({format_decimal(low)} a {format_decimal(high)})."
    ]
