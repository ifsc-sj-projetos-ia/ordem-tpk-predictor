"""A small in-memory catalog for tests and benchmarks, so nothing reads livro/ or configs/."""

from typing import Any

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.settings import CharacterRules, SamplingSettings
from ordem_tpk.rules.agents import ClassRules, ProtectionSpec, WeaponSpec
from ordem_tpk.rules.being import Attack, CheckBonus, Side
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from ordem_tpk.rules.reactions import (
    ConditionPenalty,
    Conditions,
    DefensiveReaction,
    DefensiveReactions,
    ReactionRules,
    SurpriseRules,
)
from ordem_tpk.rules.threats import ThreatSpec

NEX_LEVELS = (5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 99)

COMBATANT = ClassRules(
    "combatant", 20, 4, frozenset({"simple_weapons", "tactical_weapons", "light_protection"})
)
SPECIALIST = ClassRules("specialist", 16, 3, frozenset({"simple_weapons", "light_protection"}))
OCCULTIST = ClassRules("occultist", 12, 2, frozenset({"simple_weapons"}))

KNIFE = WeaponSpec("knife", 1, 4, 19, 2, "melee", "slashing", "simple_weapons", 0)
SPEAR = WeaponSpec("spear", 1, 6, 20, 2, "melee", "piercing", "simple_weapons", 0)
PISTOL = WeaponSpec(
    "pistol", 1, 12, 18, 2, "firing", "ballistic", "simple_weapons", 1, 0, "short_bullets"
)
BOW = WeaponSpec("bow", 1, 6, 20, 3, "firing", "piercing", "simple_weapons", 0, 0)
SWORD = WeaponSpec("sword", 1, 8, 19, 2, "melee", "slashing", "tactical_weapons", 1)
SHOTGUN = WeaponSpec("shotgun", 4, 6, 20, 3, "firing", "ballistic", "tactical_weapons", 1, 1)
UNARMED = WeaponSpec("unarmed", 1, 3, 20, 2, "melee", "impact", "simple_weapons", 0)

# Mirrors configs/rules.yaml surprise, conditions and defensive_reactions.
REACTION_RULES = ReactionRules(
    reactions=DefensiveReactions(
        per_round=1,
        block=DefensiveReaction("fortitude", "fortitude"),
        counterattack=DefensiveReaction("melee"),
        dodge=DefensiveReaction("reflexes", "reflexes"),
    ),
    surprise=SurpriseRules(
        first_round_with_turn=2, flat_footed=True, can_act=False, defensive_reactions=False
    ),
    conditions=Conditions(
        flat_footed=ConditionPenalty(-5, -1),
        helpless=ConditionPenalty(-10, reflexes_auto_fail=True),
        unconscious_can_act=False,
        unconscious_reactions=False,
        hurt_hit_points_fraction=0.5,
    ),
)

LIGHT = ProtectionSpec("light", 5, "light_protection", category=1)

ZOMBIE = ThreatSpec(
    "zombie",
    20,
    15,
    40,
    CheckBonus(1, 0),
    CheckBonus(2, 5),
    (Attack("claws", 1, CheckBonus(2, 5), (DamageComponent(1, 8, 3, "slashing"),)),),
    DamageDefenses(),
    reflexes=CheckBonus(1, 0),
    will=CheckBonus(1, 0),
)
CAIMAN = ThreatSpec(
    "caiman",
    40,
    18,
    70,
    CheckBonus(2, 5),
    CheckBonus(3, 5),
    (
        Attack("claws", 2, CheckBonus(2, 5), (DamageComponent(1, 6, 4, "slashing"),)),
        Attack("bite", 1, CheckBonus(3, 10), (DamageComponent(2, 8, 6, "piercing"),)),
    ),
    DamageDefenses(resistances={"ballistic": 5}),
    reflexes=CheckBonus(2, 5),
    will=CheckBonus(1, 0),
)
GHOST = ThreatSpec(
    "ghost",
    30,
    16,
    30,
    CheckBonus(3, 5),
    CheckBonus(1, 0),
    (Attack("touch", 1, CheckBonus(3, 5), (DamageComponent(2, 6, 0, "death"),)),),
    DamageDefenses(immunities=frozenset({"ballistic", "slashing", "piercing", "impact"})),
    reflexes=CheckBonus(3, 5),
    will=CheckBonus(3, 10),
)


def tiny_catalog() -> Catalog:
    """Three classes, a handful of weapons, two sampleable threats and one excluded.

    >>> sorted(tiny_catalog().sampleable_threats)
    ['caiman', 'zombie']
    """
    weapons = (KNIFE, SPEAR, PISTOL, BOW, SWORD, SHOTGUN, UNARMED)
    return Catalog(
        nex_levels=NEX_LEVELS,
        classes={rules.name: rules for rules in (COMBATANT, SPECIALIST, OCCULTIST)},
        weapons={weapon.name: weapon for weapon in weapons},
        protections={"light": LIGHT},
        threats={spec.threat_id: spec for spec in (ZOMBIE, CAIMAN, GHOST)},
        excluded_threats=frozenset({"ghost"}),
        encounter_balance={"easy": 0.5, "balanced": 1.0, "hard": 1.5},
        reaction_rules=REACTION_RULES,
    )


CHARACTER_RULES = CharacterRules(
    attribute_names=("agility", "strength", "intellect", "presence", "vigor"),
    start_value=1,
    points_to_distribute=4,
    may_lower_one_to_zero=True,
    max_at_creation=3,
    increase_at_nex=(20, 50, 80, 95),
    max_value=5,
    grade_bonuses=(5, 10, 15),
    grade_raise_at_nex=(35, 70),
    grade_raise_skill_base=2,
    grade_raise_skill_attribute="intellect",
)


ITEM_LIMITS_BY_NEX = (
    (5, {1: 2}),
    (15, {1: 3, 2: 1}),
    (30, {1: 3, 2: 2, 3: 1}),
    (55, {1: 3, 2: 3, 3: 2, 4: 1}),
    (99, {1: 3, 2: 3, 3: 3, 4: 2}),
)


def tiny_settings(**overrides: Any) -> SamplingSettings:
    """Sampling settings mirroring configs/encounters.yaml, tunable per test.

    >>> tiny_settings(max_nex=20).max_nex
    20
    """
    fields: dict[str, Any] = {
        "party_size_weights": {1: 1.0, 2: 2.0, 3: 4.0, 4: 4.0},
        "item_limits_by_nex": ITEM_LIMITS_BY_NEX,
        "max_nex": 50,
        "nex_offset_probability": 0.2,
        "challenge_ratio_by_nex": ((5, (0.25, 2.25)),),
        "max_threats": 12,
        "lower_attribute_to_zero_probability": 0.25,
        "attack_attribute_focus_probability": 0.8,
        "weapon_choice_top": 2,
        "excluded_weapons": frozenset({"unarmed"}),
        "attack_training_probability": {"combatant": 1.0, "specialist": 0.7, "occultist": 0.4},
        "save_training_probability": {"combatant": 1.0, "specialist": 0.5, "occultist": 0.3},
        "surprise_probability": {Side.PARTY: 0.05, Side.THREATS: 0.05},
        "protection": "light",
        "protection_probability": {"combatant": 0.8, "specialist": 0.5},
        "character_rules": CHARACTER_RULES,
        "medicine_training_probability": {"combatant": 0.1, "specialist": 0.4, "occultist": 0.2},
    }
    fields.update(overrides)
    return SamplingSettings(**fields)
