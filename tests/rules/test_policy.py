"""Softmax decision policy (rules.policy, docs/adr/0013): finite λ draws, λ = ∞ keeps the argmax."""

import hashlib
import math
from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from random import Random

import pytest
import yaml

from ordem_tpk.catalog.files import load_catalog
from ordem_tpk.dataset.generate import fight
from ordem_tpk.dataset.sampling import sample_encounter
from ordem_tpk.dataset.settings import parse_sampling_settings
from ordem_tpk.rules.attack import best_attack
from ordem_tpk.rules.being import Side
from ordem_tpk.rules.combat import run_combat, target_by_policy
from ordem_tpk.rules.policy import OPTIMAL, OPTIMAL_POLICY, DecisionPolicy
from ordem_tpk.rules.reactions import best_reaction
from ordem_tpk.rules.scoring import Option, best_option
from ordem_tpk.rules.tactics import TurnPlan, choose_ritual, plan_turn
from tests.rules.test_attack import BITE, ZOMBIE_CLAWS, make_target
from tests.rules.test_rituals import BOIL, FLAY, ZAP, occultist
from tests.rules.test_rituals import make_being as ritual_target
from tests.rules.test_tactics import combatant
from tests.rules.test_tactics import make_being as tactics_being

CONFIGS = Path(__file__).parents[2] / "configs"
SHARP = 1e9  # a precision so high the softmax is the argmax up to float rounding


def policy(tactics: float, seed: int = 0) -> DecisionPolicy:
    return DecisionPolicy(tactics, Random(seed))


def counts[T](choose: Callable[[DecisionPolicy], T], tactics: float, n: int = 400) -> Counter[T]:
    return Counter(choose(policy(tactics, seed)) for seed in range(n))


def test_policy_rejects_negative_nan_and_a_draw_without_dice() -> None:
    for bad in (-1.0, math.nan):
        with pytest.raises(ValueError, match="tactics must be"):
            DecisionPolicy(bad, Random(1))
    with pytest.raises(ValueError, match="expected an rng"):
        DecisionPolicy(5.0)
    assert OPTIMAL_POLICY.optimal and not policy(5).optimal


def test_sample_needs_options_and_takes_a_lone_one_without_dice() -> None:
    with pytest.raises(ValueError, match="at least one option"):
        policy(5).sample([], float)
    rng = Random(3)
    state = rng.getstate()
    assert DecisionPolicy(5, rng).sample(["only"], len) == "only"
    assert rng.getstate() == state


def test_sample_matches_the_study_table_for_one_option_worth_half_the_other() -> None:
    # decision-policy study, section 3: λ 2 -> 73%, λ 5 -> 92% for the better option.
    for tactics, share in ((2, 0.73), (5, 0.92)):
        drawn = counts(lambda p: p.sample([10.0, 5.0], float), tactics, n=4000)
        assert drawn[10.0] / 4000 == pytest.approx(share, abs=0.03)


def test_sample_is_uniform_at_zero_and_handles_negative_and_tiny_utilities() -> None:
    assert counts(lambda p: p.sample(["a", "b"], lambda o: 1.0 if o == "a" else 9.0), 0)["a"] > 150
    # All options bad: the least bad still wins most draws (no division by u_max <= 0).
    assert counts(lambda p: p.sample([-10.0, -1.0], float), 5)[-1.0] > 360
    # A tenth of an HP apart: the floor keeps it close to a coin flip.
    assert 150 < counts(lambda p: p.sample([0.2, 0.1], float), 5)[0.2] < 300


def test_best_option_draws_among_positive_options_and_nothing() -> None:
    options = [
        Option("big", 2, 10.0, None),
        Option("small", 1, 5.0, None),
        Option("bad", 0, -3.0, None),
    ]
    drawn = counts(lambda p: best_option(options, p), 2)
    assert set(drawn) == {options[0], options[1], None}
    assert counts(lambda p: best_option(options, p), SHARP) == Counter({options[0]: 400})
    assert best_option(options[2:], policy(2)) is None


def test_best_reaction_draws_over_the_scores() -> None:
    scores = {None: 0.0, "block": 1.0, "dodge": 2.5}
    assert set(counts(lambda p: best_reaction(scores, p), 1)) == {None, "block", "dodge"}
    assert set(counts(lambda p: best_reaction(scores, p), SHARP)) == {"dodge"}


