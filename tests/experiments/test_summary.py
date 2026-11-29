import json

import pytest

from ordem_tpk.experiments.protocols import StabilityResult
from ordem_tpk.experiments.runs import RunScore
from ordem_tpk.experiments.summary import (
    mean_rank_correlation,
    rank_correlation,
    scores_table,
    seed_spread,
    spread_table,
    summary_document,
    summary_markdown,
    top_features,
)


def score(model: str, seed: int, roc_auc: float) -> RunScore:
    return RunScore(
        experiment="stability",
        variant=f"seed {seed}",
        seed=seed,
        train_rows=100,
        model=model,
        roc_auc=roc_auc,
        pr_auc=0.5,
        brier=0.1,
        log_loss=0.3,
        reference_mae=0.05,
    )


def fixed_stability() -> StabilityResult:
    return StabilityResult(
        scores=[score("logistic", 0, 0.90), score("logistic", 1, 0.94)],
        importance_by_seed={0: {"a": 2.0, "b": 1.0}, 1: {"a": 3.0, "b": 0.5}},
    )


def test_scores_table_has_one_row_per_score() -> None:
    table = scores_table([score("logistic", 0, 0.9123)])
    assert (
        table.splitlines()[-1]
        == "| seed 0 | logistic | 100 | 0.912 | 0.500 | 0.100 | 0.300 | 0.050 |"
    )


def test_seed_spread_gives_mean_and_population_std() -> None:
    spread = seed_spread(fixed_stability().scores)
    assert spread["logistic"]["roc_auc"]["mean"] == pytest.approx(0.92)
    assert spread["logistic"]["roc_auc"]["std"] == pytest.approx(0.02)


def test_spread_table_shows_mean_and_std() -> None:
    table = spread_table(seed_spread(fixed_stability().scores))
    assert "0.920 ± 0.020" in table


def test_rank_correlation_of_reversed_rankings_is_minus_one() -> None:
    assert rank_correlation({"a": 1.0, "b": 2.0, "c": 3.0}, {"a": 3.0, "b": 2.0, "c": 1.0}) == (
        pytest.approx(-1.0)
    )


def test_rank_correlation_needs_the_same_features() -> None:
    with pytest.raises(ValueError, match=r"\['c'\]"):
        rank_correlation({"a": 1.0, "b": 2.0}, {"a": 1.0, "b": 2.0, "c": 0.0})


def test_mean_rank_correlation_needs_two_seeds() -> None:
    with pytest.raises(ValueError, match="got 1"):
        mean_rank_correlation({0: {"a": 1.0, "b": 2.0}})


def test_top_features_are_largest_first() -> None:
    assert top_features({"a": 1.0, "b": 3.0, "c": 2.0}, k=2) == ["b", "c"]


def test_summary_markdown_has_every_section() -> None:
    text = summary_markdown([], [], fixed_stability())
    for heading in ("## Curva de aprendizado", "## Ablação de features", "## Estabilidade"):
        assert heading in text
    assert "semente 1: a, b" in text
    assert "Spearman média entre as ordens SHAP: 1.000" in text


def test_summary_document_is_json_ready() -> None:
    document = summary_document([score("logistic", 0, 0.9)], [], fixed_stability())
    decoded = json.loads(json.dumps(document))
    assert decoded["learning_curve"][0]["model"] == "logistic"
    assert decoded["stability"]["mean_rank_correlation"] == pytest.approx(1.0)
