"""Pre-combat features of an encounter: the model's inputs (dataset/schema.FEATURE_COLUMNS).

Only what is known before initiative is rolled goes in: builds, stat blocks and closed-form
expectations. Nothing measured during combat may leak in, or the model would learn the outcome.
"""

from collections.abc import Sequence
from statistics import fmean

from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.rules.agents import AgentBuild
from ordem_tpk.rules.being import Being
from ordem_tpk.rules.combat import DEFAULT_MAX_ROUNDS
from ordem_tpk.rules.policy import OPTIMAL
from ordem_tpk.rules.tactics import expected_turn_damage
from ordem_tpk.rules.threats import ThreatSpec

PartyMember = tuple[AgentBuild, Being]
ThreatMember = tuple[ThreatSpec, Being]

# "Rounds to drop" features are capped at the simulator's round cap: past it the combat is a
# stalemate anyway, and the cap keeps a zero damage per round from producing inf.
ROUNDS_CAP = float(DEFAULT_MAX_ROUNDS)
# λ = ∞ as a feature value: at 50 the softmax already takes an option worth 10% less than
# the best one less than 1% of the time, and a finite number keeps every estimator usable.
TACTICS_FEATURE_CAP = 50.0


def damage_per_round(attackers: Sequence[Being], targets: Sequence[Being]) -> float:
    """Expected damage the attackers deal in one round, summed over attackers.

    Each attacker takes the turn the simulator would plan per target at full PE: its best
    option (docs/adr/0002), boosted by Ataque Especial, or a ritual (docs/adr/0008); averaged
    over the targets, since who it ends up hitting is not known before combat.
    ``damage_per_round(party_beings, threat_beings)``
    """
    if not targets:
        raise ValueError(f"damage_per_round needs at least one target, got {list(targets)!r}")
    allies_standing = len(attackers) > 1
    return sum(
        fmean(expected_turn_damage(attacker, target, allies_standing) for target in targets)
        for attacker in attackers
    )


def rounds_to_drop(hit_points: float, damage: float) -> float:
    """Rounds ``damage`` per round needs to remove ``hit_points``, capped at ``ROUNDS_CAP``.

    >>> rounds_to_drop(60, 20.0)
    3.0
    >>> rounds_to_drop(60, 0.0)
    100.0
    """
    if damage * ROUNDS_CAP <= hit_points:
        return ROUNDS_CAP
    return hit_points / damage


def encounter_features(
    party: Sequence[PartyMember],
    threats: Sequence[ThreatMember],
    *,
    party_tactics: float = OPTIMAL,
    gm_tactics: float = OPTIMAL,
) -> dict[str, float]:
    """Every FEATURE_COLUMNS value for one encounter, from fresh (full HP) beings and the
    tactics level (λ, rules.policy) each side plays at, capped at ``TACTICS_FEATURE_CAP``.

    ``encounter_features([(build, build_agent(build, levels))], [(spec, spawn_threat(spec))])``
    """
    if not party or not threats:
        raise ValueError(
            f"an encounter needs both sides; got {len(party)} agents and {len(threats)} threats"
        )
    agents = [being for _, being in party]
    enemies = [being for _, being in threats]
    features = _party_features(party) | _threat_features(threats)
    features["party_damage_per_round"] = damage_per_round(agents, enemies)
    features["threat_damage_per_round"] = damage_per_round(enemies, agents)
    features |= _balance_features(features)
    features["party_tactics"] = min(party_tactics, TACTICS_FEATURE_CAP)
    features["gm_tactics"] = min(gm_tactics, TACTICS_FEATURE_CAP)
    return {column: features[column] for column in FEATURE_COLUMNS}


def _party_features(party: Sequence[PartyMember]) -> dict[str, float]:
    nex = [build.nex for build, _ in party]
    hit_points = [being.max_hit_points for _, being in party]
    classes = [build.class_rules.name for build, _ in party]
    return {
        "party_size": float(len(party)),
        "nex_mean": fmean(nex),
        "nex_min": float(min(nex)),
        "nex_sum": float(sum(nex)),
        "n_combatant": float(classes.count("combatant")),
        "n_specialist": float(classes.count("specialist")),
        "n_occultist": float(classes.count("occultist")),
        "party_hit_points_total": float(sum(hit_points)),
        "party_hit_points_min": float(min(hit_points)),
        "party_defense_mean": fmean(being.defense for _, being in party),
    }


def _threat_features(threats: Sequence[ThreatMember]) -> dict[str, float]:
    challenge = [spec.challenge_value for spec, _ in threats]
    return {
        "threat_count": float(len(threats)),
        "challenge_value_sum": float(sum(challenge)),
        "challenge_value_max": float(max(challenge)),
        "threat_hit_points_total": float(sum(being.max_hit_points for _, being in threats)),
        "threat_defense_mean": fmean(being.defense for _, being in threats),
    }


def _balance_features(features: dict[str, float]) -> dict[str, float]:
    # nex_sum >= 5 for any non-empty party (lowest NEX is 5%), so the ratio never divides by 0.
    return {
        "challenge_to_nex_ratio": features["challenge_value_sum"] / features["nex_sum"],
        "rounds_for_threats_to_drop_party": rounds_to_drop(
            features["party_hit_points_total"], features["threat_damage_per_round"]
        ),
        "rounds_for_party_to_drop_threats": rounds_to_drop(
            features["threat_hit_points_total"], features["party_damage_per_round"]
        ),
    }
