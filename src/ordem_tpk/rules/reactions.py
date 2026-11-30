"""Defensive reactions, surprise and the conditions they use (rulebook p. 83-85, 88, 310-311).

The numbers come from configs/rules.yaml (docs/adr/0009). Reaction policy: each option is
scored in expected HP (damage saved by block or dodge, damage dealt by a counterattack) and
``best_reaction`` takes the highest. Before a roll the target picks dodge, block (melee
only) or nothing, where nothing keeps its last reaction of the round for a counterattack
after a melee miss. Only beings with the trained skill react; threat stat blocks list no
trained skills, so in practice only agents react.
"""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from random import Random

from ordem_tpk.rules.attack import best_attack, expected_damage, hit_probability, strike
from ordem_tpk.rules.being import Attack, Being, Side, Status
from ordem_tpk.rules.healing import CareRules
from ordem_tpk.rules.policy import OPTIMAL_POLICY, DecisionPolicy
from ordem_tpk.rules.powers import DamageRitual
from ordem_tpk.rules.ritual_buffs import shed_image
from ordem_tpk.rules.rituals import cast_ritual, save_check

# What each defensive reaction answers and when it is declared, as the simulator plays it;
# configs/rules.yaml must say the same (catalog.reactions checks it).
REACTION_TIMING = {
    "block": ("targeted_by_melee_attack", "before_attack_roll"),
    "counterattack": ("melee_attack_missed_you", "after_attack_roll"),
    "dodge": ("targeted_by_attack", "before_attack_roll"),
}


@dataclass(frozen=True)
class ConditionPenalty:
    """A condition's Defense change and its effect on Reflexes tests (p. 310-311)."""

    defense: int
    reflexes_dice: int = 0
    reflexes_auto_fail: bool = False


@dataclass(frozen=True)
class Conditions:
    """The conditions the reactions, surprise and trail powers name (p. 88, 310-311)."""

    flat_footed: ConditionPenalty
    helpless: ConditionPenalty
    # Unconscious: helpless, no actions and no reactions.
    unconscious_can_act: bool
    unconscious_reactions: bool
    # Hurt (machucado): at or below this fraction of max HP.
    hurt_hit_points_fraction: float


@dataclass(frozen=True)
class DefensiveReaction:
    """One defensive reaction: the skill it needs trained and, for block and dodge, the skill
    whose flat bonus it adds (p. 88)."""

    requires_trained: str
    bonus_skill: str | None = None


@dataclass(frozen=True)
class DefensiveReactions:
    """Block, counterattack and dodge, at most ``per_round`` of them per being per round."""

    per_round: int
    block: DefensiveReaction
    counterattack: DefensiveReaction
    dodge: DefensiveReaction


@dataclass(frozen=True)
class SurpriseRules:
    """What being surprised costs (p. 83-85, 311): turns before ``first_round_with_turn``
    (unless ``can_act``), flat-footed until its first turn, and the defensive reactions
    (unless ``defensive_reactions``)."""

    first_round_with_turn: int
    flat_footed: bool
    can_act: bool
    defensive_reactions: bool


@dataclass(frozen=True)
class ReactionRules:
    """Everything configs/rules.yaml says about reactions, surprise and conditions."""

    reactions: DefensiveReactions
    surprise: SurpriseRules
    conditions: Conditions


def is_trained(being: Being, reaction: DefensiveReaction) -> bool:
    """Whether ``being`` has the skill ``reaction`` needs trained.

    ``is_trained(agent_with_reflexes, rules.dodge) is True``
    """
    return reaction.requires_trained in being.trained


def reaction_bonus(being: Being, reaction: DefensiveReaction) -> int:
    """The flat bonus ``reaction`` adds: its skill's grade plus flat modifiers, not dice.

    ``reaction_bonus(agent, rules.dodge) == agent.reflexes.bonus``
    """
    return 0 if reaction.bonus_skill is None else save_check(being, reaction.bonus_skill).bonus


