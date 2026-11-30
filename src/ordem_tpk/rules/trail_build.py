"""Passive trail effects folded into a fresh agent's numbers (configs/trails.yaml, ADR 0009).

A passive effect costs no PE and needs no action; when its condition is about the agent's
own weapon (melee, firearm, favorite weapon...) it is settled here once. Everything else the
trail gives stays in ``Powers.trail_effects`` for the turn logic (``effort_budget``).
"""

from collections.abc import Iterable, Mapping
from dataclasses import replace
from math import prod

from ordem_tpk.rules.being import Attack, Being, CheckBonus
from ordem_tpk.rules.damage import DamageDefenses
from ordem_tpk.rules.powers import AttackBoost, DamageRitual
from ordem_tpk.rules.trails import FAVORITE_WEAPON, Trail, TrailEffect

# Conditions that depend only on the agent's weapon and training, known when it is built.
# heavy_protection (wearing it, Tanque de Guerra) is known when built too.
WEAPON_CONDITIONS = frozenset(
    {
        "melee",
        "firing",
        "firearm",
        "long_bullet_firearm",
        "bow",
        "heavy_protection",
        FAVORITE_WEAPON,
        "after_aim",
    }
)
PASSIVE_KINDS = frozenset(
    {
        "damage_bonus",
        "extra_damage_dice",
        "threat_range_bonus",
        "multiplier_bonus",
        "max_damage_on_critical",
        "defense_bonus",
        "damage_resistance",
        "hit_points_bonus",
        "sanity_bonus",
        "initiative_bonus",
        "special_attack_multiplier",
        "ritual_dc_bonus",
        "ritual_damage_bonus",
        "save_bonus",
        "effort_limit_bonus",
    }
)
# "types: all" in damage_resistance: every damage type the catalog uses (rulebook p. 64, 116).
ALL_DAMAGE_TYPES = (
    "ballistic",
    "slashing",
    "impact",
    "piercing",
    "fire",
    "cold",
    "electricity",
    "chemical",
    "mental",
    "blood",
    "death",
    "knowledge",
    "energy",
    "fear",
)


def agent_conditions(kind: str, damage_type: str, ammo: str | None, aims: bool) -> frozenset[str]:
    """The weapon conditions that hold for an agent's attacks; ``aims`` = trained Pontaria,
    which the move action "mirar" needs (rulebook p. 87).

    >>> sorted(agent_conditions("firing", "ballistic", "long_bullets", aims=False))
    ['favorite_weapon', 'firearm', 'firing', 'long_bullet_firearm']
    """
    if kind == "melee":
        return frozenset({FAVORITE_WEAPON, "melee"})
    # "Armas de disparo" are the bows and crossbows, the arrow weapons (Tabela 3.3, p. 56-57).
    flags = {
        "bow": ammo == "arrows",
        "firearm": damage_type == "ballistic",
        "long_bullet_firearm": damage_type == "ballistic" and ammo == "long_bullets",
        "after_aim": aims,
    }
    return frozenset({FAVORITE_WEAPON, "firing"} | {name for name, holds in flags.items() if holds})


def trail_grants_proficiency(
    trail: Trail | None, nex: int, conditions: frozenset[str], proficiency: str
) -> bool:
    """Whether the trail (or a class power folded into it) makes the agent proficient with a
    weapon of ``proficiency`` that meets ``conditions``: Mira de Elite, rulebook p. 30.

    ``trail_grants_proficiency(sniper, 10, assault_rifle_conditions, "tactical_weapons")``
    """
    if trail is None:
        return False
    return any(
        effect.params.get("with") == proficiency
        and (effect.condition is None or effect.condition in conditions)
        for effect in trail.effects_at(nex)
        if effect.kind == "proficiency"
    )


def is_passive(effect: TrailEffect, conditions: frozenset[str]) -> bool:
    """Whether ``effect`` is folded into the agent's numbers when it is built.

    ``is_passive(lethal_technique, frozenset({"melee"})) is True``
    """
    return (
        effect.kind in PASSIVE_KINDS
        and effect.cost == 0
        and effect.action == "passive"
        and (effect.condition is None or effect.condition in conditions)
    )


