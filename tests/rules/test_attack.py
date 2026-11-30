from dataclasses import replace

import pytest

from ordem_tpk.rules.attack import (
    best_attack,
    critical_probability,
    expected_damage,
    hit_probability,
    resolve_attack,
)
from ordem_tpk.rules.being import Attack, Being, CheckBonus, Side, Status
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from tests.fakes import ScriptedRandom

ZOMBIE_CLAWS = Attack("claws", 2, CheckBonus(2, 5), (DamageComponent(1, 6, 5, "slashing"),))
BITE = Attack("bite", 1, CheckBonus(2, 5), (DamageComponent(2, 10, 5, "piercing"),))


def make_target(defense: int = 17, max_hit_points: int = 100, side: Side = Side.THREATS) -> Being:
    save = CheckBonus(5, 20)
    return Being(
        "target",
        side,
        defense,
        max_hit_points,
        (),
        CheckBonus(1, 0),
        save,
        reflexes=save,
        will=save,
    )


@pytest.mark.parametrize(
    ("check", "defense", "expected"),
    [
        (CheckBonus(1, 5), 17, 0.45),  # needs 12+ on 1d20
        (CheckBonus(2, 5), 17, 1 - (11 / 20) ** 2),  # needs 12+ on best of 2d20
        (CheckBonus(0, 0), 11, (10 / 20) ** 2),  # attribute 0: worst of 2d20
        (CheckBonus(1, 20), 10, 1.0),  # any face hits
        (CheckBonus(1, 0), 25, 0.0),  # no face hits
    ],
)
def test_hit_probability_matches_hand_calculation(
    check: CheckBonus, defense: int, expected: float
) -> None:
    assert hit_probability(check, defense) == pytest.approx(expected)


def test_critical_needs_threat_range_face() -> None:
    sword = Attack("sword", 1, CheckBonus(1, 0), (), threat_range=19)
    assert critical_probability(sword, 10) == pytest.approx(0.10)


def test_critical_also_needs_to_hit() -> None:
    # Threat range 18, but only a 20 reaches Defense 25 with +5.
    pistol = Attack("pistol", 1, CheckBonus(1, 5), (), threat_range=18)
    assert critical_probability(pistol, 25) == pytest.approx(0.05)


def test_expected_damage_counts_hits_criticals_and_attacks() -> None:
    # Per claw vs Defense 17: hit 0.6975 * 8.5 avg + crit 0.0975 * 3.5 extra die. Two claws.
    p_hit = 1 - (11 / 20) ** 2
    p_crit = 1 - (19 / 20) ** 2
    expected = 2 * (p_hit * 8.5 + p_crit * 3.5)
    assert expected_damage(ZOMBIE_CLAWS, 17, DamageDefenses()) == pytest.approx(expected)


def test_expected_damage_respects_resistance() -> None:
    resisted = expected_damage(ZOMBIE_CLAWS, 17, DamageDefenses(resistances={"slashing": 20}))
    plain = expected_damage(ZOMBIE_CLAWS, 17, DamageDefenses())
    assert resisted < plain


def test_best_attack_picks_highest_expected_damage() -> None:
    attacker = replace(make_target(), attacks=(ZOMBIE_CLAWS, BITE))
    assert best_attack(attacker, make_target(defense=25)) is BITE


def test_best_attack_rejects_being_without_attacks() -> None:
    with pytest.raises(ValueError, match="no attack options"):
        best_attack(make_target(), make_target())


def test_resolve_attack_hits_misses_and_crits() -> None:
    # Claw 1: faces 14,3 -> 19 hits, damage die 4 -> 9. Claw 2: faces 20,1 -> crit, dice 2,6 -> 13.
    target = make_target()
    resolve_attack(ScriptedRandom([14, 3, 4, 20, 1, 2, 6]), ZOMBIE_CLAWS, target)
    assert target.hit_points == 100 - 9 - 13


def test_resolve_attack_skips_damage_on_miss() -> None:
    target = make_target()
    resolve_attack(ScriptedRandom([5, 6, 2, 11]), ZOMBIE_CLAWS, target)
    assert target.hit_points == 100


