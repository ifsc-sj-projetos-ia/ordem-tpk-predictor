from ordem_tpk.model.mechanics_features import (
    first_aid_chance,
    healing_per_scene,
    reaction_damage_saved,
    surprise_flags,
    trail_damage_per_round,
)
from ordem_tpk.rules.being import Side
from ordem_tpk.rules.threats import spawn_threat
from tests.project_trails import CARE, CATALOG, dummy, trail_agent
from tests.tiny_catalog import ZOMBIE

EXPERT_MELEE = {"melee": 15}
REACTIONS = CATALOG.reaction_rules


def test_a_trail_without_purchases_adds_no_damage() -> None:
    plain = trail_agent("combatant", None, 99, "katana")
    assert trail_damage_per_round([plain], [dummy()]) == 0


def test_trail_purchases_add_damage_within_the_effort_limit() -> None:
    annihilator = trail_agent("combatant", "annihilator", 99, "katana", grades=EXPERT_MELEE)
    operator = trail_agent("combatant", "special_operations", 99, "katana", grades=EXPERT_MELEE)
    assert trail_damage_per_round([annihilator], [dummy(20)]) > 0
    assert trail_damage_per_round([operator, annihilator], [dummy(20), dummy(20, instance=2)]) > 0


def test_a_caster_buys_after_its_ritual() -> None:
    blade = trail_agent("occultist", "paranormal_blade", 65, "machete", grades=EXPERT_MELEE)
    conduit = trail_agent("occultist", "conduit", 99, "pistol")
    assert trail_damage_per_round([blade, conduit], [dummy(20)]) > 0


def test_healing_counts_the_best_heal_over_the_scene() -> None:
    medic = trail_agent("specialist", "field_medic", 40, "machete", grades={"medicine": 5})
    healer = trail_agent("occultist", None, 99, "dagger")
    fighter = trail_agent("combatant", None, 99, "katana")
    assert healing_per_scene([fighter]) == 0
    assert healing_per_scene([medic]) > 0
    assert healing_per_scene([healer]) > 0


def test_first_aid_chance_is_the_best_medic_and_zero_without_care() -> None:
    medic = trail_agent("specialist", None, 40, "machete", grades={"medicine": 5})
    fighter = trail_agent("combatant", None, 40, "katana")
    assert first_aid_chance([medic], None) == 0
    assert first_aid_chance([fighter, medic], CARE) > first_aid_chance([fighter], CARE)


def test_reactions_save_damage_only_when_trained() -> None:
    dodger = trail_agent("combatant", None, 40, "katana", grades={"reflexes": 5})
    stiff = trail_agent("combatant", None, 40, "katana")
    zombies = [spawn_threat(ZOMBIE, 1)]
    assert reaction_damage_saved([dodger], zombies, None) == 0
    assert reaction_damage_saved([stiff], zombies, REACTIONS) == 0
    assert reaction_damage_saved([dodger, stiff], zombies, REACTIONS) > 0


def test_surprise_flags_mark_only_the_surprised_side() -> None:
    assert surprise_flags(None) == {"party_surprised": 0.0, "threats_surprised": 0.0}
    assert surprise_flags(Side.THREATS) == {"party_surprised": 0.0, "threats_surprised": 1.0}
