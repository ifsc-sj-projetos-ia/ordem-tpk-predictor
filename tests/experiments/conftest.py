"""Experiment fixtures on synthetic encounters with a planted risk, trained once per session."""

import pytest

from ordem_tpk.experiments.feature_sets import ABLATION_FEATURE_SETS
from ordem_tpk.experiments.protocols import (
    ExperimentInputs,
    StabilityResult,
    run_ablation,
    run_stability,
)
from ordem_tpk.experiments.runs import RunScore
from tests.model.conftest import SMALL_CONFIG
from tests.model.synthetic import synthetic_dataset, synthetic_reference

# Two of the six groups keep the suite fast; the full set runs in make experiments.
TEST_FEATURE_SETS = {
    name: ABLATION_FEATURE_SETS[name]
    for name in ("only_rulebook_ratio", "only_raw_party_threat_stats")
}


@pytest.fixture(scope="session")
def experiment_inputs() -> ExperimentInputs:
    return ExperimentInputs(
        combats=synthetic_dataset(n_encounters=160, combats_per_encounter=2, seed=71),
        reference=synthetic_reference(n_encounters=40, seed=72),
        config=SMALL_CONFIG,
    )


@pytest.fixture(scope="session")
def stability_result(experiment_inputs: ExperimentInputs) -> StabilityResult:
    return run_stability(experiment_inputs, [0, 1])


@pytest.fixture(scope="session")
def ablation_scores(experiment_inputs: ExperimentInputs) -> list[RunScore]:
    return run_ablation(experiment_inputs, TEST_FEATURE_SETS)
