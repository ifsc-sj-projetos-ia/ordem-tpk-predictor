"""One more threat never makes an encounter look safer (docs/adr/0015).

Over seeded encounters of the project's generic catalog: adding a threat moves no feature
against its monotonic sign, so the constrained model's P(TPK) cannot drop, and the
simulator itself does not get easier beyond its sampling noise.
"""

import math
from dataclasses import replace
from random import Random

import pytest
import yaml

from ordem_tpk.dataset.generate import spec_features
from ordem_tpk.dataset.sampling import EncounterSpec, sample_encounter
from ordem_tpk.dataset.schema import TPK_RISK_DIRECTION
from ordem_tpk.dataset.settings import parse_sampling_settings
from ordem_tpk.demo.simulation import estimate_by_simulation
from ordem_tpk.model.predictor import TpkPredictor
from tests.project_trails import CATALOG, CONFIGS


def _settings_doc(name: str) -> dict[str, object]:
    loaded: dict[str, object] = yaml.safe_load((CONFIGS / name).read_text(encoding="utf-8"))
    return loaded


SETTINGS = parse_sampling_settings(
    _settings_doc("encounters.yaml")["sampling"],  # type: ignore[arg-type]
    _settings_doc("rules.yaml"),
)
THREAT_IDS = sorted(CATALOG.threats)


def with_one_more_threat(seed: int) -> tuple[EncounterSpec, EncounterSpec]:
    """A sampled encounter and the same one with a random catalog threat added."""
    rng = Random(seed)
    spec = sample_encounter(rng, CATALOG, SETTINGS)
    return spec, replace(spec, threat_ids=(*spec.threat_ids, rng.choice(THREAT_IDS)))


PAIRS = [with_one_more_threat(seed) for seed in range(120)]


def against_its_sign(before: dict[str, float], after: dict[str, float]) -> list[str]:
    return [
        column
        for column, sign in TPK_RISK_DIRECTION.items()
        if sign * (after[column] - before[column]) < -1e-9
    ]


@pytest.mark.parametrize(("spec", "harder"), PAIRS)
def test_no_feature_moves_against_its_sign(spec: EncounterSpec, harder: EncounterSpec) -> None:
    before, after = spec_features(CATALOG, spec), spec_features(CATALOG, harder)
    assert against_its_sign(before, after) == [], (spec.threat_ids, harder.threat_ids[-1])


def test_the_constrained_model_never_lowers_tpk(small_predictor: TpkPredictor) -> None:
    drops = []
    for spec, harder in PAIRS:
        before = small_predictor.predict(spec_features(CATALOG, spec)).p_tpk
        after = small_predictor.predict(spec_features(CATALOG, harder)).p_tpk
        if after < before - 1e-12:
            drops.append((spec.threat_ids, harder.threat_ids[-1], before, after))
    assert drops == []


MC_SIMULATIONS = 60


@pytest.mark.parametrize(("spec", "harder"), PAIRS[:6])
def test_the_simulator_gets_no_easier_beyond_noise(
    spec: EncounterSpec, harder: EncounterSpec
) -> None:
    before = estimate_by_simulation(CATALOG, spec, MC_SIMULATIONS, seed=7).p_tpk
    after = estimate_by_simulation(CATALOG, harder, MC_SIMULATIONS, seed=7).p_tpk
    middle = (before + after) / 2
    # Three standard errors of the difference of two independent estimates.
    noise = 3 * math.sqrt(2 * middle * (1 - middle) / MC_SIMULATIONS)
    assert after >= before - noise - 1e-9
