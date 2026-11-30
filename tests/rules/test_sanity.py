"""SAN in combat: mental damage, Presença Perturbadora, going insane and ritual SAN costs."""

from dataclasses import replace
from random import Random

from ordem_tpk.rules.being import Being, CheckBonus, DisturbingPresence, Status
from ordem_tpk.rules.sanity import (
    advance_insanity,
    is_going_insane,
    lose_sanity,
    pay_ritual_sanity,
    resolve_disturbing_presence,
    skill_check,
    take_mental_damage,
)
from ordem_tpk.rules.threats import spawn_threat
from tests.project_trails import CARE, KERBEROS_LIKE, dummy, trail_agent

SURE = CheckBonus(1, 100)
HOPELESS = CheckBonus(1, -100)


def agent(nex: int = 5, trail_id: str | None = None, class_name: str = "combatant") -> Being:
    return trail_agent(class_name, trail_id, nex, "machete")


def creature(dc: int, dice: int, immune: int | None = None, value: int = 40) -> Being:
    presence = DisturbingPresence(dc, dice, 1, immune, value)
    return spawn_threat(replace(KERBEROS_LIKE, disturbing_presence=presence))


def test_agents_start_at_full_san_and_threats_have_none() -> None:
    combatant = agent(nex=10)
    assert combatant.sanity == combatant.max_sanity == 12 + 3  # rulebook p. 25
    assert dummy().max_sanity == 0


def test_san_floors_at_zero_and_ignores_beings_without_it() -> None:
    combatant, threat = agent(), dummy()
    lose_sanity(combatant, 100)
    lose_sanity(threat, 5)
    assert (combatant.sanity, threat.sanity) == (0, 0)
    assert is_going_insane(combatant) and not is_going_insane(threat)


def test_mental_resistance_comes_off_mental_damage() -> None:
    unshakable = agent(65, "intuitive", "occultist")
    take_mental_damage(unshakable, 12)
    assert unshakable.sanity == unshakable.max_sanity - 2  # RD 10 (Inabalável, p. 35)


def test_three_turns_going_insane_make_the_agent_insane() -> None:
    combatant = agent()
    advance_insanity(combatant, CARE.sanity)
    assert combatant.care.insane_turns == 0  # still sane
    combatant.sanity = 0
    for _ in range(CARE.sanity.turns_to_insane - 1):
        advance_insanity(combatant, CARE.sanity)
    assert combatant.is_active and combatant.care.insane_turns == 2
    advance_insanity(combatant, CARE.sanity)
    assert combatant.status is Status.INSANE and not combatant.is_active


def test_presence_takes_the_full_damage_on_a_failed_will_save() -> None:
    combatant = agent()
    combatant.will = HOPELESS
    resolve_disturbing_presence(Random(1), [combatant], [creature(15, 3)], CARE.sanity.presence)
    assert combatant.sanity == combatant.max_sanity - 3


def test_presence_halves_on_a_passed_save_and_inabalavel_takes_nothing() -> None:
    combatant, unshakable = agent(), agent(65, "intuitive", "occultist")
    combatant.will = unshakable.will = SURE
    resolve_disturbing_presence(
        Random(1), [combatant, unshakable], [creature(15, 5)], CARE.sanity.presence
    )
    assert combatant.sanity == combatant.max_sanity - 2
    assert unshakable.sanity == unshakable.max_sanity


def test_sound_mind_adds_to_the_presence_save() -> None:
    plain, sound = agent(10, None, "occultist"), agent(10, "intuitive", "occultist")
    plain.will = sound.will = CheckBonus(1, -16)  # 1d20-16 never reaches 15; +5 sometimes does
    passes = {"plain": 0, "sound": 0}
    for seed in range(200):
        for name, being in (("plain", plain), ("sound", sound)):
            being.sanity = being.max_sanity
            resolve_disturbing_presence(
                Random(seed), [being], [creature(5, 4)], CARE.sanity.presence
            )
            passes[name] += being.sanity == being.max_sanity - 2
    assert passes["plain"] == 0 < passes["sound"]


def test_high_nex_agents_are_immune_and_nobody_pays_without_creatures() -> None:
    veteran, rookie = agent(40), agent(5)
    resolve_disturbing_presence(
        Random(1), [veteran], [creature(99, 9, immune=30)], CARE.sanity.presence
    )
    resolve_disturbing_presence(Random(1), [rookie], [dummy()], CARE.sanity.presence)
    assert veteran.sanity == veteran.max_sanity and rookie.sanity == rookie.max_sanity


def test_several_creatures_use_the_strongest_presence_plus_a_die_each() -> None:
    rookie = agent(5)
    rookie.will = HOPELESS
    weak, strong = creature(99, 1, value=20), creature(15, 4, value=80)
    resolve_disturbing_presence(Random(3), [rookie], [weak, strong, weak], CARE.sanity.presence)
    lost = rookie.max_sanity - rookie.sanity
    assert 4 + 2 <= lost <= 4 + 12  # the strongest's 4d1, plus 1d6 per other creature


def test_a_passed_casting_test_costs_no_san() -> None:
    occultist = agent(10, None, "occultist")
    occultist.skills = {"occultism": SURE}
    pay_ritual_sanity(Random(1), occultist, 3, CARE.sanity.ritual)
    assert occultist.sanity == occultist.max_sanity


def test_a_failed_casting_test_costs_the_pe_in_san_and_badly_one_max_san() -> None:
    outcomes = set()
    for seed in range(60):
        occultist = agent(10, None, "occultist")
        occultist.skills = {"occultism": CheckBonus(1, 2)}  # 3-22 never reaches DC 20 + 3
        pay_ritual_sanity(Random(seed), occultist, 3, CARE.sanity.ritual)
        outcomes.add((occultist.max_sanity - occultist.sanity, 25 - occultist.max_sanity))
    assert outcomes == {(3, 0), (2, 1)}  # SAN 22 of 25, or of 24 after failing by 5+


def test_max_san_never_drops_to_the_no_san_mark() -> None:
    occultist = agent(10, None, "occultist")
    occultist.skills = {"occultism": HOPELESS}
    for _ in range(40):
        pay_ritual_sanity(Random(1), occultist, 1, CARE.sanity.ritual)
    assert (occultist.max_sanity, occultist.sanity) == (1, 0)


def test_threats_pay_no_ritual_san_and_missing_skills_roll_untrained() -> None:
    threat = dummy()
    pay_ritual_sanity(Random(1), threat, 3, CARE.sanity.ritual)
    assert threat.sanity == 0
    assert skill_check(threat, "medicine") == CheckBonus(1, 0)