def best_reaction(
    scores: Mapping[str | None, float], policy: DecisionPolicy = OPTIMAL_POLICY
) -> str | None:
    """The option worth the most HP (saved or dealt); ties go to the first listed, so list
    ``None`` (no reaction) first. The one place the choice is made; a finite ``policy``
    draws it by softmax over the same scores.

    >>> best_reaction({None: 0.0, "block": 1.0, "dodge": 2.5})
    'dodge'
    """
    if policy.optimal:
        return max(scores, key=lambda option: scores[option])
    return policy.sample(list(scores), scores.__getitem__)


def counterattack_value(defender: Being, attacker: Being, rules: DefensiveReactions) -> float:
    """Expected damage of the defender's one counterattack on ``attacker``; 0 untrained.

    ``counterattack_value(fighter, zombie, rules) > 0``
    """
    if not is_trained(defender, rules.counterattack):
        return 0.0
    return per_strike_damage(best_attack(defender, attacker), attacker.defense, attacker)


def per_strike_damage(attack: Attack, defense: int, target: Being) -> float:
    """Expected damage of one of the ``attack.count`` strikes on ``target`` at ``defense``.

    ``per_strike_damage(claws, agent.defense + 5, agent)`` is the damage left after a dodge.
    """
    return expected_damage(attack, defense, target.defenses) / attack.count


def guard_scores(
    attack: Attack, attacker: Being, target: Being, rules: DefensiveReactions, *, last: bool
) -> dict[str | None, float]:
    """Expected HP each choice before the roll is worth against one strike of ``attack``.

    Dodge and block save damage; no reaction keeps the reaction, worth a counterattack after
    a melee miss when it is the ``last`` one left this round.
    shortcut: block's value takes the resistance off each hit's mean, ignoring that a roll
    below it floors at 0. Upgrade if the policy needs the exact mean.
    ``guard_scores(claws, zombie, agent, rules, last=True)["dodge"]``
    """
    taken = per_strike_damage(attack, target.defense, target)
    hit = hit_probability(attack.check, target.defense)
    keep = (1 - hit) * counterattack_value(target, attacker, rules) if attack.melee and last else 0
    scores: dict[str | None, float] = {None: keep}
    if is_trained(target, rules.dodge):
        dodged = target.defense + reaction_bonus(target, rules.dodge)
        scores["dodge"] = taken - per_strike_damage(attack, dodged, target)
    if attack.melee and is_trained(target, rules.block):
        scores["block"] = min(taken, hit * reaction_bonus(target, rules.block))
    return scores


