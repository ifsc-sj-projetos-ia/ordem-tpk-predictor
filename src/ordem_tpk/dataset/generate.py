"""Simulated dataset rows: sample an encounter, build fresh beings, run the combat.

Each encounter draws from its own seed, derived from ``(base_seed, encounter_index)``, so a
row depends only on its index: any worker count or chunking gives identical rows. Workers are
plain CPU processes started with ``spawn``, which behaves the same on Linux, macOS and Windows
(the demo runs on machines of unknown hardware).
"""

import hashlib
import math
import os
from collections import Counter
from collections.abc import Callable
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from functools import partial
from itertools import repeat
from multiprocessing import get_context
from random import Random

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.perturbation import perturb_catalog
from ordem_tpk.dataset.sampling import EncounterSpec, sample_encounter
from ordem_tpk.dataset.settings import BoundarySampling, SamplingSettings
from ordem_tpk.model.features import PartyMember, TableRules, ThreatMember, encounter_features
from ordem_tpk.rules.agents import build_agent
from ordem_tpk.rules.combat import CombatResult, run_combat
from ordem_tpk.rules.reactions import CombatReactions
from ordem_tpk.rules.threats import spawn_threat

DatasetRow = dict[str, float]
# Chunks per worker: enough to balance uneven combat lengths, few enough to keep IPC cheap.
CHUNKS_PER_WORKER = 8
# Draws before boundary sampling gives up on an encounter; a pilot keeps about one in three.
MAX_BOUNDARY_ATTEMPTS = 1000

type EncounterSampler = Callable[[Random, Catalog, SamplingSettings], EncounterSpec]


@dataclass(frozen=True)
class GenerationJob:
    """What every worker needs to rebuild any encounter from its index; must pickle.

    ``sampler`` draws the encounters; the high-VD set swaps in its own (docs/adr/0011).
    """

    catalog: Catalog
    settings: SamplingSettings
    base_seed: int
    sampler: EncounterSampler = sample_encounter


@dataclass(frozen=True)
class DrawnEncounter:
    """An accepted encounter, the catalog holding its (maybe varied) stat blocks, and its
    features."""

    catalog: Catalog
    spec: EncounterSpec
    features: dict[str, float]


def encounter_seed(base_seed: int, index: int) -> int:
    """A 64-bit seed for one encounter, stable across processes and Python versions.

    >>> encounter_seed(42, 0) == encounter_seed(42, 0) != encounter_seed(42, 1)
    True
    """
    digest = hashlib.blake2b(f"{base_seed}:{index}".encode(), digest_size=8).digest()
    return int.from_bytes(digest, "big")


def build_encounter(
    catalog: Catalog, spec: EncounterSpec
) -> tuple[list[PartyMember], list[ThreatMember]]:
    """Fresh full-HP beings for a sampled encounter; repeated threat ids get numbered copies.

    ``party, threats = build_encounter(catalog, sample_encounter(rng, catalog, settings))``
    """
    party = [
        (build, build_agent(build, catalog.nex_levels, catalog.defense_base))
        for build in spec.party
    ]
    copies: Counter[str] = Counter()
    threats: list[ThreatMember] = []
    for threat_id in spec.threat_ids:
        copies[threat_id] += 1
        threat_spec = catalog.threats[threat_id]
        threats.append((threat_spec, spawn_threat(threat_spec, copies[threat_id])))
    return party, threats


def spec_features(catalog: Catalog, spec: EncounterSpec) -> dict[str, float]:
    """The model features of ``spec``: its fresh beings, both sides' tactics, the GM's mercy,
    its surprised side and the catalog's reaction and care rules.

    ``spec_features(catalog, spec)["party_tactics"]``
    """
    party, threats = build_encounter(catalog, spec)
    table = TableRules(spec.surprise, catalog.reaction_rules, catalog.care_rules)
    return encounter_features(
        party,
        threats,
        party_tactics=spec.party_tactics,
        gm_tactics=spec.gm_tactics,
        gm_mercy=spec.gm_mercy,
        table=table,
    )


def fight(rng: Random, catalog: Catalog, spec: EncounterSpec) -> CombatResult:
    """Run one combat of ``spec`` with fresh beings, its surprised side included.

    ``fight(Random(1), catalog, spec).tpk``
    """
    party, threats = build_encounter(catalog, spec)
    reactions = CombatReactions(catalog.reaction_rules, spec.surprise, catalog.care_rules)
    agents, enemies = [being for _, being in party], [being for _, being in threats]
    return run_combat(
        rng,
        agents,
        enemies,
        reactions=reactions,
        party_tactics=spec.party_tactics,
        gm_tactics=spec.gm_tactics,
        gm_mercy=spec.gm_mercy,
    )


def balance_log_ratio(features: dict[str, float]) -> float:
    """log(rounds for the threats to drop the party / rounds for the party to drop the threats).

    0 is an even fight; positive favours the party.
    >>> balance_log_ratio({"rounds_for_threats_to_drop_party": 4.0,
    ...                    "rounds_for_party_to_drop_threats": 4.0})
    0.0
    """
    return math.log(
        features["rounds_for_threats_to_drop_party"] / features["rounds_for_party_to_drop_threats"]
    )


def accepts_balance(
    rng: Random, features: dict[str, float], boundary: BoundarySampling | None
) -> bool:
    """Whether boundary sampling keeps an encounter with these features; always without it.

    ``accepts_balance(rng, features, settings.boundary)``
    """
    if boundary is None or abs(balance_log_ratio(features)) <= boundary.max_abs_log_rounds_ratio:
        return True
    return rng.random() < boundary.outside_acceptance_probability