def test_best_attack_draws_by_expected_damage() -> None:
    attacker = replace(make_target(), attacks=(ZOMBIE_CLAWS, BITE))
    target = make_target(defense=25)
    assert set(counts(lambda p: best_attack(attacker, target, p).name, 0)) == {"claws", "bite"}
    assert set(counts(lambda p: best_attack(attacker, target, p), SHARP)) == {BITE}


def test_choose_ritual_draws_between_the_rituals_and_the_attack() -> None:
    target = ritual_target()
    expected = choose_ritual(occultist(), target, True, False)

    def choose(p: DecisionPolicy) -> object:
        return choose_ritual(occultist(), target, True, False, 1.0, policy=p)

    assert {expected, None} <= set(counts(choose, 0))
    assert set(counts(choose, 0)) <= {ZAP, FLAY, BOIL, None}
    assert set(counts(choose, SHARP)) == {expected}


@pytest.mark.parametrize("defense", [10, 22])  # likely hit (damage steps), likely miss
def test_plan_turn_draws_the_special_attack_step_or_keeps_the_effort(defense: int) -> None:
    target = tactics_being(defense=defense)
    best = plan_turn(combatant(), target)

    def plan(p: DecisionPolicy) -> TurnPlan:
        return plan_turn(combatant(), target, policy=p)

    assert {0, best.effort_cost} <= {drawn.effort_cost for drawn in counts(plan, 0)}
    assert counts(plan, SHARP) == Counter({best: 400})


def test_target_by_policy_spreads_attacks_unless_optimal() -> None:
    weak, strong = make_target(max_hit_points=10), make_target(max_hit_points=40)
    attacker = make_target(side=Side.PARTY)
    assert target_by_policy(attacker, [strong, weak], Random(1)) is weak

    def pick(p: DecisionPolicy) -> int:
        attacker.policy = p
        return target_by_policy(attacker, [strong, weak], Random(1)).max_hit_points

    assert counts(pick, 1).keys() == {10, 40}
    assert counts(pick, SHARP) == Counter({10: 400})


def test_run_combat_seats_each_side_policy() -> None:
    agent, threat = make_target(side=Side.PARTY), replace(make_target(), attacks=(ZOMBIE_CLAWS,))
    agent.attacks = (BITE,)
    run_combat(Random(1), [agent], [threat], max_rounds=1, party_tactics=2.0, gm_tactics=7.0)
    assert (agent.policy.tactics, threat.policy.tactics) == (2.0, 7.0)


def test_optimal_tactics_reproduce_the_greedy_simulator_exactly() -> None:
    # Fingerprint of 60 generic-catalog combats: λ = ∞ must give the same outcomes, rounds and
    # damage, combat for combat. Recorded before rules.policy existed; re-recorded when the
    # Ataque Especial started splitting its +5s between test and damage (rulebook p. 24), and
    # when the occultist's hex rituals, Embaralhar and Sangue de Ferro came in (docs/adr/0017).
    # The GM's mercy at 0 (docs/adr/0019) seats no style and keeps the same digest.
    catalog = load_catalog(
        CONFIGS / "rules.yaml", CONFIGS / "generic_threats.yaml", CONFIGS / "encounters.yaml"
    )
    sampling = yaml.safe_load((CONFIGS / "encounters.yaml").read_text(encoding="utf-8"))
    rules = yaml.safe_load((CONFIGS / "rules.yaml").read_text(encoding="utf-8"))
    # The ratio range the digest was recorded with, so a sampling change (docs/adr/0020)
    # does not move a fingerprint of the simulator.
    settings = replace(
        parse_sampling_settings(sampling["sampling"], rules),
        challenge_ratio_by_nex=((5, (0.05, 1.5)),),
    )
    outcomes = []
    for seed in range(60):
        spec = sample_encounter(Random(seed), catalog, settings)
        spec = replace(spec, party_tactics=OPTIMAL, gm_tactics=OPTIMAL, gm_mercy=0.0)
        result = fight(Random(1000 + seed), catalog, spec)
        outcomes.append((result.tpk, result.rounds, result.agent_statuses, result.threat_damage))
    digest = hashlib.sha256(repr(outcomes).encode()).hexdigest()
    assert digest == "bdaa8b5f6dc90bfcfb3110d58ef82c7c1bc02c06d792207fe6525890b3fd3407"
