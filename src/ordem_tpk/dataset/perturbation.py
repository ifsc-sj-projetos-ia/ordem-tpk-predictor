"""Domain randomization: random but sane variations of threat stat blocks (docs/adr/0009).

Only the training set uses it. The model then sees stat blocks the book never printed with
the same VD, and has to learn the outcome from HP, Defense, attack and damage rather than
from the VD label. Every draw comes from the injected ``random.Random``.
"""

from dataclasses import replace
from random import Random

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.settings import StatPerturbation
from ordem_tpk.rules.being import Attack, CheckBonus
from ordem_tpk.rules.threats import ThreatSpec


def perturb_catalog(
    rng: Random,
    catalog: Catalog,
    threat_ids: tuple[str, ...],
    perturbation: StatPerturbation | None,
) -> Catalog:
    """``catalog`` with these threats' stat blocks varied, with the configured probability.

    Copies of one threat share the varied block. Without ``perturbation`` nothing is drawn,
    so a run without it keeps the exact random sequence of earlier datasets.
    ``perturb_catalog(rng, catalog, ("zombie",), settings.perturbation).threats["zombie"]``
    """
    if perturbation is None or rng.random() >= perturbation.probability:
        return catalog
    varied = {
        threat_id: perturb_threat(rng, catalog.threats[threat_id], perturbation)
        for threat_id in sorted(set(threat_ids))
    }
    return replace(catalog, threats={**catalog.threats, **varied})


def perturb_threat(rng: Random, spec: ThreatSpec, perturbation: StatPerturbation) -> ThreatSpec:
    """One varied stat block: HP, Defense, attack bonus, damage and attacks per action.

    Never below 1 HP, Defense 0, attack bonus 0, one attack and one damage die.
    ``perturb_threat(Random(1), zombie, settings.perturbation).hit_points``
    """
    hit_points = round(spec.hit_points * rng.uniform(*perturbation.hit_points_factor))
    defense = spec.defense + _shift(rng, perturbation.defense_shift)
    bonus_shift = _shift(rng, perturbation.attack_bonus_shift)
    count_shift = _shift(rng, perturbation.attack_count_shift)
    factor = rng.uniform(*perturbation.damage_factor)
    attacks = tuple(
        _perturb_attack(attack, bonus_shift, count_shift, factor) for attack in spec.attacks
    )
    return replace(spec, hit_points=max(1, hit_points), defense=max(0, defense), attacks=attacks)


def _shift(rng: Random, limit: int) -> int:
    return rng.randint(-limit, limit)


def _perturb_attack(attack: Attack, bonus_shift: int, count_shift: int, factor: float) -> Attack:
    # shortcut: a single die cannot scale, so a 1-die attack scales through its flat bonus only.
    damage = tuple(
        replace(
            component,
            dice=max(1, round(component.dice * factor)),
            bonus=round(component.bonus * factor),
        )
        for component in attack.damage
    )
    check = CheckBonus(attack.check.dice, max(0, attack.check.bonus + bonus_shift))
    return replace(attack, count=max(1, attack.count + count_shift), check=check, damage=damage)
