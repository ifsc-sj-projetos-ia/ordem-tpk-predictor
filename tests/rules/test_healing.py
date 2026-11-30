"""Care actions: first aid, healing rituals, Paramédico, Acalmar, Equipe de Trauma, Reanimação."""

from random import Random

import pytest

from ordem_tpk.rules.being import Being, CheckBonus, Status
from ordem_tpk.rules.effort_budget import start_turn
from ordem_tpk.rules.healing import (
    CareOption,
    CareTurn,
    care_options,
    first_aid_check,
    heal_value,
    restore_hit_points,
)
from ordem_tpk.rules.scoring import best_option
from ordem_tpk.rules.tactics import expected_turn_damage
from tests.project_trails import CARE, dummy, trail_agent

SURE = CheckBonus(1, 100)
HOPELESS = CheckBonus(1, -100)


def fighter() -> Being:
    return trail_agent("combatant", None, 40, "katana", grades={"melee": 10})


def medic(nex: int = 10, **grades: int) -> Being:
    return trail_agent("specialist", "field_medic", nex, "machete", grades=grades)


def occultist(nex: int) -> Being:
    return trail_agent("occultist", None, nex, "machete")


def turn(being: Being, *party: Being, seed: int = 1) -> CareTurn:
    return CareTurn(Random(seed), being, [being, *party], dummy(), CARE)


def named(options: list[CareOption], name: str) -> list[CareOption]:
    return [option for option in options if option.name == name]


def down(being: Being, status: Status = Status.DYING) -> Being:
    being.hit_points, being.status = 0, status
    return being


def test_nothing_to_do_when_the_party_is_whole() -> None:
    assert care_options(turn(medic(), fighter())) == []
    insane = down(fighter(), Status.INSANE)
    assert care_options(turn(medic(), insane)) == []


def test_first_aid_is_worth_the_allys_next_turns_times_its_chance() -> None:
    ally, carer = down(fighter()), fighter()
    carer.skills = {"medicine": CheckBonus(1, 10)}  # untrained, no kit: 6-25 vs 20, 30%
    (option,) = named(care_options(turn(carer, ally)), "first_aid")
    worth = 3 * expected_turn_damage(ally, dummy())
    assert option.score == pytest.approx(0.30 * (1 + worth))


def test_untrained_first_aid_lacks_the_kit() -> None:
    untrained, trained = fighter(), medic(medicine=5)
    assert first_aid_check(untrained, CARE.first_aid).bonus == -5
    assert first_aid_check(trained, CARE.first_aid) == trained.skills["medicine"]


def test_successful_first_aid_stands_the_ally_up_at_1_hp() -> None:
    ally, carer = down(fighter()), fighter()
    carer.skills = {"medicine": SURE}
    named(care_options(turn(carer, ally)), "first_aid")[0].payload()
    assert (ally.status, ally.hit_points, ally.care.stabilized) == (Status.ACTIVE, 1, 1)


def test_failed_first_aid_still_raises_the_next_dc() -> None:
    ally, carer = down(fighter()), fighter()
    carer.skills = {"medicine": HOPELESS}
    named(care_options(turn(carer, ally)), "first_aid")[0].payload()
    assert (ally.status, ally.care.stabilized) == (Status.DYING, 1)


def test_only_a_trained_diplomat_calms_a_going_insane_ally() -> None:
    ally, untrained = fighter(), fighter()
    ally.sanity = 0
    assert named(care_options(turn(untrained, ally)), "calm") == []
    diplomat = trail_agent("specialist", None, 10, "machete", grades={"diplomacy": 5})
    diplomat.skills = {"diplomacy": SURE}
    (option,) = named(care_options(turn(diplomat, ally, fighter())), "calm")
    option.payload()
    assert (ally.sanity, ally.care.calmed) == (1, 1)


def test_a_failed_calm_leaves_the_ally_going_insane() -> None:
    ally = fighter()
    ally.sanity = 0
    diplomat = trail_agent("specialist", None, 10, "machete", grades={"diplomacy": 5})
    diplomat.skills = {"diplomacy": HOPELESS}
    named(care_options(turn(diplomat, ally)), "calm")[0].payload()
    assert (ally.sanity, ally.care.calmed) == (0, 1)


