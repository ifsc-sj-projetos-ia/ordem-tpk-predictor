import pytest

from ordem_tpk.dataset.schema import FEATURE_COLUMNS, TPK_RISK_DIRECTION
from ordem_tpk.model.columns import feature_matrix
from ordem_tpk.model.estimators import build_boosting
from ordem_tpk.model.explanation import BoostingExplainer, global_importance, top_contributions
from tests.model.synthetic import synthetic_dataset

DATASET = synthetic_dataset(n_encounters=150, combats_per_encounter=3, seed=21)
FEATURES = feature_matrix(DATASET)


@pytest.fixture(scope="module")
def explainer() -> BoostingExplainer:
    return BoostingExplainer(
        build_boosting(seed=0, risk_direction=TPK_RISK_DIRECTION).fit(FEATURES, DATASET["tpk"])
    )


def test_contributions_have_one_value_per_feature_and_row(explainer: BoostingExplainer) -> None:
    assert explainer.contributions(FEATURES.head(4)).shape == (4, len(FEATURE_COLUMNS))


def test_planted_ratio_dominates_global_importance(explainer: BoostingExplainer) -> None:
    assert next(iter(global_importance(explainer, FEATURES))) == "challenge_to_nex_ratio"


def test_global_importance_is_sorted_and_covers_every_feature(
    explainer: BoostingExplainer,
) -> None:
    importance = global_importance(explainer, FEATURES)
    assert set(importance) == set(FEATURE_COLUMNS)
    assert list(importance.values()) == sorted(importance.values(), reverse=True)


def test_dangerous_encounter_is_blamed_on_the_ratio(explainer: BoostingExplainer) -> None:
    deadliest = FEATURES.loc[[FEATURES["challenge_to_nex_ratio"].idxmax()]]
    (feature, contribution), *_ = top_contributions(explainer, deadliest, k=3)
    assert (feature, contribution > 0) == ("challenge_to_nex_ratio", True)


def test_top_contributions_return_k_largest_by_magnitude(explainer: BoostingExplainer) -> None:
    factors = top_contributions(explainer, FEATURES.head(1), k=4)
    magnitudes = [abs(value) for _, value in factors]
    assert len(factors) == 4
    assert magnitudes == sorted(magnitudes, reverse=True)


def test_top_contributions_need_exactly_one_row(explainer: BoostingExplainer) -> None:
    with pytest.raises(ValueError, match="got 2"):
        top_contributions(explainer, FEATURES.head(2), k=3)
