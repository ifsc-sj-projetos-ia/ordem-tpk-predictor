import pytest

from ordem_tpk.rules.being import Being, CheckBonus, Side, Status
from ordem_tpk.rules.wounds import apply_damage, begin_turn, massive_damage_dc
from tests.fakes import ScriptedRandom


def make_being(side: Side, max_hit_points: int = 20) -> Being:
    save = CheckBonus(1, 0)
    return Being("subject", side, 12, max_hit_points, (), save, save, reflexes=save, will=save)


def test_being_rejects_non_positive_hit_points() -> None:
    with pytest.raises(ValueError, match="got 0"):
        make_being(Side.PARTY, max_hit_points=0)


def test_damage_below_half_hp_only_reduces_hp() -> None:
    agent = make_being(Side.PARTY)
    apply_damage(ScriptedRandom([]), agent, 5)
    assert (agent.hit_points, agent.status) == (15, Status.ACTIVE)


def test_zero_or_negative_damage_changes_nothing() -> None:
    agent = make_being(Side.PARTY)
    apply_damage(ScriptedRandom([]), agent, 0)
    assert agent.hit_points == 20


def test_agent_at_zero_hp_is_dying_not_dead() -> None:
    # p. 88: Bianca at 3 HP takes 5 -> 0 HP, unconscious and dying (no negative HP).
    agent = make_being(Side.PARTY, max_hit_points=20)
    agent.hit_points = 3
    apply_damage(ScriptedRandom([]), agent, 5)
    assert (agent.hit_points, agent.status) == (0, Status.DYING)


def test_threat_at_zero_hp_is_removed() -> None:
    threat = make_being(Side.THREATS)
    apply_damage(ScriptedRandom([]), threat, 30)
    assert threat.status is Status.DEAD


@pytest.mark.parametrize(("amount", "dc"), [(10, 17), (19, 17), (24, 19), (9, 15)])
def test_massive_damage_dc_grows_two_per_ten_damage(amount: int, dc: int) -> None:
    assert massive_damage_dc(amount) == dc


def test_failed_massive_damage_check_drops_agent() -> None:
    # 10 damage on 20 max HP is half: Fortitude DC 17; a face of 16 fails.
    agent = make_being(Side.PARTY)
    apply_damage(ScriptedRandom([16]), agent, 10)
    assert (agent.hit_points, agent.status) == (0, Status.DYING)


def test_passed_massive_damage_check_keeps_agent_up() -> None:
    agent = make_being(Side.PARTY)
    apply_damage(ScriptedRandom([17]), agent, 10)
    assert (agent.hit_points, agent.status) == (10, Status.ACTIVE)


def test_threats_ignore_massive_damage() -> None:
    threat = make_being(Side.THREATS)
    apply_damage(ScriptedRandom([]), threat, 15)
    assert threat.status is Status.ACTIVE


def test_agent_dies_when_starting_third_turn_dying() -> None:
    agent = make_being(Side.PARTY)
    apply_damage(ScriptedRandom([]), agent, 20)
    acted = [begin_turn(agent) for _ in range(3)]
    assert (acted, agent.status) == ([False, False, False], Status.DEAD)
    assert agent.dying_turns == 3


def test_active_being_acts() -> None:
    assert begin_turn(make_being(Side.THREATS)) is True