class CombatReactions:
    """One combat's defensive reactions and surprise; build a fresh one for every combat.

    Without ``rules`` nobody reacts and no side may be surprised. ``care`` (SAN and healing,
    rules.healing) rides along for the turns to read; None plays neither.
    ``run_combat(rng, party, threats, reactions=CombatReactions(rules, Side.PARTY))``
    """

    def __init__(
        self,
        rules: ReactionRules | None = None,
        surprised: Side | None = None,
        care: CareRules | None = None,
    ):
        if surprised is not None and rules is None:
            raise ValueError(f"surprised side {surprised.value!r} needs reaction rules, got None")
        self._rules = rules
        self._surprised = surprised
        self.care = care
        surprise = None if rules is None else rules.surprise
        late = surprise is not None and not surprise.can_act
        self._first_turn = surprise.first_round_with_turn if surprise and late else 1
        self._round = 0
        self._used: Counter[int] = Counter()
        # Surprised beings that have not had a turn yet, with the Defense and Reflexes dice
        # flat-footed took from them; undone as a change, so a ritual landed meanwhile stays.
        self._waiting: dict[int, tuple[int, int]] = {}

    def start(self, beings: Sequence[Being]) -> None:
        """Surprise ``beings`` of the surprised side: flat-footed until their first turn."""
        rules = self._rules
        if rules is None:
            return
        for being in (being for being in beings if being.side is self._surprised):
            before = (being.defense, being.reflexes.dice)
            if rules.surprise.flat_footed:
                make_flat_footed(being, rules.conditions.flat_footed)
            self._waiting[id(being)] = (before[0] - being.defense, before[1] - being.reflexes.dice)

    def start_round(self, number: int) -> None:
        """Every being gets its reactions back at the start of round ``number``."""
        self._round = number
        self._used.clear()

    def takes_turn(self, being: Being) -> bool:
        """False for a surprised being before its first turn; its first turn ends surprise."""
        if id(being) not in self._waiting:
            return True
        if self._round < self._first_turn:
            return False
        defense, dice = self._waiting.pop(id(being))
        being.defense += defense
        being.reflexes = replace(being.reflexes, dice=being.reflexes.dice + dice)
        return True

    def resolve(self, rng: Random, attack: Attack, attacker: Being, target: Being) -> int:
        """Every strike of ``attack`` on ``target``, with the target's reactions; the hits.

        Stops once either side of the exchange drops (a counterattack can drop the attacker).
        """
        hits = 0
        for _ in range(attack.count):
            # A dying agent may still attack (rules.trail_runtime.acts_while_dying).
            if not target.is_active or attacker.status is Status.DEAD:
                break
            defense_bonus, resistance = self._guard(attack, attacker, target)
            hit = strike(rng, attack, target, defense_bonus, resistance)
            hits += hit
            if not hit:
                shed_image(target)
            if not hit and attack.melee:
                self._counterattack(rng, attacker, target)
        return hits

    def cast(self, rng: Random, caster: Being, ritual: DamageRitual, targets: list[Being]) -> None:
        """Cast ``ritual`` on ``targets``: the damage roll and each target's save
        (rules.rituals); a seam so a turn can be scored without rolling (rules.turn_preview).

        ``reactions.cast(rng, occultist, flay, [zombie])``
        """
        cast_ritual(rng, caster, ritual, targets)

    def _guard(self, attack: Attack, attacker: Being, target: Being) -> tuple[int, int]:
        if self._rules is None:
            return 0, 0
        rules = self._rules.reactions
        # Neither dodge nor block possible: skip the scoring, the hot path of every strike.
        guards = {rules.dodge.requires_trained, rules.block.requires_trained}
        if guards.isdisjoint(target.trained) or not self._can_react(target):
            return 0, 0
        last = self._used[id(target)] + 1 >= rules.per_round
        choice = best_reaction(
            guard_scores(attack, attacker, target, rules, last=last), target.policy
        )
        if choice is None:
            return 0, 0
        self._used[id(target)] += 1
        if choice == "dodge":
            return reaction_bonus(target, rules.dodge), 0
        return 0, reaction_bonus(target, rules.block)

    def _counterattack(self, rng: Random, attacker: Being, target: Being) -> None:
        if self._rules is None or not self._can_react(target):
            return
        value = counterattack_value(target, attacker, self._rules.reactions)
        # Untrained (every threat stat block) is worth 0, and a softmax would still draw a
        # 0-vs-0 tie half the time: a threat without Luta counterattacked every other miss.
        if value <= 0:
            return
        if best_reaction({None: 0.0, "counterattack": value}, target.policy) is None:
            return
        self._used[id(target)] += 1
        strike(rng, best_attack(target, attacker, target.policy), attacker)

    def _can_react(self, being: Being) -> bool:
        if self._rules is None or self._used[id(being)] >= self._rules.reactions.per_round:
            return False
        return id(being) not in self._waiting or self._rules.surprise.defensive_reactions


def make_flat_footed(being: Being, penalty: ConditionPenalty) -> None:
    """Apply a flat-footed ``penalty`` to ``being``'s Defense and Reflexes dice.

    shortcut: a Reflexes attribute of 0 stays at 2d20-keep-lowest instead of 3; a Reflexes
    ritual on a surprised attribute-0 threat is that rare. Upgrade if it shows.
    ``make_flat_footed(agent, ConditionPenalty(-5, -1))``
    """
    being.defense += penalty.defense
    dice = max(being.reflexes.dice + penalty.reflexes_dice, 0)
    being.reflexes = replace(being.reflexes, dice=dice)
