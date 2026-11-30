"""Read the surprise, conditions and defensive_reactions keys of configs/rules.yaml (pure)."""

from collections.abc import Collection, Mapping
from typing import Any

from ordem_tpk.catalog.fields import (
    require_int,
    require_key,
    require_list,
    require_mapping,
    require_number,
    require_str,
)
from ordem_tpk.catalog.rituals import SAVES
from ordem_tpk.rules.reactions import (
    REACTION_TIMING,
    ConditionPenalty,
    Conditions,
    DefensiveReaction,
    DefensiveReactions,
    ReactionRules,
    SurpriseRules,
)

REACTION_KEYS = ("surprise", "conditions", "defensive_reactions")
# The only condition surprise may impose that the simulator plays.
SURPRISE_CONDITIONS = frozenset({"flat_footed"})


def parse_reaction_rules(rules: Mapping[str, Any]) -> ReactionRules | None:
    """The three reaction keys of the rules mapping, or None when it has none of them.

    ``parse_reaction_rules(rules_doc).reactions.dodge.requires_trained == "reflexes"``
    """
    if not any(key in rules for key in REACTION_KEYS):
        return None
    skills = require_mapping(require_key(rules, "skills", "rules"), "skills")
    return ReactionRules(
        reactions=parse_defensive_reactions(
            require_key(rules, "defensive_reactions", "rules"), skills
        ),
        surprise=parse_surprise(require_key(rules, "surprise", "rules")),
        conditions=parse_conditions(require_key(rules, "conditions", "rules")),
    )


def parse_surprise(value: object) -> SurpriseRules:
    """``surprise:`` (rulebook p. 83-85, 311).

    ``parse_surprise({"first_round_with_turn": 2, "conditions": ["flat_footed"],
    "can_act": False, "defensive_reactions": False}).flat_footed is True``
    """
    fields = require_mapping(value, "surprise")
    conditions = {
        require_str(name, "surprise.conditions[]")
        for name in require_list(require_key(fields, "conditions", "surprise"), "surprise")
    }
    if not conditions <= SURPRISE_CONDITIONS:
        raise ValueError(
            f"surprise.conditions {sorted(conditions)} name conditions the simulator does not "
            f"impose on surprise; expected a subset of {sorted(SURPRISE_CONDITIONS)}"
        )
    first = require_int(require_key(fields, "first_round_with_turn", "surprise"), "surprise")
    if first < 1:
        raise ValueError(f"surprise.first_round_with_turn must be an int >= 1, got {first!r}")
    return SurpriseRules(
        first_round_with_turn=first,
        flat_footed="flat_footed" in conditions,
        can_act=_require_bool(fields, "can_act", "surprise"),
        defensive_reactions=_require_bool(fields, "defensive_reactions", "surprise"),
    )


def parse_conditions(value: object) -> Conditions:
    """``conditions:`` (rulebook p. 88, 310-311).

    ``parse_conditions(rules_doc["conditions"]).flat_footed.defense == -5``
    """
    fields = require_mapping(value, "conditions")
    flat_footed = require_mapping(require_key(fields, "flat_footed", "conditions"), "flat_footed")
    helpless = require_mapping(require_key(fields, "helpless", "conditions"), "helpless")
    unconscious = require_mapping(
        require_key(fields, "unconscious", "conditions"), "conditions.unconscious"
    )
    hurt = require_mapping(require_key(fields, "hurt", "conditions"), "conditions.hurt")
    fraction = require_number(
        require_key(hurt, "hit_points_fraction_at_most", "conditions.hurt"), "conditions.hurt"
    )
    if not 0 < fraction <= 1:
        raise ValueError(f"conditions.hurt fraction must be in (0, 1], got {fraction!r}")
    return Conditions(
        flat_footed=ConditionPenalty(
            defense=_condition_int(flat_footed, "defense", "flat_footed"),
            reflexes_dice=_condition_int(flat_footed, "reflexes_dice", "flat_footed"),
        ),
        helpless=ConditionPenalty(
            defense=_condition_int(helpless, "defense", "helpless"),
            reflexes_auto_fail=_require_bool(helpless, "reflexes_auto_fail", "helpless"),
        ),
        unconscious_can_act=_require_bool(unconscious, "can_act", "unconscious"),
        unconscious_reactions=_require_bool(unconscious, "reactions", "unconscious"),
        hurt_hit_points_fraction=fraction,
    )


def parse_defensive_reactions(value: object, skills: Collection[str]) -> DefensiveReactions:
    """``defensive_reactions:`` (rulebook p. 88); each skill must be one of ``skills``.

    ``parse_defensive_reactions(doc, ["melee", "fortitude", "reflexes"]).per_round == 1``
    """
    fields = require_mapping(value, "defensive_reactions")
    per_round = require_int(
        require_key(fields, "per_round", "defensive_reactions"), "defensive_reactions.per_round"
    )
    if per_round < 0:
        raise ValueError(f"defensive_reactions.per_round must be an int >= 0, got {per_round!r}")
    return DefensiveReactions(
        per_round=per_round,
        block=_parse_reaction(fields, "block", skills),
        counterattack=_parse_reaction(fields, "counterattack", skills),
        dodge=_parse_reaction(fields, "dodge", skills),
    )


def _parse_reaction(
    fields: Mapping[str, Any], name: str, skills: Collection[str]
) -> DefensiveReaction:
    where = f"defensive_reactions.{name}"
    entry = require_mapping(require_key(fields, name, "defensive_reactions"), where)
    timing = (
        require_str(require_key(entry, "trigger", where), f"{where}.trigger"),
        require_str(require_key(entry, "declare", where), f"{where}.declare"),
    )
    if timing != REACTION_TIMING[name]:
        raise ValueError(
            f"{where} (trigger, declare) is {timing!r}; the simulator plays "
            f"{REACTION_TIMING[name]!r}"
        )
    effect = require_mapping(require_key(entry, "effect", where), f"{where}.effect")
    bonus_skill = effect.get("skill")
    return DefensiveReaction(
        requires_trained=_skill(require_key(entry, "requires_trained", where), where, skills),
        bonus_skill=None if bonus_skill is None else _skill(bonus_skill, f"{where}.effect", SAVES),
    )


def _skill(value: object, where: str, skills: Collection[str]) -> str:
    skill = require_str(value, where)
    if skill not in skills:
        raise ValueError(f"{where} names skill {skill!r}; expected one of {sorted(skills)}")
    return skill


def _condition_int(fields: Mapping[str, Any], key: str, where: str) -> int:
    return require_int(require_key(fields, key, where), f"conditions.{where}.{key}")


def _require_bool(fields: Mapping[str, Any], key: str, where: str) -> bool:
    value = require_key(fields, key, where)
    if not isinstance(value, bool):
        raise ValueError(f"{where}.{key} must be true or false, got {value!r}")
    return value
