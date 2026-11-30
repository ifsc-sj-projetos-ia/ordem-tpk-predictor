"""Passive trail effects land in the built agent; the rest waits for the turn logic."""

import pytest

from ordem_tpk.rules.agents import AgentBuild, ClassRules, WeaponSpec, rulebook_agent
from ordem_tpk.rules.being import Being
from ordem_tpk.rules.powers import AttackBoost, ClassPowers
from ordem_tpk.rules.trail_build import agent_conditions, trail_grants_proficiency
from ordem_tpk.rules.trails import Trail
from tests.project_trails import trail

NEX_LEVELS = (5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 65, 70, 75, 80, 85, 90, 95, 99)
STEPS = (AttackBoost(5, 2, 5), AttackBoost(85, 5, 20))
COMBATANT = ClassRules(
    "combatant",
    20,
    4,
    frozenset({"simple_weapons", "tactical_weapons"}),
    ClassPowers(special_attack=STEPS),
)
SPECIALIST = ClassRules("specialist", 16, 3, frozenset({"simple_weapons"}))
OCCULTIST = ClassRules(
    "occultist", 12, 2, frozenset({"tactical_weapons"}), ClassPowers(ritual_dc_base=10)
)
SWORD = WeaponSpec("sword", 1, 8, 19, 2, "melee", "slashing", "tactical_weapons", 1)
HUNTING_RIFLE = WeaponSpec(
    "hunting_rifle", 2, 8, 19, 3, "firing", "ballistic", "simple_weapons", 1, 1, "long_bullets"
)
ASSAULT_RIFLE = WeaponSpec(
    "assault_rifle", 2, 10, 19, 3, "firing", "ballistic", "tactical_weapons", 2, 1, "long_bullets"
)
ATTRIBUTES = {"agility": 3, "strength": 3, "intellect": 2, "presence": 4, "vigor": 2}


def agent(
    class_rules: ClassRules,
    chosen: Trail | None,
    nex: int = 99,
    weapon: WeaponSpec = SWORD,
    grades: dict[str, int] | None = None,
) -> Being:
    build = AgentBuild(
        "agent", class_rules, nex, ATTRIBUTES, weapon, None, grades or {}, trail=chosen
    )
    return rulebook_agent(build, NEX_LEVELS)


def kinds(being: Being) -> list[str]:
    return [effect.kind for effect in being.powers.trail_effects]


def test_no_trail_leaves_the_agent_alone() -> None:
    assert agent(COMBATANT, None) == agent(COMBATANT, None)
    assert agent(COMBATANT, None).powers.trail_effects == ()


def test_killing_machine_widens_and_adds_a_weapon_die() -> None:
    plain, trained = agent(COMBATANT, None), agent(COMBATANT, trail("combatant", "annihilator"))
    weapon_damage = trained.attacks[0].damage[0]
    assert (trained.attacks[0].threat_range, weapon_damage.dice) == (17, 2)
    assert plain.attacks[0].threat_range == 19
    assert {"multiplier_bonus", "ignore_resistance", "extra_attack"} <= set(kinds(trained))


def test_annihilator_before_nex_99_keeps_the_weapon() -> None:
    trained = agent(COMBATANT, trail("combatant", "annihilator"), nex=65)
    assert trained.attacks[0].threat_range == 19


def test_maximum_power_doubles_special_attack_only_in_melee() -> None:
    warrior = trail("combatant", "warrior")
    melee = agent(COMBATANT, warrior)
    assert [step.bonus for step in melee.powers.special_attack] == [10, 40]
    assert melee.attacks[0].threat_range == 17  # Técnica Letal
    ranged = agent(COMBATANT, warrior, weapon=HUNTING_RIFLE)
    assert [step.bonus for step in ranged.powers.special_attack] == [5, 20]
    assert ranged.attacks[0].threat_range == 19


def test_sniper_adds_intellect_and_maximizes_criticals() -> None:
    sniper = agent(SPECIALIST, trail("specialist", "sniper"), weapon=HUNTING_RIFLE)
    attack = sniper.attacks[0]
    assert (attack.damage[0].bonus, attack.max_on_critical) == (2, True)
    assert "threat_range_bonus" not in kinds(sniper)  # aiming needs trained Pontaria
    aiming = agent(
        SPECIALIST, trail("specialist", "sniper"), weapon=HUNTING_RIFLE, grades={"ranged": 5}
    )
    assert "threat_range_bonus" in kinds(aiming)


def test_elite_aim_grants_long_bullet_tactical_rifles() -> None:
    with pytest.raises(ValueError, match="lacks proficiency"):
        agent(SPECIALIST, None, weapon=ASSAULT_RIFLE)
    assert agent(SPECIALIST, trail("specialist", "sniper"), weapon=ASSAULT_RIFLE).attacks
    assert not trail_grants_proficiency(
        None, 99, frozenset({"long_bullet_firearm"}), "tactical_weapons"
    )


def test_thick_skin_adds_hit_points_and_keeps_runtime_effects() -> None:
    plain, tough = agent(COMBATANT, None), agent(COMBATANT, trail("combatant", "shock_trooper"))
    assert tough.max_hit_points - plain.max_hit_points == 19  # +1 per 5% NEX
    assert {"damage_resistance", "defense_bonus", "halve_damage"} <= set(kinds(tough))


def test_intuitive_resists_paranormal_damage_and_raises_the_ritual_limit() -> None:
    intuitive = agent(OCCULTIST, trail("occultist", "intuitive"), nex=65)
    resistances = intuitive.defenses.resistances
    assert (resistances["mental"], resistances["fear"], resistances.get("slashing")) == (
        10,
        10,
        None,
    )
    assert intuitive.powers.ritual_effort_bonus == 4  # Presence


def test_efficient_rituals_raise_the_dc_and_initiative_rises_for_operators() -> None:
    graduate = agent(OCCULTIST, trail("occultist", "graduate"), nex=65)
    assert graduate.powers.ritual_dc - agent(OCCULTIST, None, nex=65).powers.ritual_dc == 5
    operator = agent(COMBATANT, trail("combatant", "special_operations"), nex=10)
    assert operator.initiative.bonus == 5


def test_unbreakable_resistance_covers_every_type_once_hurt() -> None:
    tough = agent(COMBATANT, trail("combatant", "shock_trooper"))
    resistance = [e for e in tough.powers.trail_effects if e.condition == "hurt"]
    assert [e.params.get("types") for e in resistance if e.kind == "damage_resistance"] == ["all"]


def test_a_bow_aims_but_is_no_firearm() -> None:
    assert agent_conditions("firing", "piercing", "arrows", aims=True) == {
        "favorite_weapon",
        "firing",
        "bow",
        "after_aim",
    }


def test_trail_rituals_ride_on_the_powers() -> None:
    blade = agent(OCCULTIST, trail("occultist", "paranormal_blade"), nex=10)
    assert [ritual.circle for ritual in blade.powers.trail_rituals] == [1, 2, 4]
