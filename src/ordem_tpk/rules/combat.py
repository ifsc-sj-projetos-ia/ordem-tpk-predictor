"""One simulated combat: initiative, rounds of turns, and the TPK outcome (rulebook p. 83-84)."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from random import Random

from ordem_tpk.rules.being import Being, Side, Status
from ordem_tpk.rules.dice import roll_test
from ordem_tpk.rules.effort_budget import (
    TurnContext,
    boost_attack,
    play_plan,
    sanity_payer,
    start_turn,
)
from ordem_tpk.rules.gm_style import GmStyle
from ordem_tpk.rules.policy import OPTIMAL, DecisionPolicy
from ordem_tpk.rules.reactions import CombatReactions
from ordem_tpk.rules.rituals import tick_sustained
from ordem_tpk.rules.sanity import advance_insanity, resolve_disturbing_presence
from ordem_tpk.rules.tactics import plan_turn
from ordem_tpk.rules.wounds import begin_turn

TargetPolicy = Callable[[Being, Sequence[Being], Random], Being]
DEFAULT_MAX_ROUNDS = 100


@dataclass(frozen=True)
class CombatResult:
    """Outcome of one combat.

    ``tpk`` means every agent was down (dying, dead or insane) at the same time. A
    ``stalemate`` combat hit the round cap with both sides still standing.
    """

    tpk: bool
    agent_deaths: int
    rounds: int
    stalemate: bool
    # Agents down (dying, dead or insane) when the combat ended; the party size on a TPK.
    agents_down: int
    # Each agent's status when the combat ended, in party order: active, dying (went down),
    # dead or insane. First aid and Reanimação can bring a downed agent back before the end.
    agent_statuses: tuple[Status, ...] = ()
    # HP the party lost on each threat's turns, in threat order: the damage it dealt.
    threat_damage: tuple[int, ...] = ()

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


def target_by_policy(attacker: Being, candidates: Sequence[Being], rng: Random) -> Being:
    """The attacker side's policy (``Being.policy``, docs/adr/0013): the fewest HP when
    optimal, else a softmax over minus each candidate's HP; a merciful GM's threats weigh
    their targets by ``Being.gm_style`` instead (docs/adr/0019).

    ``target_by_policy(zombie, [agent_a, agent_b], rng)``
    """
    if attacker.gm_style is not None:
        return attacker.gm_style.choose_target(attacker, candidates)
    policy = attacker.policy
    if policy.optimal:
        return target_lowest_hit_points(attacker, candidates, rng)
    return policy.sample(candidates, lambda candidate: -float(candidate.hit_points))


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


def run_combat(  # noqa: PLR0913 - each is an independent knob of one combat
    rng: Random,
    party: Sequence[Being],
    threats: Sequence[Being],
    choose_target: TargetPolicy = target_by_policy,
    max_rounds: int = DEFAULT_MAX_ROUNDS,
    *,
    reactions: CombatReactions | None = None,
    party_tactics: float = OPTIMAL,
    gm_tactics: float = OPTIMAL,
    gm_mercy: float = 0.0,
) -> CombatResult:
    """Simulate one combat to the end and report whether it was a TPK.

    ``reactions`` (fresh per combat) plays defensive reactions and surprise, and carries the
    SAN and healing rules (``reactions.care``); without it nobody reacts, heals or loses SAN.
    ``party_tactics`` and ``gm_tactics`` are each side's softmax precision (rules.policy);
    the default ``OPTIMAL`` keeps every choice the argmax and draws no extra dice.
    ``gm_mercy`` (0 to 1, rules.gm_style) softens how the threats pick targets; 0 is focus fire.
    ``run_combat(Random(42), party, threats).tpk``
    """
    if not party or not threats:
        raise ValueError(
            f"combat needs both sides; got {len(party)} agents and {len(threats)} threats"
        )
    _seat_policies(rng, party, party_tactics)
    _seat_policies(rng, threats, gm_tactics)
    style = _seat_gm_style(threats, gm_mercy)
    order = initiative_order(rng, party, threats)
    reactions = reactions or CombatReactions()
    reactions.start(order)
    if reactions.care is not None:
        resolve_disturbing_presence(rng, party, threats, reactions.care.sanity.presence)
    # Keyed by identity: two copies of one threat are equal dataclasses but deal their own damage.
    dealt = {id(threat): 0 for threat in threats}
    for round_number in range(1, max_rounds + 1):
        _start_round(reactions, style, round_number)
        if _play_round(rng, order, choose_target, dealt, reactions):
            return _result(party, threats, dealt, round_number, stalemate=False)
    return _result(party, threats, dealt, max_rounds, stalemate=True)


def _seat_policies(rng: Random, side: Sequence[Being], tactics: float) -> None:
    for being in side:
        being.policy = DecisionPolicy(tactics, rng)


def _start_round(reactions: CombatReactions, style: GmStyle | None, number: int) -> None:
    reactions.start_round(number)
    if style is not None:
        style.start_round()


def _seat_gm_style(threats: Sequence[Being], mercy: float) -> GmStyle | None:
    """One shared GM memory for the threats; None at mercy 0, the focus fire of before."""
    if not 0 <= mercy <= 1:
        raise ValueError(f"gm_mercy must be a float in [0, 1], got {mercy!r}")
    style = GmStyle(mercy) if mercy > 0 else None
    for threat in threats:
        threat.gm_style = style
    return style


def _play_round(
    rng: Random,
    order: Sequence[Being],
    choose_target: TargetPolicy,
    dealt: dict[int, int],
    reactions: CombatReactions,
) -> bool:
    """Play every turn of one round; True as soon as one side has nobody standing.

    The party's HP lost during a threat's turn is added to ``dealt`` under that threat.
    """
    for being in (being for being in order if reactions.takes_turn(being)):
        # Only threat turns are measured: an agent's turn never costs the party HP.
        before = _party_hit_points(order) if being.side is Side.THREATS else 0
        threats = [enemy for enemy in order if enemy.side is Side.THREATS]
        threat_hit_points = [threat.hit_points for threat in threats]
        tick_sustained(rng, being)
        _take_turn(rng, being, order, choose_target, reactions)
        if being.side is Side.THREATS:
            dealt[id(being)] += before - _party_hit_points(order)
        elif threats[0].gm_style is not None:
            threats[0].gm_style.remember_hits(being, threats, threat_hit_points)
        if _side_down(order, Side.PARTY) or _side_down(order, Side.THREATS):
            return True
    return False


def _take_turn(
    rng: Random,
    being: Being,
    order: Sequence[Being],
    choose_target: TargetPolicy,
    reactions: CombatReactions,
) -> None:
    """A turn: one standard action, or as many as the trail's PE buys (rules.effort_budget)."""
    if reactions.care is not None:
        advance_insanity(being, reactions.care.sanity)
    if not begin_turn(being):
        return
    for _ in range(start_turn(being, order, sanity_payer(rng, reactions), rng)):
        _take_attack_action(rng, being, order, choose_target, reactions)


