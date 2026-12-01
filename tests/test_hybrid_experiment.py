"""scripts/hybrid_experiment.py, loaded from its file since scripts/ is not a package."""

import importlib.util
from pathlib import Path

import pytest

from ordem_tpk.dataset.generate import GenerationJob
from tests.tiny_catalog import tiny_catalog, tiny_settings

SCRIPT = Path(__file__).parents[1] / "scripts" / "hybrid_experiment.py"
spec = importlib.util.spec_from_file_location("hybrid_experiment", SCRIPT)
assert spec is not None
assert spec.loader is not None
hybrid_experiment = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hybrid_experiment)


def test_quick_fraction_uses_only_the_first_k_combats() -> None:
    fractions = hybrid_experiment.quick_fractions([([1, 0, 1, 1], [1, 1, 1, 1])], 2)
    assert fractions.iloc[0].tolist() == [0.5, 1.0]


def test_blend_weight_recovers_the_mix_that_fits_the_labels() -> None:
    model, quick = [0.2, 0.8, 0.4], [0.0, 1.0, 1.0]
    labels = [0.3 * m + 0.7 * q for m, q in zip(model, quick, strict=True)]
    assert hybrid_experiment.optimal_blend_weight(model, quick, labels) == pytest.approx(0.3)


def test_blend_weight_falls_back_to_the_model_when_both_agree() -> None:
    assert hybrid_experiment.optimal_blend_weight([0.4], [0.4], [1]) == 1.0


def test_quick_combats_are_reproducible_from_the_encounter_index() -> None:
    job = GenerationJob(tiny_catalog(), tiny_settings(), 11)
    quick = [hybrid_experiment.quick_outcomes(job, 8, index) for index in range(4)]
    assert quick == [hybrid_experiment.quick_outcomes(job, 8, index) for index in range(4)]
    assert all(len(tpk) == len(death) == 8 for tpk, death in quick)


def test_quick_seeds_stay_clear_of_the_reference_and_budget_runs() -> None:
    # No leakage: reference runs use seeds 0-499 and E2's fresh runs 10,000 onwards.
    assert 10_000 + max(hybrid_experiment.K_VALUES) * 1000 < hybrid_experiment.QUICK_SEED_OFFSET
