"""One simulated combat: initiative, rounds of turns, and the TPK outcome (rulebook p. 83-84)."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from random import Random

from ordem_tpk.rules.attack import resolve_attack
from ordem_tpk.rules.being import Being, Side, Status
from ordem_tpk.rules.dice import roll_test
from ordem_tpk.rules.tactics import plan_turn
from ordem_tpk.rules.wounds import begin_turn

TargetPolicy = Callable[[Being, Sequence[Being], Random], Being]
DEFAULT_MAX_ROUNDS = 100


@dataclass(frozen=True)
class CombatResult:
    """Outcome of one combat.

    ``tpk`` means every agent was down (dying or dead) at the same time. A ``stalemate``
    combat hit the round cap with both sides still standing.
    """

    tpk: bool
    agent_deaths: int
    rounds: int
    stalemate: bool
    # Agents down (dying or dead) when the combat ended; equals the party size on a TPK.
    agents_down: int

    @property
    def any_agent_death(self) -> bool:
        """At least one agent died, counting a TPK as deaths.

        >>> result = CombatResult(False, agent_deaths=1, rounds=4, stalemate=False, agents_down=1)
        >>> result.any_agent_death
        True
        """
        return self.tpk or self.agent_deaths > 0


def target_lowest_hit_points(attacker: Being, candidates: Sequence[Being], rng: Random) -> Being:
    """Default policy: focus the standing enemy with the fewest HP.

    Only standing enemies are candidates, so nobody spends turns on downed agents.
    ``target_lowest_hit_points(zombie, [agent_a, agent_b], rng)``
    """
    return min(candidates, key=lambda candidate: candidate.hit_points)


def initiative_order(rng: Random, party: Sequence[Being], threats: Sequence[Being]) -> list[Being]:
    """Turn order for the whole combat, fixed after one roll each (rulebook p. 83).

    Each agent rolls; the GM rolls once for all threats with the lowest threat bonus. Ties are
    broken at random, and threats keep acting as one block.
    ``initiative_order(rng, party, threats)[0]`` acts first every round.
    """
    entries = [(_initiative_total(rng, agent), rng.random(), agent) for agent in party]
    slowest = min(threats, key=lambda threat: (threat.initiative.bonus, threat.initiative.dice))
    threat_total, threat_tiebreak = _initiative_total(rng, slowest), rng.random()
    entries += [(threat_total, threat_tiebreak, threat) for threat in threats]
    entries.sort(key=lambda entry: (entry[0], entry[1]), reverse=True)
    return [being for _, _, being in entries]


def _initiative_total(rng: Random, being: Being) -> int:
    return roll_test(rng, being.initiative.dice, being.initiative.bonus).total


def run_combat(
    rng: Random,
    party: Sequence[Being],
    threats: Sequence[Being],
    choose_target: TargetPolicy = target_lowest_hit_points,
    max_rounds: int = DEFAULT_MAX_ROUNDS,
) -> CombatResult:
    """Simulate one combat to the end and report whether it was a TPK.

    ``run_combat(Random(42), party, threats).tpk``
    """
    if not party or not threats:
        raise ValueError(
            f"combat needs both sides; got {len(party)} agents and {len(threats)} threats"
        )
    order = initiative_order(rng, party, threats)
    for round_number in range(1, max_rounds + 1):
        if _play_round(rng, order, choose_target):
            return _result(party, round_number, stalemate=False)
    return _result(party, max_rounds, stalemate=True)


def _play_round(rng: Random, order: Sequence[Being], choose_target: TargetPolicy) -> bool:
    """Play every turn of one round; True as soon as one side has nobody standing."""
    for being in order:
        if begin_turn(being):
            _take_attack_action(rng, being, order, choose_target)
        if _side_down(order, Side.PARTY) or _side_down(order, Side.THREATS):
            return True
    return False


def _take_attack_action(
    rng: Random, attacker: Being, order: Sequence[Being], choose_target: TargetPolicy
) -> None:
    enemies = [being for being in order if being.side is not attacker.side and being.is_active]
    target = choose_target(attacker, enemies, rng)
    plan = plan_turn(attacker, target)
    attacker.effort_points -= plan.effort_cost
    resolve_attack(rng, plan.attack, target)


def _side_down(beings: Sequence[Being], side: Side) -> bool:
    return not any(being.is_active for being in beings if being.side is side)


def _result(party: Sequence[Being], rounds: int, *, stalemate: bool) -> CombatResult:
    return CombatResult(
        tpk=_side_down(party, Side.PARTY),
        agent_deaths=sum(agent.status is Status.DEAD for agent in party),
        rounds=rounds,
        stalemate=stalemate,
        agents_down=sum(not agent.is_active for agent in party),
    )