def _party_hit_points(beings: Sequence[Being]) -> int:
    return sum(being.hit_points for being in beings if being.side is Side.PARTY)


def _take_attack_action(
    rng: Random,
    attacker: Being,
    order: Sequence[Being],
    choose_target: TargetPolicy,
    reactions: CombatReactions,
) -> None:
    enemies = [being for being in order if being.side is not attacker.side and being.is_active]
    if not enemies:
        return
    target = choose_target(attacker, enemies, rng)
    allies = [being for being in order if being.side is attacker.side and being is not attacker]
    plan = plan_turn(
        attacker,
        target,
        allies_standing=any(ally.is_active for ally in allies),
        sustaining=any(enemy.sustained and enemy.sustained.caster is attacker for enemy in enemies),
        policy=attacker.policy,
        preview=lambda attack: boost_attack(attacker, attack, target, pay=False),
    )
    play_plan(TurnContext(rng, attacker, order, reactions), plan, target)


def _side_down(beings: Sequence[Being], side: Side) -> bool:
    return not any(being.is_active for being in beings if being.side is side)


def _result(
    party: Sequence[Being],
    threats: Sequence[Being],
    dealt: dict[int, int],
    rounds: int,
    *,
    stalemate: bool,
) -> CombatResult:
    return CombatResult(
        tpk=_side_down(party, Side.PARTY),
        agent_deaths=sum(agent.status is Status.DEAD for agent in party),
        rounds=rounds,
        stalemate=stalemate,
        agents_down=sum(not agent.is_active for agent in party),
        agent_statuses=tuple(agent.status for agent in party),
        threat_damage=tuple(dealt[id(threat)] for threat in threats),
    )
