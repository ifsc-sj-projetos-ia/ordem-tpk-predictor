"""How many rounds each side needs to drop the other, as the simulator fights (docs/adr/0018).

The threats focus the standing agent with the fewest HP, and one threat turn drops at most
one agent: the rest of a big hit is wasted on a fallen target. Each agent loses its turns
from the moment it drops, so the party's damage shrinks as the threats work through it,
fragile casters first. The party's damage per round comes from its previewed turns
(``turn_preview``): every extra action, attack, technique and buff, and the PE running out.

Both clocks only ever grow with one more threat (docs/adr/0015): it adds HP to chew and
pressure on every agent, and drops nobody later.
"""

import math
from collections.abc import Sequence

from ordem_tpk.model.mechanics_features import guard_saving
from ordem_tpk.model.turn_preview import party_damage_schedule
from ordem_tpk.rules.attack import hit_probability
from ordem_tpk.rules.being import Being, CheckBonus
from ordem_tpk.rules.combat import DEFAULT_MAX_ROUNDS
from ordem_tpk.rules.reactions import ReactionRules
from ordem_tpk.rules.tactics import expected_turn_damage

# "Rounds to drop" features are capped at the simulator's round cap: past it the combat is a
# stalemate anyway, and the cap keeps a zero damage per round from producing inf.
ROUNDS_CAP = float(DEFAULT_MAX_ROUNDS)


def rounds_to_drop(hit_points: float, damage: float) -> float:
    """Rounds ``damage`` per round needs to remove ``hit_points``, capped at ``ROUNDS_CAP``.

    >>> rounds_to_drop(60, 20.0)
    3.0
    >>> rounds_to_drop(60, 0.0)
    100.0
    """
    if damage * ROUNDS_CAP <= hit_points:
        return ROUNDS_CAP
    return hit_points / damage


def drop_clocks(
    party: Sequence[Being], threats: Sequence[Being], reactions: ReactionRules | None
) -> dict[str, float]:
    """``rounds_for_threats_to_drop_party`` and ``rounds_for_party_to_drop_threats`` of fresh
    beings; ``reactions`` (None: nobody reacts) takes each agent's dodge or block off.

    ``drop_clocks([agent], [zombie], None)["rounds_for_party_to_drop_threats"]``
    """
    each = [
        max(
            rounds_to_drop(agent.max_hit_points, _pressure(agent, threats, reactions)),
            1 / len(threats),
        )
        for agent in party
    ]
    schedules = [party_damage_schedule(party, threat) for threat in threats]
    return {
        "rounds_for_threats_to_drop_party": min(sum(each), ROUNDS_CAP),
        "rounds_for_party_to_drop_threats": rounds_to_deal(
            [threat.max_hit_points for threat in threats],
            schedules,
            drop_times(
                [agent.max_hit_points for agent in party],
                each,
                [initiative_edge(agent, threats) for agent in party],
            ),
        ),
    }


def _pressure(agent: Being, threats: Sequence[Being], reactions: ReactionRules | None) -> float:
    # Every threat's turn on this agent, less the one reaction a round it saves the most with:
    # never below a threat's own damage, since a reaction saves at most one strike of it.
    damage = sum(expected_turn_damage(threat, agent, len(threats) > 1) for threat in threats)
    if reactions is None:
        return damage
    return damage - max(guard_saving(agent, threat, reactions) for threat in threats)


def initiative_edge(agent: Being, threats: Sequence[Being]) -> float:
    """Chance ``agent`` acts before the threats each round (ties split): against the fastest
    threat, so one more threat never helps, though the simulator rolls the slowest (p. 83).

    >>> from ordem_tpk.rules.being import CheckBonus, Side
    >>> save = CheckBonus(1, 0)
    >>> zombie = Being("zombie", Side.THREATS, 10, 9, (), save, save, reflexes=save, will=save)
    >>> round(initiative_edge(zombie, [zombie]), 6)
    0.5
    """
    return min(_beats(agent.initiative, threat.initiative) for threat in threats)


def _beats(check: CheckBonus, rival: CheckBonus) -> float:
    edge = 0.0
    for total in range(rival.bonus + 1, rival.bonus + 21):
        rival_rolls = hit_probability(rival, total) - hit_probability(rival, total + 1)
        ties = hit_probability(check, total) - hit_probability(check, total + 1)
        edge += rival_rolls * (hit_probability(check, total + 1) + ties / 2)
    return edge


def drop_times(
    hit_points: Sequence[float], rounds_each: Sequence[float], head_start: Sequence[float]
) -> list[float]:
    """When each agent stops acting, the fewest HP first, each after the rounds it takes
    alone, less the turn it misses when the threats act first (``head_start``: the chance it
    acts first); the toughest never does, so the party keeps fighting with its last agent and
    the clock stays finite and graded past a TPK.

    >>> drop_times([50, 20, 80], [2.0, 1.0, 4.0], [1.0, 0.5, 0.5])
    [3.0, 0.5, inf]
    """
    order = sorted(range(len(hit_points)), key=lambda index: hit_points[index])
    times = [math.inf] * len(hit_points)
    elapsed = 0.0
    for index in order[:-1]:
        elapsed += rounds_each[index]
        times[index] = max(elapsed - (1 - head_start[index]), 0.0)
    return times


def rounds_to_deal(
    threat_hit_points: Sequence[float],
    schedules: Sequence[Sequence[Sequence[float]]],
    agent_drops: Sequence[float],
) -> float:
    """Rounds the party needs to remove every threat's HP, the fewest HP first, each at the
    party's per-turn damage on it (``schedules[threat][agent][turn]``, the last turn
    repeating) from agents still standing; capped at ``ROUNDS_CAP``.

    >>> rounds_to_deal([30, 10], [[[10.0]], [[10.0]]], [math.inf])
    4.0
    """
    elapsed = 0.0
    for hit_points, schedule in sorted(
        zip(threat_hit_points, schedules, strict=True), key=lambda pair: pair[0]
    ):
        rates = [_non_increasing(turns) for turns in schedule]
        elapsed = _time_to_deal(hit_points, rates, agent_drops, elapsed)
    return min(elapsed, ROUNDS_CAP)


def _non_increasing(turns: Sequence[float]) -> list[float]:
    # A turn spent buffing counts at the best later turn: the party's damage may then only
    # fall with time, so a threat dealt with later is never dealt with faster.
    return [max(turns[index:]) for index in range(len(turns))]


def _time_to_deal(
    hit_points: float, rates: Sequence[Sequence[float]], agent_drops: Sequence[float], start: float
) -> float:
    needed, now = hit_points, start
    while now < ROUNDS_CAP:
        turn = math.floor(now)
        until = min([turn + 1.0, *(drop for drop in agent_drops if drop > now)])
        rate = sum(
            turns[min(turn, len(turns) - 1)]
            for turns, drop in zip(rates, agent_drops, strict=True)
            if drop > now
        )
        if rate * (until - now) >= needed:
            return now + needed / rate
        needed -= rate * (until - now)
        now = until
    return ROUNDS_CAP
