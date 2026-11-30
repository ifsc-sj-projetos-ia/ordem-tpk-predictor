import math
from dataclasses import replace

import pytest

from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.model.features import (
    ROUNDS_CAP,
    PartyMember,
    TableRules,
    ThreatMember,
    damage_per_round,
    encounter_features,
    rounds_to_drop,
    rounds_to_drop_each,
)
from ordem_tpk.rules.agents import AgentBuild, ClassRules, WeaponSpec, build_agent
from ordem_tpk.rules.attack import expected_damage
from ordem_tpk.rules.being import Side
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.powers import DamageRitual, Powers
from ordem_tpk.rules.rituals import expected_ritual_damage
from ordem_tpk.rules.threats import ThreatSpec, spawn_threat
from tests.tiny_catalog import (
    CAIMAN,
    COMBATANT,
    LIGHT,
    NEX_LEVELS,
    OCCULTIST,
    PISTOL,
    REACTION_RULES,
    SWORD,
    ZOMBIE,
)

ATTRIBUTES = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}


def member(class_rules: ClassRules, weapon: WeaponSpec, nex: int) -> PartyMember:
    protection = LIGHT if "light_protection" in class_rules.proficiencies else None
    grades = {"melee": 5} if weapon.kind == "melee" else {"ranged": 5}
    build = AgentBuild("agent", class_rules, nex, ATTRIBUTES, weapon, protection, grades)
    return build, build_agent(build, NEX_LEVELS)


def threat(spec: ThreatSpec, instance: int = 1) -> ThreatMember:
    return spec, spawn_threat(spec, instance)


def test_features_have_exactly_the_schema_columns() -> None:
    features = encounter_features([member(COMBATANT, SWORD, 10)], [threat(ZOMBIE)])
    assert list(features) == list(FEATURE_COLUMNS)


def test_mechanics_features_read_the_table_rules() -> None:
    party, threats = [member(COMBATANT, SWORD, 10)], [threat(ZOMBIE)]
    bare = encounter_features(party, threats)
    table = TableRules(Side.PARTY, REACTION_RULES)
    surprised = encounter_features(party, threats, table=table)
    assert (bare["party_surprised"], surprised["party_surprised"]) == (0, 1)
    assert bare["reaction_damage_saved_per_round_min"] == 0
    assert bare["party_first_aid_chance"] == 0


def test_party_and_threat_aggregates() -> None:
    party = [member(COMBATANT, SWORD, 10), member(OCCULTIST, PISTOL, 5)]
    threats = [threat(ZOMBIE, 1), threat(ZOMBIE, 2), threat(CAIMAN)]
    features = encounter_features(party, threats)
    assert features["party_size"] == 2
    assert (features["nex_mean"], features["nex_min"], features["nex_sum"]) == (7.5, 5, 15)
    assert (features["n_combatant"], features["n_specialist"], features["n_occultist"]) == (1, 0, 1)
    assert features["party_hit_points_total"] == 28 + 14  # 20+2, +4+2 / 12+2
    assert features["party_hit_points_min"] == 14
    assert features["party_defense_mean"] == (17 + 12) / 2
    assert features["threat_count"] == 3
    assert (features["challenge_value_sum"], features["challenge_value_max"]) == (80, 40)
    assert features["threat_hit_points_total"] == 150
    assert features["threat_defense_max"] == 18
    assert features["challenge_to_nex_ratio"] == 80 / 15


def test_damage_per_round_averages_targets_and_sums_attackers() -> None:
    sword_agent = member(COMBATANT, SWORD, 10)[1]
    zombie, caiman = spawn_threat(ZOMBIE), spawn_threat(CAIMAN)
    attack = sword_agent.attacks[0]
    against_zombie = expected_damage(attack, zombie.defense, zombie.defenses)
    against_caiman = expected_damage(attack, caiman.defense, caiman.defenses)
    single = damage_per_round([sword_agent], [zombie, caiman])
    assert single == pytest.approx((against_zombie + against_caiman) / 2)
    assert damage_per_round([sword_agent, sword_agent], [zombie, caiman]) == pytest.approx(
        2 * single
    )


def test_threat_damage_uses_best_option_per_agent() -> None:
    agent = member(COMBATANT, SWORD, 10)[1]
    caiman = spawn_threat(CAIMAN)
    options = [expected_damage(a, agent.defense, agent.defenses) for a in caiman.attacks]
    assert damage_per_round([caiman], [agent]) == pytest.approx(max(options))


def test_rounds_to_drop_divides_hit_points_by_damage() -> None:
    features = encounter_features([member(COMBATANT, SWORD, 10)], [threat(ZOMBIE)])
    assert features["rounds_for_party_to_drop_threats"] == pytest.approx(
        40 / features["party_damage_per_round_min"]
    )
    assert rounds_to_drop_each([60, 30], [20.0, 0.0]) == ROUNDS_CAP
    assert features["rounds_for_threats_to_drop_party"] == pytest.approx(
        28 / features["threat_damage_per_round"]
    )


def test_unbeatable_threat_caps_rounds_instead_of_growing() -> None:
    colossus = replace(ZOMBIE, threat_id="colossus", hit_points=100_000)
    features = encounter_features([member(COMBATANT, SWORD, 10)], [threat(colossus)])
    assert features["rounds_for_party_to_drop_threats"] == ROUNDS_CAP
    assert all(math.isfinite(value) for value in features.values())


@pytest.mark.parametrize(
    ("hit_points", "damage", "expected"),
    [(60, 20.0, 3.0), (60, 0.0, ROUNDS_CAP), (1000, 1.0, ROUNDS_CAP), (60, 0.5, 100.0)],
)
def test_rounds_to_drop_is_capped(hit_points: float, damage: float, expected: float) -> None:
    assert rounds_to_drop(hit_points, damage) == expected


@pytest.mark.parametrize(("agents", "threats"), [(0, 1), (1, 0)])
def test_encounter_needs_both_sides(agents: int, threats: int) -> None:
    party = [member(COMBATANT, SWORD, 10)] * agents
    with pytest.raises(ValueError, match=f"got {agents} agents and {threats} threats"):
        encounter_features(party, [threat(ZOMBIE)] * threats)


def test_damage_per_round_counts_an_occultist_ritual() -> None:
    zap = DamageRitual("zap", 1, 5, 1, DamageComponent(10, 6, 0, "electricity"), "fortitude")
    _, occultist = member(OCCULTIST, PISTOL, 10)
    occultist = replace(occultist, powers=Powers(5, 2, rituals=(zap,), ritual_dc=13))
    zombie = spawn_threat(ZOMBIE)
    assert damage_per_round([occultist], [zombie]) == pytest.approx(
        expected_ritual_damage(zap, 13, zombie)
    )


def test_damage_per_round_needs_a_target() -> None:
    with pytest.raises(ValueError, match="at least one target"):
        damage_per_round([spawn_threat(ZOMBIE)], [])


def test_party_damage_is_against_the_threat_it_hurts_least() -> None:
    party = [member(COMBATANT, SWORD, 10)]
    zombie, caiman = threat(ZOMBIE), threat(CAIMAN)
    alone = encounter_features(party, [zombie])
    both = encounter_features(party, [zombie, caiman])
    against = [damage_per_round([party[0][1]], [being]) for _, being in (zombie, caiman)]
    assert both["party_damage_per_round_min"] == pytest.approx(min(against))
    assert both["rounds_for_party_to_drop_threats"] > alone["rounds_for_party_to_drop_threats"]
