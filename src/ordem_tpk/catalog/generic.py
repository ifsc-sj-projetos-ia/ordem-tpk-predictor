"""Generic threats per VD, fitted from real stat blocks so the repo ships none (docs/adr/0004)."""

import itertools
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from ordem_tpk.catalog.documents import creatures_document, threat_document
from ordem_tpk.rules.attack import expected_damage
from ordem_tpk.rules.being import Attack, CheckBonus
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from ordem_tpk.rules.threats import ThreatSpec

# Every generic threat id starts with this, and no real threat id does.
GENERIC_ID_PREFIX = "generic_vd_"
# Stops at VD 140, the highest threat the sampler drew before docs/adr/0011: a tier above it
# would be pure extrapolation of the trends (docs/adr/0004).
GENERIC_TIERS = (10, 20, 40, 60, 80, 100, 120, 140)

# A level-1 agent with Agility 2 in light protection: 10 + 2 + 5 (rulebook p. 36, p. 62).
REFERENCE_DEFENSE = 17

PHYSICAL_DAMAGE_TYPES = ("ballistic", "slashing", "impact", "piercing")
GENERIC_DAMAGE_TYPE = "impact"
DAMAGE_DICE_SIDES = (4, 6, 8, 10, 12)
MAX_DAMAGE_DICE = 6
MAX_DAMAGE_BONUS = 30


@dataclass(frozen=True)
class Trend:
    """A straight line ``value = intercept + slope * VD``."""

    intercept: float
    slope: float

    def at(self, challenge_value: int) -> float:
        """The trend's value at a VD.

        >>> Trend(10.0, 0.5).at(20)
        20.0
        """
        return self.intercept + self.slope * challenge_value


def fit_trend(points: Sequence[tuple[float, float]]) -> Trend:
    """Ordinary least squares line through ``(VD, value)`` points.

    >>> fit_trend([(0, 1), (10, 6)])
    Trend(intercept=1.0, slope=0.5)
    """
    xs = [x for x, _ in points]
    if len(set(xs)) < 2:  # noqa: PLR2004 - a line needs two distinct x
        raise ValueError(f"need points at two or more distinct VDs to fit a trend, got {xs!r}")
    mean_x = sum(xs) / len(xs)
    mean_y = sum(y for _, y in points) / len(points)
    covariance = sum((x - mean_x) * (y - mean_y) for x, y in points)
    variance = sum((x - mean_x) ** 2 for x in xs)
    slope = covariance / variance
    return Trend(mean_y - slope * mean_x, slope)


def strongest_attack(spec: ThreatSpec) -> Attack:
    """The attack option with the highest expected damage at the reference Defense.

    ``strongest_attack(spec).check``
    """
    if not spec.attacks:
        raise ValueError(f"threat {spec.threat_id!r} has no attacks; expected at least one")
    return max(spec.attacks, key=_reference_damage)


def _reference_damage(attack: Attack) -> float:
    return expected_damage(attack, REFERENCE_DEFENSE, DamageDefenses())


def _physical_resistance(spec: ThreatSpec) -> float:
    resistances = spec.defenses.resistances
    return sum(resistances.get(kind, 0) for kind in PHYSICAL_DAMAGE_TYPES) / 4


# Each stat block trait the generic threats reproduce, read from one real threat. Test dice
# are attribute values (rulebook p. 9, p. 14); a printed -2O is parsed as attribute 0, the
# step just below 1 on the same scale, so it stays in the fit.
THREAT_TRAITS: Mapping[str, Callable[[ThreatSpec], float]] = {
    "defense": lambda spec: spec.defense,
    "hit_points": lambda spec: spec.hit_points,
    "initiative_dice": lambda spec: spec.initiative.dice,
    "initiative_bonus": lambda spec: spec.initiative.bonus,
    "fortitude_dice": lambda spec: spec.fortitude.dice,
    "fortitude_bonus": lambda spec: spec.fortitude.bonus,
    "reflexes_dice": lambda spec: spec.reflexes.dice,
    "reflexes_bonus": lambda spec: spec.reflexes.bonus,
    "will_dice": lambda spec: spec.will.dice,
    "will_bonus": lambda spec: spec.will.bonus,
    "attack_dice": lambda spec: strongest_attack(spec).check.dice,
    "attack_bonus": lambda spec: strongest_attack(spec).check.bonus,
    "attack_count": lambda spec: strongest_attack(spec).count,
    "damage_per_action": lambda spec: _reference_damage(strongest_attack(spec)),
    "physical_resistance": _physical_resistance,
}


