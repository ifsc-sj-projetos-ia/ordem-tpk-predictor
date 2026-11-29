import math
from pathlib import Path

import pytest

from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.model.artifact_files import dump_object
from ordem_tpk.model.predictor import TpkPredictor
from tests.model.synthetic import synthetic_encounter_features

ENCOUNTERS = synthetic_encounter_features(40, seed=41)


def features_of(row: int) -> dict[str, float]:
    return {column: float(ENCOUNTERS[column].iloc[row]) for column in FEATURE_COLUMNS}


def test_prediction_gives_probabilities(small_predictor: TpkPredictor) -> None:
    prediction = small_predictor.predict(features_of(0))
    assert 0.0 <= prediction.p_tpk <= 1.0
    assert 0.0 <= prediction.p_any_death <= 1.0


def test_prediction_names_top_factors(small_predictor: TpkPredictor) -> None:
    factors = small_predictor.predict(features_of(1)).top_factors
    assert len(factors) == small_predictor.top_k
    assert {name for name, _ in factors} <= set(FEATURE_COLUMNS)


def test_harder_encounter_scores_higher_risk(small_predictor: TpkPredictor) -> None:
    easy = features_of(2) | {"challenge_to_nex_ratio": 0.3}
    hard = features_of(2) | {"challenge_to_nex_ratio": 1.8}
    assert small_predictor.predict(hard).p_tpk > small_predictor.predict(easy).p_tpk


def test_prediction_ignores_key_order(small_predictor: TpkPredictor) -> None:
    shuffled = dict(reversed(list(features_of(3).items())))
    assert small_predictor.predict(shuffled) == small_predictor.predict(features_of(3))


def test_missing_and_extra_keys_are_named(small_predictor: TpkPredictor) -> None:
    features = features_of(0)
    del features["nex_min"]
    features["rounds"] = 3.0
    with pytest.raises(ValueError, match=r"missing \['nex_min'\] and unexpected \['rounds'\]"):
        small_predictor.predict(features)


@pytest.mark.parametrize("value", [math.nan, math.inf, -math.inf])
def test_non_finite_values_are_named(small_predictor: TpkPredictor, value: float) -> None:
    features = features_of(0) | {"party_hit_points_min": value}
    with pytest.raises(ValueError, match=rf"'party_hit_points_min': -?{value!r}.*not finite"):
        small_predictor.predict(features)


def test_batch_probabilities_match_single_predictions(small_predictor: TpkPredictor) -> None:
    batch = small_predictor.probabilities(ENCOUNTERS.head(3))
    assert batch["tpk"][1] == pytest.approx(small_predictor.predict(features_of(1)).p_tpk)


def test_saved_predictor_loads_with_the_same_predictions(
    small_predictor: TpkPredictor, tmp_path: Path
) -> None:
    small_predictor.predict(features_of(0))  # builds the explainer, which must not be pickled
    small_predictor.save(tmp_path / "predictor.joblib")
    loaded = TpkPredictor.load(tmp_path / "predictor.joblib")
    assert loaded.predict(features_of(4)) == small_predictor.predict(features_of(4))


def test_loading_another_object_is_refused(tmp_path: Path) -> None:
    dump_object({"not": "a predictor"}, tmp_path / "other.joblib")
    with pytest.raises(TypeError, match="holds a dict, expected TpkPredictor"):
        TpkPredictor.load(tmp_path / "other.joblib")
