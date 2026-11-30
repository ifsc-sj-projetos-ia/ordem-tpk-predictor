"""Pre-combat features of an encounter: the model's inputs (dataset/schema.FEATURE_COLUMNS).

Only what is known before initiative is rolled goes in: builds, stat blocks and closed-form
expectations. Nothing measured during combat may leak in, or the model would learn the outcome.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean

from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.model.drop_times import drop_clocks
from ordem_tpk.model.mechanics_features import (
    first_aid_chance,
    healing_per_scene,
    reaction_damage_saved,
    surprise_flags,
    trail_damage_per_round,
)
from ordem_tpk.rules.agents import AgentBuild
from ordem_tpk.rules.being import Being, Side
from ordem_tpk.rules.healing import CareRules
from ordem_tpk.rules.policy import OPTIMAL
from ordem_tpk.rules.reactions import ReactionRules
from ordem_tpk.rules.tactics import expected_turn_damage
from ordem_tpk.rules.threats import ThreatSpec

PartyMember = tuple[AgentBuild, Being]
ThreatMember = tuple[ThreatSpec, Being]

# λ = ∞ as a feature value: at 50 the softmax already takes an option worth 10% less than
# the best one less than 1% of the time, and a finite number keeps every estimator usable.
TACTICS_FEATURE_CAP = 50.0


@dataclass(frozen=True)
class TableRules:
    """What the encounter's table plays besides the beings: the side surprised (None for
    neither) and the reaction and care rules of the catalog (None leaves them out)."""

    surprise: Side | None = None
    reactions: ReactionRules | None = None
    care: CareRules | None = None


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


def encounter_features(  # noqa: PLR0913 - the beings plus each independent knob of the table
    party: Sequence[PartyMember],
    threats: Sequence[ThreatMember],
    *,
    party_tactics: float = OPTIMAL,
    gm_tactics: float = OPTIMAL,
    gm_mercy: float = 0.0,
    table: TableRules = TableRules(),
) -> dict[str, float]:
    """Every FEATURE_COLUMNS value for one encounter, from fresh (full HP) beings, the
    tactics level (λ, rules.policy) each side plays at, capped at ``TACTICS_FEATURE_CAP``,
    the GM's mercy (rules.gm_style) and the ``table`` rules the mechanics features read.

    ``encounter_features([(build, build_agent(build, levels))], [(spec, spawn_threat(spec))])``
    """
    if not party or not threats:
        raise ValueError(
            f"an encounter needs both sides; got {len(party)} agents and {len(threats)} threats"
        )
    agents = [being for _, being in party]
    enemies = [being for _, being in threats]
    features = _party_features(party) | _threat_features(threats)
    # Per threat, so adding a threat can only lower the party's worst damage and add rounds.
    party_damage = [damage_per_round(agents, [enemy]) for enemy in enemies]
    features["party_damage_per_round_min"] = min(party_damage)
    features["threat_damage_per_round"] = damage_per_round(enemies, agents)
    # nex_sum >= 5 for any non-empty party (lowest NEX is 5%), so the ratio never divides by 0.
    features["challenge_to_nex_ratio"] = features["challenge_value_sum"] / features["nex_sum"]
    features |= drop_clocks(agents, enemies, table.reactions)
    features["party_tactics"] = min(party_tactics, TACTICS_FEATURE_CAP)
    features["gm_tactics"] = min(gm_tactics, TACTICS_FEATURE_CAP)
    features["gm_mercy"] = gm_mercy
    features |= _mechanics_features(agents, enemies, table)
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
        # The max, not the mean: a soft extra threat must not read as a softer encounter.
        "threat_defense_max": float(max(being.defense for _, being in threats)),
    }


def _mechanics_features(
    agents: Sequence[Being], enemies: Sequence[Being], table: TableRules
) -> dict[str, float]:
    return {
        "party_trail_damage_per_round_min": trail_damage_per_round(agents, enemies),
        "party_healing_per_scene": healing_per_scene(agents),
        "party_first_aid_chance": first_aid_chance(agents, table.care),
        "reaction_damage_saved_per_round_min": reaction_damage_saved(
            agents, enemies, table.reactions
        ),
        **surprise_flags(table.surprise),
    }