def test_heal_value_caps_at_missing_hp_and_wakes_the_dying() -> None:
    hurt, dying = fighter(), down(fighter())
    hurt.hit_points -= 5
    care = turn(medic(), hurt, dying)
    assert heal_value(care, hurt, 11.0) == 5
    awake = 2 * expected_turn_damage(dying, care.enemy)  # two turns before the third kills
    assert heal_value(care, dying, 11.0) == 11 + awake
    dying.dying_turns = 2
    assert heal_value(care, dying, 11.0) == 11


def test_healing_wakes_a_dying_agent_without_ending_dying() -> None:
    dying = down(fighter())
    restore_hit_points(dying, 500)
    assert (dying.hit_points, dying.status) == (dying.max_hit_points, Status.DYING)


def test_paramedic_offers_one_option_per_extra_die_it_can_buy() -> None:
    ally = fighter()
    ally.hit_points = 1
    options = named(care_options(turn(medic(65), ally)), "paramedic")
    # Self is whole; the ally gets 2d10, 3d10 (NEX 40) and 4d10 (NEX 65) at 2, 3, 4 PE.
    assert [(o.cost, o.score) for o in options] == [(2, 11.0), (3, 16.5), (4, 22.0)]


def test_paramedic_heals_and_rescue_lends_defense_until_the_next_turn() -> None:
    ally, carer = fighter(), medic(65)
    ally.hit_points, defense, own = 1, ally.defense, carer.defense
    best = best_option(named(care_options(turn(carer, ally)), "paramedic"))
    assert best is not None
    best.payload()
    assert ally.hit_points > 1 and carer.effort_points == carer.powers.max_effort_points - 4
    assert (ally.defense, carer.defense) == (defense + 5, own + 5)  # Resgate, p. 31
    start_turn(carer, [carer, ally, dummy()])
    assert (ally.defense, carer.defense) == (defense, own)


def test_healing_yourself_lends_no_defense() -> None:
    carer = medic(65)
    carer.hit_points = 1
    best = best_option(named(care_options(turn(carer)), "paramedic"))
    assert best is not None
    best.payload()
    assert carer.trail_state.lent_defense == []


def test_scarring_heals_an_ally_and_costs_pe_and_maybe_san() -> None:
    caster, ally = occultist(25), fighter()
    caster.skills = {"occultism": HOPELESS}
    ally.hit_points, full = 1, caster.max_sanity
    options = named(care_options(turn(caster, ally)), "scarring")
    assert [o.score for o in options] == [16.5, 27.5]  # 3d8+3, discente 5d8+5
    options[1].payload()
    assert ally.hit_points >= 1 + 10 and caster.effort_points == caster.powers.max_effort_points - 3
    assert (caster.sanity, caster.max_sanity) == (full - 3, full - 1)  # failed by 5+


def test_transfusion_only_pays_when_it_wakes_a_dying_ally() -> None:
    caster, hurt, dying = occultist(55), fighter(), down(fighter())
    hurt.hit_points -= 10
    caster.hit_points -= 1  # hurt too, but never its own transfusion target
    options = named(care_options(turn(caster, hurt, dying)), "vital_transfusion")
    assert len(options) == 2
    by_target = {round(o.score, 6) for o in options}
    assert 0.0 in by_target  # moving HP to a standing ally gains the party nothing
    assert max(by_target) > 0
    best = max(options, key=lambda option: option.score)
    caster_hp = caster.hit_points
    best.payload()
    assert dying.hit_points == caster_hp - caster.hit_points > 0


def test_rituals_the_pe_cannot_pay_are_not_offered() -> None:
    caster, ally = occultist(25), fighter()
    ally.hit_points = 1
    caster.effort_points = 0
    assert named(care_options(turn(caster, ally)), "scarring") == []


def test_trauma_team_ends_going_insane() -> None:
    carer, ally = medic(40), fighter()
    ally.sanity = 0
    (option,) = named(care_options(turn(carer, ally)), "remove_condition")
    option.payload()
    assert ally.sanity == 1 and carer.effort_points == carer.powers.max_effort_points - 2


def test_reanimation_brings_back_the_dead_once_per_scene() -> None:
    carer, dead, crushed = medic(99), down(fighter(), Status.DEAD), down(fighter(), Status.DEAD)
    crushed.care.massive_drop = True
    dead.dying_turns = 3
    (option,) = named(care_options(turn(carer, dead, crushed)), "revive")
    option.payload()
    assert (dead.status, dead.hit_points, dead.dying_turns) == (Status.ACTIVE, 1, 0)
    other = down(fighter(), Status.DEAD)
    assert named(care_options(turn(carer, other)), "revive") == []
