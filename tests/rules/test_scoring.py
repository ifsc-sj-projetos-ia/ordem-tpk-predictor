"""Every turn choice is scored in expected HP; a returning agent is worth its next turns."""

from ordem_tpk.rules.scoring import SCENE_ROUNDS, fight_worth
from ordem_tpk.rules.tactics import expected_turn_damage
from tests.project_trails import dummy, trail_agent


def test_fight_worth_counts_scene_rounds_of_the_agents_turns() -> None:
    fighter, target = trail_agent("combatant", None, 40, "katana", grades={"melee": 10}), dummy()
    expected = SCENE_ROUNDS * expected_turn_damage(fighter, target)
    assert fight_worth(fighter, target) == expected > 0
