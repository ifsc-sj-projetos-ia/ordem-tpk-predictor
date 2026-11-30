"""The GM's mercy (rules.gm_style, docs/adr/0019): target utility only, focus fire at 0."""

from pathlib import Path
from random import Random

import pytest
import yaml

from ordem_tpk.catalog.files import load_catalog
from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.generate import build_encounter
from ordem_tpk.dataset.sampling import EncounterSpec, sample_encounter
from ordem_tpk.dataset.settings import parse_sampling_settings
from ordem_tpk.rules.being import Being, Side
from ordem_tpk.rules.combat import run_combat, target_by_policy
from ordem_tpk.rules.gm_style import GmStyle
from ordem_tpk.rules.policy import DecisionPolicy
from ordem_tpk.rules.reactions import CombatReactions
from tests.rules.test_combat import FEEBLE_BLOW, HEAVY_BLOW, make_being


def agents() -> tuple[Being, Being]:
    frail = make_being("frail", Side.PARTY, FEEBLE_BLOW, max_hit_points=40)
    tank = make_being("tank", Side.PARTY, FEEBLE_BLOW, max_hit_points=40)
    frail.hit_points = 12
    return frail, tank


def merciful_ghoul(mercy: float) -> tuple[Being, GmStyle]:
    ghoul = make_being("ghoul", Side.THREATS, HEAVY_BLOW)
    ghoul.gm_style = GmStyle(mercy)
    return ghoul, ghoul.gm_style


@pytest.mark.parametrize("mercy", [0.0, -0.1, 1.5])
def test_gm_style_refuses_mercy_outside_its_range(mercy: float) -> None:
    with pytest.raises(ValueError, match="mercy must be a float in"):
        GmStyle(mercy)


def test_run_combat_refuses_gm_mercy_outside_zero_to_one() -> None:
    frail, tank = agents()
    with pytest.raises(ValueError, match="gm_mercy must be a float in"):
        run_combat(Random(1), [frail], [make_being("ghoul", Side.THREATS, HEAVY_BLOW)], gm_mercy=2)


def test_a_merciful_gm_spares_the_hurt_agent_a_ruthless_one_finishes() -> None:
    frail, tank = agents()
    ghoul, _ = merciful_ghoul(1.0)
    assert target_by_policy(ghoul, [frail, tank], Random(1)) is tank
    ghoul.gm_style = None
    assert target_by_policy(ghoul, [frail, tank], Random(1)) is frail


def test_spread_turns_the_next_threat_to_an_agent_not_attacked_this_round() -> None:
    frail, tank = agents()
    frail.hit_points = tank.hit_points = 40
    ghoul, style = merciful_ghoul(1.0)
    first = target_by_policy(ghoul, [frail, tank], Random(1))
    second = target_by_policy(ghoul, [frail, tank], Random(1))
    assert {first.name, second.name} == {"frail", "tank"}
    style.start_round()
    assert style.attacked == set()


def test_grudge_points_the_threat_at_whoever_hurt_it_most() -> None:
    frail, tank = agents()
    frail.hit_points = tank.hit_points = 40
    ghoul, style = merciful_ghoul(1.0)
    before = [ghoul.hit_points]
    ghoul.hit_points -= 7
    style.remember_hits(frail, [ghoul], before)
    style.remember_hits(tank, [ghoul], [ghoul.hit_points])  # tank did nothing
    assert style.hurt_by == {(id(ghoul), id(frail)): 7}
    utility = style.target_utility(ghoul, [frail, tank])
    assert utility[id(frail)] - utility[id(tank)] == pytest.approx(0.5 * 40)


def test_half_mercy_blends_focus_fire_with_the_mercy_terms() -> None:
    frail, tank = agents()
    utility = GmStyle(0.5).target_utility(merciful_ghoul(1.0)[0], [frail, tank])
    # focus: -12 vs -40; mercy terms in units of 40 HP: spread 1 - spare 1 = 0 vs spread 1.
    assert utility == {id(frail): -6.0, id(tank): -20.0 + 20.0}


def test_a_finite_precision_draws_the_merciful_target_by_softmax() -> None:
    frail, tank = agents()
    ghoul, style = merciful_ghoul(1.0)
    picks = set()
    for seed in range(60):
        ghoul.policy = DecisionPolicy(1.0, Random(seed))
        style.start_round()
        picks.add(target_by_policy(ghoul, [frail, tank], Random(1)).name)
    assert picks == {"frail", "tank"}


def test_run_combat_seats_one_shared_style_only_when_merciful() -> None:
    party = [make_being(f"agent{i}", Side.PARTY, FEEBLE_BLOW) for i in range(2)]
    threats = [make_being(f"ghoul{i}", Side.THREATS, FEEBLE_BLOW) for i in range(2)]
    run_combat(Random(1), party, threats, max_rounds=2, gm_mercy=0.5)
    style = threats[0].gm_style
    assert style is threats[1].gm_style
    assert style is not None
    assert style.mercy == 0.5
    run_combat(Random(1), party, threats, max_rounds=1)
    assert threats[0].gm_style is None


CONFIGS = Path(__file__).resolve().parents[2] / "configs"
SIMULATIONS = 10


def generic_fights() -> tuple[Catalog, list[EncounterSpec]]:
    catalog = load_catalog(
        CONFIGS / "rules.yaml", CONFIGS / "generic_threats.yaml", CONFIGS / "encounters.yaml"
    )
    sampling = yaml.safe_load((CONFIGS / "encounters.yaml").read_text(encoding="utf-8"))
    rules = yaml.safe_load((CONFIGS / "rules.yaml").read_text(encoding="utf-8"))
    settings = parse_sampling_settings(sampling["sampling"], rules)
    return catalog, [sample_encounter(Random(seed), catalog, settings) for seed in range(30)]


def tpk_rate(catalog: Catalog, specs: list[EncounterSpec], mercy: float) -> float:
    tpks = 0
    for index, spec in enumerate(specs):
        for simulation in range(SIMULATIONS):
            party, threats = build_encounter(catalog, spec)
            reactions = CombatReactions(catalog.reaction_rules, spec.surprise, catalog.care_rules)
            result = run_combat(
                Random(index * 1000 + simulation),
                [being for _, being in party],
                [being for _, being in threats],
                reactions=reactions,
                party_tactics=5.0,
                gm_tactics=5.0,
                gm_mercy=mercy,
            )
            tpks += result.tpk
    return tpks / (len(specs) * SIMULATIONS)


def test_more_mercy_never_raises_the_tpk_at_a_fixed_precision() -> None:
    # 30 sampled generic encounters x 10 seeded combats at λ = 5 each: mercy 0, 0.5 and 1.
    catalog, specs = generic_fights()
    rates = [tpk_rate(catalog, specs, mercy) for mercy in (0.0, 0.5, 1.0)]
    assert rates == sorted(rates, reverse=True), rates
    assert rates[0] - rates[-1] > 0.02, rates
