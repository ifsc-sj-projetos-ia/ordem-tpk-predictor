from collections import deque
from dataclasses import replace

import pytest

from ordem_tpk.dataset.sampling import EncounterSpec
from ordem_tpk.demo.party_form import AgentChoice, build_from_choice
from ordem_tpk.demo.simulation import DEFAULT_SEED, damage_shares, estimate_by_simulation
from ordem_tpk.rules.being import Side
from ordem_tpk.rules.combat import CombatResult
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


def test_estimate_gives_each_agent_its_down_and_death_rates() -> None:
    spec = EncounterSpec((AGENT, AGENT), ("caiman", "caiman"))
    estimate = estimate_by_simulation(CATALOG, spec, 30, seed=2)
    assert len(estimate.p_down) == len(estimate.p_dead) == 2
    pairs = zip(estimate.p_down, estimate.p_dead, strict=True)
    assert all(0.0 <= dead <= down <= 1.0 for down, dead in pairs)
    assert max(estimate.p_down) > 0


def test_estimate_splits_the_damage_by_threat_id() -> None:
    spec = EncounterSpec((AGENT,), ("caiman", "zombie", "caiman"))
    estimate = estimate_by_simulation(CATALOG, spec, 30, seed=2)
    assert [threat_id for threat_id, _ in estimate.damage_share] == ["caiman", "zombie"]
    assert sum(share for _, share in estimate.damage_share) == pytest.approx(1.0)


def test_no_damage_gives_zero_shares() -> None:
    result = CombatResult(False, 0, 100, True, 0, threat_damage=(0,))
    assert damage_shares(["zombie"], [result]) == (("zombie", 0.0),)


def test_a_surprised_party_falls_more_often() -> None:
    spec = EncounterSpec((AGENT,), ("zombie",))
    calm = estimate_by_simulation(CATALOG, spec, 200, clock=SteppingClock([0.0, 1.0]))
    ambushed = replace(spec, surprise=Side.PARTY)
    surprised = estimate_by_simulation(CATALOG, ambushed, 200, clock=SteppingClock([0.0, 1.0]))
    assert surprised.p_any_death > calm.p_any_death
