from dataclasses import replace
from random import Random

from ordem_tpk.dataset.perturbation import perturb_catalog, perturb_threat
from ordem_tpk.dataset.settings import StatPerturbation
from ordem_tpk.rules.being import Attack, CheckBonus
from ordem_tpk.rules.damage import DamageComponent
from tests.tiny_catalog import ZOMBIE, tiny_catalog

ALWAYS = StatPerturbation(
    probability=1.0,
    hit_points_factor=(0.6, 1.6),
    defense_shift=3,
    attack_bonus_shift=3,
    damage_factor=(0.7, 1.5),
    attack_count_shift=1,
)


def test_without_perturbation_the_catalog_and_random_sequence_stay() -> None:
    rng = Random(4)
    catalog = tiny_catalog()
    assert perturb_catalog(rng, catalog, ("zombie",), None) is catalog
    assert rng.random() == Random(4).random()


def test_probability_zero_keeps_the_catalog() -> None:
    catalog = tiny_catalog()
    never = replace(ALWAYS, probability=0.0)
    assert perturb_catalog(Random(1), catalog, ("zombie",), never) is catalog


def test_only_the_encounter_threats_are_varied() -> None:
    catalog = tiny_catalog()
    varied = perturb_catalog(Random(2), catalog, ("zombie", "zombie"), ALWAYS)
    assert varied.threats["caiman"] == catalog.threats["caiman"]
    assert varied.threats["zombie"] != catalog.threats["zombie"]
    assert catalog.threats["zombie"] == ZOMBIE


def test_varied_stats_stay_within_their_ranges() -> None:
    (claws,) = ZOMBIE.attacks
    for seed in range(200):
        varied = perturb_threat(Random(seed), ZOMBIE, ALWAYS)
        (attack,) = varied.attacks
        assert 24 <= varied.hit_points <= 64
        assert abs(varied.defense - ZOMBIE.defense) <= 3
        assert abs(attack.check.bonus - claws.check.bonus) <= 3
        assert 1 <= attack.count <= 2
        assert varied.challenge_value == ZOMBIE.challenge_value


def test_varied_stats_never_fall_below_sane_minimums() -> None:
    feeble_attack = Attack("poke", 1, CheckBonus(1, 0), (DamageComponent(1, 4, 0, "impact"),))
    feeble = replace(ZOMBIE, hit_points=1, defense=0, attacks=(feeble_attack,))
    for seed in range(100):
        varied = perturb_threat(Random(seed), feeble, ALWAYS)
        (attack,) = varied.attacks
        assert varied.hit_points >= 1
        assert varied.defense >= 0
        assert attack.check.bonus >= 0
        assert attack.count >= 1
        assert attack.damage[0].dice >= 1
