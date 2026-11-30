"""Class powers folded into an agent through the trail machinery (rulebook p. 25-26, 29-34)."""

from random import Random
from typing import Any

import pytest

from ordem_tpk.rules.being import Being
from ordem_tpk.rules.effort_budget import TurnContext, play_plan, start_turn
from ordem_tpk.rules.powers import DamageRitual
from ordem_tpk.rules.rituals import expected_ritual_damage
from ordem_tpk.rules.tactics import TurnPlan
from ordem_tpk.rules.trails import ClassPower
from tests.project_trails import CATALOG, dummy, trail_agent


def power(class_name: str, power_id: str) -> ClassPower:
    return next(p for p in CATALOG.class_powers[class_name] if p.power_id == power_id)


def agent(class_name: str, weapon: str, *ids: str, nex: int = 99, **build: Any) -> Being:
    powers = tuple(power(class_name, power_id) for power_id in ids)
    return trail_agent(class_name, None, nex, weapon, class_powers=powers, **build)


def test_heavy_blow_adds_a_weapon_die_only_in_melee() -> None:
    assert agent("combatant", "katana", "heavy_blow").attacks[0].damage[0].dice == 2
    assert agent("combatant", "pistol", "heavy_blow").attacks[0].damage[0].dice == 1


def test_sure_shot_adds_agility_with_bows_only() -> None:
    bow = agent("combatant", "compound_bow", "sure_shot").attacks[0].damage[0]
    gun = agent("combatant", "pistol", "sure_shot").attacks[0].damage[0]
    assert (bow.bonus, gun.bonus) == (3, 0)  # Agility 3 in the test attributes


def test_defensive_reflexes_raise_defense_and_every_save() -> None:
    plain, quick = agent("combatant", "katana"), agent("combatant", "katana", "defensive_reflexes")
    assert quick.defense == plain.defense + 2
    raised = [quick.fortitude.bonus, quick.reflexes.bonus, quick.will.bonus]
    assert raised == [plain.fortitude.bonus + 2, plain.reflexes.bonus + 2, plain.will.bonus + 2]


def test_war_tank_needs_the_heavy_protection_on() -> None:
    heavy = CATALOG.protections["heavy"]
    ids = ("heavy_protection", "war_tank")
    tank = agent("combatant", "katana", *ids, protection=heavy)
    plain = agent("combatant", "katana", "heavy_protection", protection=heavy)
    assert tank.defense == plain.defense + 2
    assert tank.defenses.resistances["slashing"] == plain.defenses.resistances["slashing"] + 2
    assert agent("combatant", "katana", *ids).defense == agent("combatant", "katana").defense


def test_heavy_weapons_and_tactical_proficiencies_come_from_powers() -> None:
    with pytest.raises(ValueError, match="lacks proficiency"):
        agent("combatant", "machine_gun")
    assert agent("combatant", "machine_gun", "heavy_weapons").attacks
    assert agent("specialist", "katana", "urban_ninja").attacks[0].damage[0].bonus == 5 + 2
    assert (
        agent("specialist", "assault_rifle", "advanced_ballistics").attacks[0].damage[0].bonus == 2
    )
    with pytest.raises(ValueError, match="lacks proficiency"):
        agent("specialist", "assault_rifle", "urban_ninja")


def test_potent_ritual_and_element_specialist_strengthen_rituals() -> None:
    plain = agent("occultist", "dagger")
    strong = agent("occultist", "dagger", "potent_ritual", "element_specialist")
    assert strong.powers.ritual_dc == plain.powers.ritual_dc + 2

    def burst(being: Being) -> DamageRitual:
        return next(
            r for r in being.powers.rituals if (r.ritual_id, r.form) == ("energy_burst", "basic")
        )

    assert burst(strong).bonus == 2  # Intellect 2, once after the x10
    target = dummy()
    gain = expected_ritual_damage(burst(strong), 0, target) - expected_ritual_damage(
        burst(plain), 0, target
    )
    assert gain == pytest.approx(2 / 2)  # the dummy always passes a DC 0 save: half


def test_hold_the_trigger_keeps_firing_at_rising_cost() -> None:
    gunner = agent("combatant", "pistol", "hold_the_trigger", grades={"ranged": 15})
    target = dummy()
    order = [gunner, target]
    start_turn(gunner, order)
    play_plan(TurnContext(Random(1), gunner, order), TurnPlan(gunner.attacks[0]), target)
    # 2 then 4 PE, each extra attack with its Ataque Especial, until the limit of 20 runs out.
    assert {"trigger_1", "trigger_2"} <= gunner.trail_state.used_this_round
    assert gunner.trail_state.spent <= gunner.powers.effort_limit


def test_prerequisites_gate_a_power() -> None:
    tank, tiro = power("combatant", "war_tank"), power("combatant", "sure_shot")
    assert not tank.allowed(99, {}, (), ())
    assert tank.allowed(99, {}, (), ("heavy_protection",))
    assert not tiro.allowed(99, {}, ("melee",), ())
    assert not power("combatant", "hold_the_trigger").allowed(55, {}, (), ())
    assert not power("combatant", "heavy_weapons").allowed(99, {"strength": 1}, (), ())
