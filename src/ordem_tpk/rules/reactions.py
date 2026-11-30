"""Defensive reactions, surprise and the conditions they use (rulebook p. 83-85, 88, 310-311).

The numbers come from configs/rules.yaml (docs/adr/0009).
"""

from dataclasses import dataclass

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
