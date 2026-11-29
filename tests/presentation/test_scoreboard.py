from typing import Any

import pytest

from ordem_tpk.presentation.scoreboard import build_scoreboard


def metrics_report(with_reference: bool = True) -> dict[str, Any]:
    tests = {
        "rulebook": {"roc_auc": 0.7728, "brier": 0.20614},
        "boosting_calibrated": {"roc_auc": 0.9671, "brier": 0.07138},
    }
    label: dict[str, Any] = {"test_metrics": tests}
    if with_reference:
        label["reference_error"] = {"rulebook": 0.33805, "boosting_calibrated": 0.05408}
    return {"test_encounters": 9932, "labels": {"tpk": label}}


def test_table_sets_rulebook_beside_model() -> None:
    board = build_scoreboard(metrics_report())
    assert board.columns == ("Medida (rótulo TPK)", "Regra do livro (p. 177)", "Modelo treinado")
    assert [cells[1:] for cells in board.rows] == [
        ("0,77", "0,97"),
        ("0,206", "0,071"),
        ("33,8 p.p.", "5,4 p.p."),
    ]
    assert board.caption == "Medido em 9.932 combates simulados que o modelo não viu no treino."


def test_missing_reference_set_shows_dashes() -> None:
    board = build_scoreboard(metrics_report(with_reference=False))
    assert board.rows[2][1:] == ("—", "—")


def test_report_without_the_tpk_label_raises() -> None:
    with pytest.raises(KeyError):
        build_scoreboard({"labels": {}})