def apply_trail(
    agent: Being,
    trail: Trail | None,
    nex: int,
    attributes: Mapping[str, int],
    conditions: frozenset[str],
) -> Being:
    """``agent`` with its trail's passive effects at ``nex`` and the rest kept for combat.

    ``apply_trail(agent, annihilator, 99, attributes, frozenset({"melee", ...})).attacks``
    """
    if trail is None:
        return agent
    effects = trail.effects_at(nex)
    passive = [effect for effect in effects if is_passive(effect, conditions)]
    later = [effect for effect in effects if effect not in passive]
    powers = replace(
        agent.powers,
        special_attack=_multiplied(
            agent.powers.special_attack, _of(passive, "special_attack_multiplier")
        ),
        ritual_dc=agent.powers.ritual_dc + _total(passive, "ritual_dc_bonus", attributes),
        rituals=_stronger_rituals(agent, _total(passive, "ritual_damage_bonus", attributes)),
        ritual_effort_bonus=_total(passive, "effort_limit_bonus", attributes),
        trail_effects=tuple(e for e in later if e.condition not in WEAPON_CONDITIONS - conditions),
        trail_rituals=trail.rituals,
        trail_conditions=conditions,
    )
    saves = _total(passive, "save_bonus", attributes)
    hit_points = sum(
        e.number("value") * (nex // e.number("per_nex")) for e in _of(passive, "hit_points_bonus")
    )
    return replace(
        agent,
        defense=agent.defense + _total(passive, "defense_bonus", attributes),
        max_hit_points=agent.max_hit_points + hit_points,
        max_sanity=agent.max_sanity + _total(passive, "sanity_bonus", attributes),
        attacks=tuple(_trail_attack(attack, passive, attributes) for attack in agent.attacks),
        initiative=_raised(agent.initiative, _total(passive, "initiative_bonus", attributes)),
        defenses=with_resistances(agent.defenses, _of(passive, "damage_resistance"), attributes),
        powers=powers,
        fortitude=_raised(agent.fortitude, saves),
        reflexes=_raised(agent.reflexes, saves),
        will=_raised(agent.will, saves),
    )


def _raised(check: CheckBonus, bonus: int) -> CheckBonus:
    return replace(check, bonus=check.bonus + bonus)


def _stronger_rituals(agent: Being, bonus: int) -> tuple[DamageRitual, ...]:
    # Ritual Potente: the bonus lands once per roll, after the "times" multiplier (p. 34).
    return tuple(replace(ritual, bonus=ritual.bonus + bonus) for ritual in agent.powers.rituals)


def effect_amount(effect: TrailEffect, attributes: Mapping[str, int]) -> int:
    """The effect's ``value``, or the named attribute's value when it has ``attribute``.

    >>> effect_amount(TrailEffect("damage_bonus", 10, {"attribute": "intellect"}), {"intellect": 3})
    3
    """
    attribute = effect.params.get("attribute")
    return attributes[str(attribute)] if attribute else effect.number("value")


def _of(effects: Iterable[TrailEffect], kind: str) -> list[TrailEffect]:
    return [effect for effect in effects if effect.kind == kind]


def _total(effects: Iterable[TrailEffect], kind: str, attributes: Mapping[str, int]) -> int:
    return sum(effect_amount(effect, attributes) for effect in _of(effects, kind))


def _multiplied(
    steps: tuple[AttackBoost, ...], multipliers: Iterable[TrailEffect]
) -> tuple[AttackBoost, ...]:
    factor = prod(effect.number("value") for effect in multipliers)
    return tuple(replace(step, bonus=step.bonus * factor) for step in steps)


def _trail_attack(
    attack: Attack, passive: list[TrailEffect], attributes: Mapping[str, int]
) -> Attack:
    weapon_damage, *extra = attack.damage
    dice = sum(
        e.number("dice") for e in _of(passive, "extra_damage_dice") if e.params.get("weapon_die")
    )
    weapon_damage = replace(
        weapon_damage,
        dice=weapon_damage.dice + dice,
        bonus=weapon_damage.bonus + _total(passive, "damage_bonus", attributes),
    )
    return replace(
        attack,
        damage=(weapon_damage, *extra),
        threat_range=attack.threat_range - _total(passive, "threat_range_bonus", attributes),
        multiplier=attack.multiplier + _total(passive, "multiplier_bonus", attributes),
        max_on_critical=attack.max_on_critical or bool(_of(passive, "max_damage_on_critical")),
    )


def with_resistances(
    defenses: DamageDefenses,
    effects: list[TrailEffect],
    attributes: Mapping[str, int],
    sign: int = 1,
) -> DamageDefenses:
    """``defenses`` plus (``sign`` 1) or minus (-1) the RD of damage_resistance effects.

    ``with_resistances(DamageDefenses(), [unbreakable_rd], {}).resistances["fear"] == 5``
    """
    resistances = dict(defenses.resistances)
    for effect in effects:
        types = effect.params.get("types", "all")
        amount = sign * effect_amount(effect, attributes)
        for kind in ALL_DAMAGE_TYPES if types == "all" else types:
            resistances[kind] = resistances.get(kind, 0) + amount
    return replace(defenses, resistances=resistances)
