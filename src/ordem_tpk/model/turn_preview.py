"""The party's turns as the simulator plays them, scored by expected damage instead of dice.

The main action alone (``rules.tactics.expected_turn_damage``) left out what the turn buys
around it: extra actions, Ataque Extra, the paid techniques and curses on every attack
(Energética turning the damage into Energy past the RD), buff rituals and their PE running
out over the rounds. The simulator's own turn code plays each turn here, on copies of the
beings; only the dice are swapped for expectations (docs/adr/0018).
"""

from collections import defaultdict
from collections.abc import Sequence
from copy import deepcopy
from random import Random

from ordem_tpk.rules.being import Attack, Being
from ordem_tpk.rules.effort_budget import (
    TurnContext,
    attack_value,
    boost_attack,
    play_plan,
    start_turn,
)
from ordem_tpk.rules.powers import DamageRitual
from ordem_tpk.rules.reactions import CombatReactions
from ordem_tpk.rules.rituals import expected_ritual_damage
from ordem_tpk.rules.tactics import plan_turn

# Turns previewed per agent: past them the last turn's damage repeats. Long enough for a
# NEX 99% limit (20 PE a turn) to run a 60 PE pool dry, short enough to stay cheap.
PREVIEW_ROUNDS = 6


class ExpectedStrikes(CombatReactions):
    """Adds each strike's and ritual's expected damage to its attacker instead of rolling;
    the target takes nothing, so the turn plays on with a standing enemy.

    ``ExpectedStrikes().dealt[id(agent)]`` after a turn of ``agent``.
    """

    def __init__(self) -> None:
        super().__init__()
        self.dealt: defaultdict[int, float] = defaultdict(float)

    def resolve(self, rng: Random, attack: Attack, attacker: Being, target: Being) -> int:
        self.dealt[id(attacker)] += attack_value(attack, target)
        # shortcut: every strike counts as a hit, so no miss is rerolled and Gladiador's PE
        # per hit runs a little high; upgrade if those trails show in the error.
        return attack.count

    def cast(self, rng: Random, caster: Being, ritual: DamageRitual, targets: list[Being]) -> None:
        # The first target only, as rules.tactics.expected_turn_damage counts it.
        self.dealt[id(caster)] += expected_ritual_damage(
            ritual, caster.powers.ritual_dc, targets[0]
        )


def party_damage_schedule(party: Sequence[Being], target: Being) -> list[list[float]]:
    """Per agent, the expected damage on ``target`` of each of its first ``PREVIEW_ROUNDS``
    turns, the party acting in order against ``target`` alone and nobody hurt; buffs one
    agent casts on another carry into that agent's later turns.

    ``party_damage_schedule([annihilator], kerberos)[0][0] > 0``
    """
    agents, foe = deepcopy((list(party), target))
    order = [*agents, foe]
    tally = ExpectedStrikes()
    # Never rolled: every die goes through ``tally``; the policy is optimal on fresh beings.
    rng = Random(0)
    schedule: list[list[float]] = [[] for _ in agents]
    for _ in range(PREVIEW_ROUNDS):
        for turns, agent in zip(schedule, agents, strict=True):
            before = tally.dealt[id(agent)]
            for _ in range(start_turn(agent, order)):
                _play_action(TurnContext(rng, agent, order, tally), foe, len(agents) > 1)
            turns.append(tally.dealt[id(agent)] - before)
    return schedule


def _play_action(context: TurnContext, foe: Being, allies_standing: bool) -> None:
    # rules.combat's attack action against the one enemy, its target policy left out.
    agent = context.being
    plan = plan_turn(
        agent,
        foe,
        allies_standing=allies_standing,
        preview=lambda attack: boost_attack(agent, attack, foe, pay=False),
    )
    play_plan(context, plan, foe)
