"""Cursed weapons, protections and accessories on an agent (rulebook p. 144-147)."""

from dataclasses import replace
from random import Random

from ordem_tpk.rules.agents import effective_trail, modified_item_categories, weapon_attack
from ordem_tpk.rules.curses import (
    AccessoryCurse,
    cursed_attributes,
    curses_clash,
    item_category,
    with_accessory,
)
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.effort_budget import TurnContext, boost_attack, play_plan, start_turn
from ordem_tpk.rules.tactics import TurnPlan
from ordem_tpk.rules.threats import spawn_threat
from tests.project_trails import CATALOG, KERBEROS_LIKE, dummy, trail_agent
from tests.rules.test_agents import make_build

CURSE = CATALOG.weapon_modifications
ACCESSORY = CATALOG.accessory_curses
EXPERT_MELEE = {"melee": 15}


def test_the_first_curse_costs_two_categories_and_each_further_one() -> None:
    katana = CATALOG.weapons["katana"]
    assert modified_item_categories(katana, [CURSE["energetic"]]) == (3,)
    assert modified_item_categories(katana, [CURSE["energetic"], CURSE["vibrant"]]) == (4,)
    plain = [CURSE["accurate"], CURSE["energetic"]]
    assert modified_item_categories(katana, plain) == (4,)
    assert item_category(1, []) == 1


def test_oppressing_elements_clash_on_one_item() -> None:
    oppresses = CATALOG.curse_rules.oppresses
    assert curses_clash(["energy", "death"], oppresses)
    assert not curses_clash(["energy", "blood", None], oppresses)


def test_predatory_doubles_the_threat_range_before_widening_it() -> None:
    rifle = CATALOG.weapons["hunting_rifle"]
    alone = make_build(weapon=rifle, weapon_modifications=(CURSE["predatory"],))
    assert weapon_attack(alone).threat_range == 17  # the book's own example, p. 146
    both = make_build(weapon=rifle, weapon_modifications=(CURSE["predatory"], CURSE["dangerous"]))
    assert weapon_attack(both).threat_range == 15


def test_lancinating_adds_a_blood_die_that_multiplies() -> None:
    attack = weapon_attack(make_build(weapon_modifications=(CURSE["lancinating"],)))
    assert attack.damage[1] == DamageComponent(1, 8, 0, "blood", multiplies=True)


def test_kinetic_protection_resists_every_type() -> None:
    heavy = CATALOG.protections["heavy"]
    agent = trail_agent(
        "combatant",
        None,
        30,
        "katana",
        protection=heavy,
        protection_modifications=(CATALOG.protection_modifications["kinetic"],),
    )
    assert agent.defenses.resistances["fear"] == 5
    assert agent.defenses.resistances["slashing"] == 2 + 5


def test_vibrant_grants_ataque_extra_or_cheapens_it() -> None:
    mods = (CURSE["vibrant"],)
    katana = CATALOG.weapons["katana"]
    plain = make_build(class_rules=CATALOG.classes["combatant"], weapon=katana, nex=40)
    granted = effective_trail(make_build(weapon=katana, weapon_modifications=mods))
    assert granted is not None
    assert [e.cost for e in granted.effects_at(10) if e.kind == "extra_attack"] == [2]
    assert effective_trail(plain) is None
    operator = trail_agent(
        "combatant", "special_operations", 40, "katana", weapon_modifications=mods
    )
    costs = sorted(e.cost for e in operator.powers.trail_effects if e.kind == "extra_attack")
    assert costs == [1, 2]


def test_accessory_raises_attributes_and_flat_numbers() -> None:
    curses = (ACCESSORY["defense"], ACCESSORY["vitality"], ACCESSORY["might"])
    plain = trail_agent("occultist", None, 99, "dagger")
    cursed = trail_agent(
        "occultist",
        None,
        99,
        "dagger",
        accessory_curses=(*curses, ACCESSORY["additional_effort"], ACCESSORY["potency"]),
    )
    assert cursed.defense == plain.defense + 5
    assert cursed.max_hit_points == plain.max_hit_points + 15
    assert cursed.powers.max_effort_points == plain.powers.max_effort_points + 5
    assert cursed.powers.ritual_dc == plain.powers.ritual_dc + 1
    assert cursed.attacks[0].damage[0].bonus == plain.attacks[0].damage[0].bonus + 1
    assert cursed_attributes({"strength": 5}, [ACCESSORY["might"]]) == {"strength": 6}
    assert with_accessory(plain, ()) is plain
    assert cursed_attributes({}, [AccessoryCurse("x", "blood", attributes={"vigor": 1})]) == {
        "vigor": 1
    }


def test_energetic_lands_on_kerberos_and_ignores_its_resistance() -> None:
    # Def 46 stays out of reach even at +20 (5d20 tops at 40); Def 40 is the VD 300+ floor.
    agent = trail_agent(
        "specialist",
        None,
        99,
        "machete",
        grades=EXPERT_MELEE,
        weapon_modifications=(CURSE["energetic"],),
    )
    kerberos = spawn_threat(replace(KERBEROS_LIKE, defense=40))
    assert boost_attack(agent, agent.attacks[0], spawn_threat(KERBEROS_LIKE)) == agent.attacks[0]
    boosted = boost_attack(agent, agent.attacks[0], kerberos, pay=False)
    assert boosted.check.bonus == agent.attacks[0].check.bonus + 5
    assert {part.damage_type for part in boosted.damage} == {"energy"}
    assert agent.effort_points == agent.powers.max_effort_points
    boost_attack(agent, agent.attacks[0], kerberos)
    assert agent.effort_points == agent.powers.max_effort_points - 2


def test_vibrant_extra_attack_counts_what_energetic_would_buy() -> None:
    agent = trail_agent(
        "specialist",
        None,
        99,
        "machete",
        grades=EXPERT_MELEE,
        weapon_modifications=(CURSE["energetic"], CURSE["vibrant"]),
    )
    target = dummy(defense=38)
    order = [agent, target]
    start_turn(agent, order)
    play_plan(TurnContext(Random(5), agent, order), TurnPlan(agent.attacks[0]), target)
    # Energética on the attack (2), the extra attack (2) and Energética on it (2).
    assert agent.trail_state.spent == 6


def test_antielement_adds_dice_only_on_its_element() -> None:
    agent = trail_agent(
        "combatant",
        None,
        99,
        "katana",
        grades=EXPERT_MELEE,
        weapon_modifications=(CURSE["antielement_blood"],),
    )
    blood = spawn_threat(replace(KERBEROS_LIKE, defense=10, element="blood"))
    death = spawn_threat(replace(KERBEROS_LIKE, defense=10, element="death"))
    on_blood = boost_attack(agent, agent.attacks[0], blood, pay=False)
    assert on_blood.damage[-1] == DamageComponent(4, 8, 0, "slashing", multiplies=False)
    assert boost_attack(agent, agent.attacks[0], death, pay=False) == agent.attacks[0]
    assert not CURSE["antielement_blood"].sampled