def test_resolve_attack_stops_once_target_is_down() -> None:
    target = make_target(max_hit_points=5)
    script = ScriptedRandom([15, 15, 6])
    resolve_attack(script, ZOMBIE_CLAWS, target)
    assert (target.status, script.remaining) == (Status.DEAD, 0)


GUN = DamageComponent(1, 10, 0, "ballistic")
EXPLOSIVE = DamageComponent(2, 6, 0, "ballistic", multiplies=False)


def test_expected_damage_does_not_multiply_extra_dice() -> None:
    plain = Attack("rifle", 1, CheckBonus(1, 0), (GUN,))
    loaded = Attack("rifle", 1, CheckBonus(1, 0), (GUN, EXPLOSIVE))
    # Defense 1 always hits: the extra 2d6 adds its 7 average and nothing on criticals.
    gained = expected_damage(loaded, 1, DamageDefenses()) - expected_damage(
        plain, 1, DamageDefenses()
    )
    assert gained == pytest.approx(7.0)


def test_resolve_attack_applies_resistance_once_per_type() -> None:
    target = replace(make_target(), defenses=DamageDefenses(resistances={"ballistic": 5}))
    # Face 15 + 5 hits Defense 17; damage 6 + 3 + 4 = 13, minus resistance 5 once.
    rifle = Attack("rifle", 1, CheckBonus(1, 5), (GUN, EXPLOSIVE))
    resolve_attack(ScriptedRandom([15, 6, 3, 4]), rifle, target)
    assert target.hit_points == 100 - 8


def test_resolve_attack_counts_its_hits() -> None:
    assert resolve_attack(ScriptedRandom([14, 3, 4, 5, 6]), ZOMBIE_CLAWS, make_target()) == 1


def test_max_on_critical_deals_maximum_dice() -> None:
    # Face 20 crits: 1d10 x2 at maximum = 20, the explosive 2d6 at maximum = 12, no rolls.
    rifle = Attack("rifle", 1, CheckBonus(1, 5), (GUN, EXPLOSIVE), max_on_critical=True)
    target = make_target()
    script = ScriptedRandom([20])
    resolve_attack(script, rifle, target)
    assert (target.hit_points, script.remaining) == (100 - 32, 0)


def test_max_on_critical_raises_expected_damage() -> None:
    rifle = Attack("rifle", 1, CheckBonus(1, 5), (GUN,), threat_range=19)
    maximal = replace(rifle, max_on_critical=True)
    # The critical's dice go from 2 x 5.5 to 2 x 10: +9 per critical, crit chance 0.1.
    plain_damage = expected_damage(rifle, 10, DamageDefenses())
    assert expected_damage(maximal, 10, DamageDefenses()) - plain_damage == pytest.approx(0.9)


def test_ignore_resistance_lowers_every_resistance_for_the_attack() -> None:
    defenses = DamageDefenses(resistances={"ballistic": 5})
    target = replace(make_target(), defenses=defenses)
    rifle = Attack("rifle", 1, CheckBonus(1, 5), (GUN,), ignore_resistance=3)
    resolve_attack(ScriptedRandom([15, 6]), rifle, target)
    assert target.hit_points == 100 - 4
    assert expected_damage(rifle, 1, defenses) == pytest.approx(5.5 - 2 + 0.05 * 5.5)


def test_aimed_shot_ignores_the_immunity_corpo_fechado_names() -> None:
    # Corpo Fechado (rulebook p. 211): a shot after Mirar ignores the ballistic immunity.
    defenses = DamageDefenses(
        immunities=frozenset({"ballistic"}), aimed_ignores=frozenset({"ballistic"})
    )
    rifle = Attack("rifle", 1, CheckBonus(1, 50), (DamageComponent(1, 1, 9, "ballistic"),))
    assert expected_damage(rifle, 17, defenses) < 0.1  # only the critical-extra estimate
    aimed = replace(rifle, aimed=True)
    assert expected_damage(aimed, 17, defenses) == pytest.approx(10 + 0.05)
    target = replace(make_target(), defenses=defenses)
    resolve_attack(ScriptedRandom([10, 1]), rifle, target)
    resolve_attack(ScriptedRandom([10, 1]), aimed, target)
    assert target.hit_points == 100 - 10