def draw_encounter(rng: Random, job: GenerationJob) -> DrawnEncounter:
    """Sample, vary the stat blocks and accept by balance, redrawing until one is kept.

    ``draw_encounter(Random(5), job).features["threat_count"]``
    """
    settings = job.settings
    for _ in range(MAX_BOUNDARY_ATTEMPTS):
        spec = job.sampler(rng, job.catalog, settings)
        catalog = perturb_catalog(rng, job.catalog, spec.threat_ids, settings.perturbation)
        features = spec_features(catalog, spec)
        if accepts_balance(rng, features, settings.boundary):
            return DrawnEncounter(catalog, spec, features)
    raise ValueError(
        f"boundary sampling kept no encounter in {MAX_BOUNDARY_ATTEMPTS} draws; expected "
        f"{settings.boundary} to accept some of challenge_ratio_by_nex "
        f"{settings.challenge_ratio_by_nex}"
    )


def encounter_rows(job: GenerationJob, simulations: int, index: int) -> list[DatasetRow]:
    """One encounter fought ``simulations`` times: one row per combat, the same features.

    The combats run one after another on the encounter's own generator, so one simulation
    gives exactly the single-combat row. Several give the model the encounter's TPK rate
    instead of one 0/1 draw (docs/adr/0020); the splits keep them together by feature vector.
    ``encounter_rows(GenerationJob(catalog, settings, base_seed=7), 20, index=0)[0]["tpk"]``
    """
    seed = encounter_seed(job.base_seed, index)
    rng = Random(seed)
    drawn = draw_encounter(rng, job)
    results = [fight(rng, drawn.catalog, drawn.spec) for _ in range(simulations)]
    return [
        drawn.features
        | {
            "tpk": int(result.tpk),
            "any_agent_death": int(result.any_agent_death),
            "encounter_id": index,
            "seed": seed,
            "rounds": result.rounds,
            "stalemate": int(result.stalemate),
        }
        for result in results
    ]


def reference_row(job: GenerationJob, simulations: int, index: int) -> DatasetRow:
    """Features of one encounter plus Monte Carlo TPK and death rates over ``simulations``.

    ``reference_row(job, simulations=500, index=3)["p_tpk_mc"]``
    """
    seed = encounter_seed(job.base_seed, index)
    drawn = draw_encounter(Random(seed), job)
    results = [
        fight(Random(encounter_seed(seed, run)), drawn.catalog, drawn.spec)
        for run in range(simulations)
    ]
    return drawn.features | {
        "p_tpk_mc": sum(result.tpk for result in results) / simulations,
        "p_any_death_mc": sum(result.any_agent_death for result in results) / simulations,
        "encounter_id": index,
        "seed": seed,
        "simulations": simulations,
    }


def generate_rows(
    job: GenerationJob, n_encounters: int, simulations: int = 1, workers: int | None = None
) -> list[DatasetRow]:
    """``n_encounters`` encounters x ``simulations`` combats, one row per combat, in
    encounter index order.

    ``workers`` defaults to every CPU; 1 runs inline without starting processes. Callers
    using more than one worker need an ``if __name__ == "__main__":`` guard (spawn).
    ``generate_rows(GenerationJob(catalog, settings, base_seed=1), 2_500, 20, workers=4)``
    """
    _require_simulations(simulations)
    encounters = run_indexed(partial(encounter_rows, job, simulations), n_encounters, workers)
    return [row for rows in encounters for row in rows]


def generate_reference_rows(
    job: GenerationJob, n_encounters: int, simulations: int, workers: int | None = None
) -> list[DatasetRow]:
    """K encounters x M simulations: one row per encounter with p_tpk_mc and p_any_death_mc.

    Use a ``base_seed`` other than the training set's, so reference encounters are new draws.
    Stat blocks stay as printed: the reference measures the model on real threats.
    ``generate_reference_rows(GenerationJob(catalog, settings, base_seed=2), 200, 1000)``
    """
    _require_simulations(simulations)
    printed = replace(job, settings=replace(job.settings, perturbation=None))
    return run_indexed(partial(reference_row, printed, simulations), n_encounters, workers)


def run_indexed[T](task: Callable[[int], T], count: int, workers: int | None = None) -> list[T]:
    """``[task(0), ..., task(count - 1)]``, split in chunks over a process pool.

    ``task`` must pickle (a module-level function or a ``partial`` of one).
    ``run_indexed(partial(encounter_rows, job, 1), 100, workers=2)``
    """
    if count < 0:
        raise ValueError(f"count must be an int >= 0, got {count!r}")
    worker_count = workers or os.cpu_count() or 1
    size = max(1, math.ceil(count / (worker_count * CHUNKS_PER_WORKER)))
    chunks = [range(start, min(start + size, count)) for start in range(0, count, size)]
    if worker_count == 1:
        return [row for chunk in chunks for row in _run_chunk(task, chunk)]
    with ProcessPoolExecutor(worker_count, mp_context=get_context("spawn")) as pool:
        return [row for rows in pool.map(_run_chunk, repeat(task), chunks) for row in rows]


def _require_simulations(simulations: int) -> None:
    if simulations < 1:
        raise ValueError(f"simulations must be an int >= 1, got {simulations!r}")


def _run_chunk[T](task: Callable[[int], T], indices: range) -> list[T]:
    return [task(index) for index in indices]