def fit_trends(threats: Iterable[ThreatSpec]) -> dict[str, Trend]:
    """One VD trend per trait in ``THREAT_TRAITS``.

    ``fit_trends(catalog.sampleable_threats.values())["defense"].at(40)``
    """
    specs = list(threats)
    return {trait: fit_trend(_trait_points(specs, read)) for trait, read in THREAT_TRAITS.items()}


def _trait_points(
    specs: Sequence[ThreatSpec], read: Callable[[ThreatSpec], float]
) -> list[tuple[float, float]]:
    return [(spec.challenge_value, read(spec)) for spec in specs]


def fit_damage_attack(check: CheckBonus, count: int, target_damage: float) -> Attack:
    """A single-type melee attack whose expected damage per action is closest to the target.

    Near ties prefer dice and flat bonus of similar weight, like printed stat blocks.

    ``fit_damage_attack(CheckBonus(2, 5), 2, 12.0).damage[0]``
    """
    candidates = (
        Attack("strike", count, check, (DamageComponent(dice, sides, bonus, GENERIC_DAMAGE_TYPE),))
        for dice, sides, bonus in itertools.product(
            range(1, MAX_DAMAGE_DICE + 1), DAMAGE_DICE_SIDES, range(MAX_DAMAGE_BONUS + 1)
        )
    )
    return min(candidates, key=lambda attack: _damage_fit_key(attack, target_damage))


def _damage_fit_key(attack: Attack, target_damage: float) -> tuple[float, float, int]:
    (part,) = attack.damage
    # Errors within half a point tie, so the dice/bonus balance can decide between them.
    error = round(abs(_reference_damage(attack) - target_damage) * 2) / 2
    dice_average = part.average - part.bonus
    return error, abs(dice_average - part.bonus), part.dice


def _rounded(trend: Trend, challenge_value: int, floor: int) -> int:
    return max(round(trend.at(challenge_value)), floor)


def generic_threat(challenge_value: int, trends: Mapping[str, Trend]) -> ThreatSpec:
    """The generic threat of one VD tier, every number read off the fitted trends.

    ``generic_threat(40, fit_trends(real_threats)).threat_id == "generic_vd_40"``
    """
    check = CheckBonus(
        _rounded(trends["attack_dice"], challenge_value, 1),
        _rounded(trends["attack_bonus"], challenge_value, 0),
    )
    count = _rounded(trends["attack_count"], challenge_value, 1)
    damage = max(trends["damage_per_action"].at(challenge_value), 1.0)
    resistance = _rounded(trends["physical_resistance"], challenge_value, 0)
    # shortcut: no Presença Perturbadora, so generic encounters cost no SAN at the start and
    # underrate SAN loss (docs/adr/0009); fit a presence trend if the generic data needs it.
    return ThreatSpec(
        threat_id=f"{GENERIC_ID_PREFIX}{challenge_value}",
        challenge_value=challenge_value,
        defense=_rounded(trends["defense"], challenge_value, 1),
        hit_points=_rounded(trends["hit_points"], challenge_value, 1),
        initiative=_fitted_check(trends, "initiative", challenge_value),
        fortitude=_fitted_check(trends, "fortitude", challenge_value),
        attacks=(fit_damage_attack(check, count, damage),),
        defenses=DamageDefenses(
            resistances={kind: resistance for kind in PHYSICAL_DAMAGE_TYPES if resistance}
        ),
        reflexes=_fitted_check(trends, "reflexes", challenge_value),
        will=_fitted_check(trends, "will", challenge_value),
    )


def _fitted_check(trends: Mapping[str, Trend], skill: str, challenge_value: int) -> CheckBonus:
    return CheckBonus(
        _rounded(trends[f"{skill}_dice"], challenge_value, 1),
        _rounded(trends[f"{skill}_bonus"], challenge_value, 0),
    )


def derive_generic_threats(threats: Iterable[ThreatSpec]) -> tuple[ThreatSpec, ...]:
    """One generic threat per tier in ``GENERIC_TIERS``, fitted from real threats.

    ``derive_generic_threats(catalog.sampleable_threats.values())[0].threat_id == "generic_vd_10"``
    """
    trends = fit_trends(threats)
    return tuple(generic_threat(tier, trends) for tier in GENERIC_TIERS)


def generic_threats_document(specs: Iterable[ThreatSpec]) -> dict[str, Any]:
    """Generic threats in the creatures schema, ready for ``yaml.safe_dump``.

    ``parse_threats(generic_threats_document(specs))`` returns the same specs.
    """
    return creatures_document(
        [
            threat_document(spec, f"Ameaça genérica VD {spec.challenge_value}", "generic")
            for spec in specs
        ]
    )
