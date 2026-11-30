from collections import deque

import pytest

from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.party_form import AgentChoice, build_from_choice
from ordem_tpk.demo.simulation import DEFAULT_SEED, estimate_by_simulation
from tests.tiny_catalog import CHARACTER_RULES, tiny_catalog

CATALOG = tiny_catalog()
CREATION = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}
AGENT = build_from_choice(
    CATALOG, CHARACTER_RULES, AgentChoice("combatant", 5, CREATION, "sword", None, "trained"), "a1"
)


class SteppingClock:
    """A clock that returns scripted readings, so elapsed time is exact."""

    def __init__(self, readings: list[float]) -> None:
        self._readings = deque(readings)

    def __call__(self) -> float:
        return self._readings.popleft()


def test_estimate_is_a_rate_with_timing() -> None:
    spec = EncounterSpec((AGENT,), ("caiman", "caiman"))
    estimate = estimate_by_simulation(CATALOG, spec, 50, seed=3, clock=SteppingClock([1.0, 3.5]))
    assert estimate.simulations == 50
    assert estimate.seconds == 2.5
    assert 0.0 <= estimate.p_tpk <= estimate.p_any_death <= 1.0
    assert estimate.p_tpk > 0.5  # one NEX 5% agent against two caimans


def test_same_seed_gives_same_estimate() -> None:
    spec = EncounterSpec((AGENT,), ("zombie",))
    first = estimate_by_simulation(CATALOG, spec, 40, seed=9, clock=SteppingClock([0.0, 1.0]))
    second = estimate_by_simulation(CATALOG, spec, 40, seed=9, clock=SteppingClock([5.0, 6.0]))
    assert first == second


def test_needs_at_least_one_simulation() -> None:
    with pytest.raises(ValueError, match="simulations must be an int >= 1, got 0"):
        estimate_by_simulation(CATALOG, EncounterSpec((AGENT,), ("zombie",)), 0)


def test_default_seed_gives_stable_results() -> None:
    # RF01.k: two runs of the same encounter with the default seed agree exactly.
    spec = EncounterSpec((AGENT,), ("caiman",))
    first = estimate_by_simulation(CATALOG, spec, 40)
    second = estimate_by_simulation(CATALOG, spec, 40, seed=DEFAULT_SEED)
    assert (first.p_tpk, first.p_any_death) == (second.p_tpk, second.p_any_death)


def test_estimate_keeps_the_rounds_of_every_combat() -> None:
    spec = EncounterSpec((AGENT,), ("zombie",))
    estimate = estimate_by_simulation(CATALOG, spec, 20, seed=1)
    assert len(estimate.rounds) == 20
    assert all(rounds >= 1 for rounds in estimate.rounds)


def test_estimate_keeps_the_agents_down_after_every_combat() -> None:
    spec = EncounterSpec((AGENT,), ("zombie",))
    estimate = estimate_by_simulation(CATALOG, spec, 20, seed=1)
    assert len(estimate.downed) == 20
    # One agent: down after exactly the TPKs.
    assert sum(estimate.downed) == round(estimate.p_tpk * 20)
