"""NEX 99 builds of the sampler against Kerberos-like stats: curses and class powers close part
of the gap to a real table (the NEX 99 study: before them a specialist dealt nothing)."""

from dataclasses import replace
from random import Random

from ordem_tpk.dataset.characters import (
    best_accessory_curses,
    best_weapon_modifications,
    sample_agent_build,
    sample_class_powers,
)
from ordem_tpk.dataset.settings import item_limits_at
from ordem_tpk.rules.agents import AgentBuild, build_agent, modified_item_categories
from ordem_tpk.rules.combat import run_combat
from ordem_tpk.rules.threats import ThreatSpec, spawn_threat
from tests.project_trails import ATTRIBUTES, CATALOG, KERBEROS_LIKE, trail
from tests.tiny_catalog import tiny_settings

SETTINGS = tiny_settings()
ROUNDS = 3


def damage_per_round(build: AgentBuild, threat: ThreatSpec, seeds: int) -> float:
    total = 0
    for seed in range(seeds):
        agent = build_agent(build, CATALOG.nex_levels, CATALOG.defense_base)
        target = spawn_threat(threat)
        run_combat(Random(seed), [agent], [target], max_rounds=ROUNDS)
        total += target.max_hit_points - target.hit_points
    return total / seeds / ROUNDS


def test_a_nex_99_specialist_now_hurts_a_kerberos_like_threat() -> None:
    # Def 46 stays out of reach of any specialist (5d20 + expert 15 + 7 tops at 42); Def 40 is
    # the lowest Defense among the VD 300+ stat blocks, with Kerberos's RD 20.
    threat = replace(KERBEROS_LIKE, defense=40)
    builds = [sample_agent_build(Random(seed), CATALOG, SETTINGS, "s", 99) for seed in range(80)]
    specialists = [b for b in builds if b.class_rules.name == "specialist"][:10]
    trained = [
        replace(build, grades={**build.grades, "melee": 15, "ranged": 15}) for build in specialists
    ]
    dealt = [damage_per_round(build, threat, seeds=20) for build in trained]
    assert sum(dealt) / len(dealt) > 0
    # The same builds with only the plain modifications (the sampler before curses and class
    # powers) never land a hit.
    limits = item_limits_at(SETTINGS, 99)
    plain = [
        replace(
            b,
            weapon_modifications=best_weapon_modifications(
                CATALOG, b.weapon, limits, (b.protection.category,) if b.protection else ()
            ),
            accessory_curses=(),
            class_powers=(),
        )
        for b in trained
    ]
    assert sum(damage_per_round(build, threat, seeds=5) for build in plain) == 0


def test_a_nex_99_annihilator_gains_from_curses_and_class_powers() -> None:
    annihilator, katana = trail("combatant", "annihilator"), CATALOG.weapons["katana"]
    limits = item_limits_at(SETTINGS, 99)
    base = AgentBuild(
        "a",
        CATALOG.classes["combatant"],
        99,
        ATTRIBUTES,
        katana,
        None,
        {"melee": 15},
        trail=annihilator,
    )
    today = replace(
        base, weapon_modifications=best_weapon_modifications(CATALOG, katana, limits, (), 3)
    )
    mods = best_weapon_modifications(CATALOG, katana, limits, (), 3, cursed=True)
    carried = modified_item_categories(katana, mods, 3)
    full = replace(
        base,
        weapon_modifications=mods,
        accessory_curses=best_accessory_curses(CATALOG, limits, carried),
    )
    full = replace(full, class_powers=sample_class_powers(CATALOG, full))
    before = damage_per_round(today, KERBEROS_LIKE, seeds=150)
    after = damage_per_round(full, KERBEROS_LIKE, seeds=150)
    assert after > 1.3 * before
