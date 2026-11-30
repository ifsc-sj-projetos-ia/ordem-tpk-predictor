import pytest

from ordem_tpk.rules.agents import (
    AgentBuild,
    ClassRules,
    ProtectionSpec,
    StatOverrides,
    WeaponSpec,
    build_agent,
    hit_points_at,
    rulebook_agent,
)
from ordem_tpk.rules.being import CheckBonus, Side
from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from ordem_tpk.rules.powers import AttackBoost, ClassPowers
from ordem_tpk.rules.threats import ThreatSpec, spawn_threat

NEX_LEVELS = [5, 10, 15, 20, 25]
COMBATANT = ClassRules(
    "combatant", 20, 4, frozenset({"simple_weapons", "tactical_weapons", "light_protection"})
)
OCCULTIST = ClassRules("occultist", 12, 2, frozenset({"simple_weapons"}))
SWORD = WeaponSpec("sword", 1, 8, 19, 2, "melee", "slashing", "tactical_weapons", 1)
PISTOL = WeaponSpec("pistol", 1, 12, 18, 2, "firing", "ballistic", "simple_weapons", 1)
LIGHT = ProtectionSpec("light", 5, "light_protection", category=1)
HEAVY = ProtectionSpec("heavy", 10, "heavy_protection", {"ballistic": 2}, category=2)
ATTRIBUTES = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}


def make_build(class_rules: ClassRules = COMBATANT, **overrides: object) -> AgentBuild:
    fields: dict[str, object] = {
        "name": "agent",
        "class_rules": class_rules,
        "nex": 10,
        "attributes": ATTRIBUTES,
        "weapon": SWORD,
        "protection": LIGHT,
        "grades": {"melee": 5, "initiative": 5},
    }
    fields.update(overrides)
    return AgentBuild(**fields)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("class_rules", "vigor", "nex", "expected"),
    [
        (COMBATANT, 2, 5, 22),  # p. 25: 20 + Vigor
        (COMBATANT, 2, 10, 28),  # + 4 + Vigor
        (OCCULTIST, 1, 25, 13 + 4 * 3),  # p. 33: 12 + 1, then 4 levels of 2 + 1
    ],
)
def test_hit_points_follow_class_progression(
    class_rules: ClassRules, vigor: int, nex: int, expected: int
) -> None:
    assert hit_points_at(class_rules, vigor, nex, NEX_LEVELS) == expected


def test_hit_points_reject_unknown_nex() -> None:
    with pytest.raises(ValueError, match="got 12"):
        hit_points_at(COMBATANT, 2, 12, NEX_LEVELS)


def test_combatant_with_sword_and_light_protection() -> None:
    agent = build_agent(make_build(), NEX_LEVELS)
    attack = agent.attacks[0]
    assert agent.defense == 10 + 2 + 5  # p. 36: 10 + Agility + protection
    assert agent.max_hit_points == 28
    assert attack.check == CheckBonus(3, 5)  # Melee uses Strength
    assert attack.damage == (DamageComponent(1, 8, 3, "slashing"),)  # sword + Strength
    assert (attack.threat_range, attack.multiplier) == (19, 2)
    assert attack.melee
    assert agent.initiative == CheckBonus(2, 5)
    assert agent.side is Side.PARTY


def test_firearm_uses_agility_and_adds_no_strength() -> None:
    agent = build_agent(make_build(OCCULTIST, weapon=PISTOL, protection=None), NEX_LEVELS)
    attack = agent.attacks[0]
    assert attack.check == CheckBonus(2, 0)
    assert attack.damage == (DamageComponent(1, 12, 0, "ballistic"),)
    assert agent.defense == 12
    assert not attack.melee
    assert not attack.aimed  # Mirar needs trained Pontaria (rulebook p. 87)


def test_trained_shooter_aims_its_shots() -> None:
    build = make_build(OCCULTIST, weapon=PISTOL, protection=None, grades={"ranged": 5})
    assert build_agent(build, NEX_LEVELS).attacks[0].aimed


def test_non_proficient_weapon_is_rejected() -> None:
    with pytest.raises(ValueError, match="lacks proficiency 'tactical_weapons'"):
        build_agent(make_build(OCCULTIST, protection=None), NEX_LEVELS)


def test_non_proficient_protection_is_rejected() -> None:
    with pytest.raises(ValueError, match="lacks proficiency 'heavy_protection'"):
        build_agent(make_build(protection=HEAVY), NEX_LEVELS)


def test_protection_resistance_reaches_the_being() -> None:
    heavy_combatant = ClassRules("combatant", 20, 4, COMBATANT.proficiencies | {"heavy_protection"})
    agent = build_agent(make_build(heavy_combatant, protection=HEAVY), NEX_LEVELS)
    assert agent.defenses.resistances == {"ballistic": 2}


def test_spawned_threats_are_independent_copies() -> None:
    save = CheckBonus(2, 5)
    spec = ThreatSpec(
        "blood_zombie", 20, 17, 45, save, save, (), DamageDefenses(), reflexes=save, will=save
    )
    first, second = spawn_threat(spec, 1), spawn_threat(spec, 2)
    first.hit_points = 3
    assert (second.hit_points, second.name, second.side) == (45, "blood_zombie#2", Side.THREATS)


def test_build_without_overrides_matches_the_rulebook() -> None:
    build = make_build()
    assert build_agent(build, NEX_LEVELS) == rulebook_agent(build, NEX_LEVELS)


def test_overrides_replace_the_computed_numbers() -> None:
    overrides = StatOverrides(
        max_hit_points=40, defense=21, attack_bonus=12, damage_bonus=7, resistances={"fire": 5}
    )
    agent = build_agent(make_build(overrides=overrides), NEX_LEVELS)
    attack = agent.attacks[0]
    assert (agent.max_hit_points, agent.hit_points, agent.defense) == (40, 40, 21)
    assert attack.check == CheckBonus(3, 12)  # dice still come from Strength
    assert attack.damage == (DamageComponent(1, 8, 7, "slashing"),)
    assert agent.defenses.resistances == {"fire": 5}


def test_partial_overrides_keep_the_other_formulas() -> None:
    agent = build_agent(make_build(overrides=StatOverrides(defense=25)), NEX_LEVELS)
    assert (agent.defense, agent.max_hit_points) == (25, 28)
    assert agent.attacks[0].check == CheckBonus(3, 5)


def test_rulebook_agent_ignores_overrides() -> None:
    build = make_build(overrides=StatOverrides(max_hit_points=99))
    assert rulebook_agent(build, NEX_LEVELS).max_hit_points == 28


def test_agent_powers_come_from_class_and_nex() -> None:
    powers = ClassPowers(2, 2, (AttackBoost(5, 2, 5),), effort_limits=((5, 1), (10, 2)))
    combatant = ClassRules("combatant", 20, 4, COMBATANT.proficiencies, powers)
    agent = build_agent(make_build(combatant), NEX_LEVELS)
    # NEX 10, Presence 1: (2 + 1) + (2 + 1) PE, limit 2.
    assert (agent.effort_points, agent.powers.effort_limit) == (6, 2)


def test_override_to_zero_hit_points_is_rejected() -> None:
    with pytest.raises(ValueError, match="got 0"):
        build_agent(make_build(overrides=StatOverrides(max_hit_points=0)), NEX_LEVELS)
