import json
from dataclasses import replace

from ordem_tpk.model.reporting import metrics_table, report_document
from ordem_tpk.model.training import MAIN_MODEL_NAME, TrainedSurrogate, TrainingReport


def test_document_is_json_serialisable(small_training: TrainedSurrogate) -> None:
    document = json.loads(json.dumps(report_document(small_training.report)))
    tpk = document["labels"]["tpk"]
    assert set(tpk) == {
        "test_metrics",
        "reference_error",
        "best_params",
        "global_importance",
        "grid_search",
        "equivalent_simulations",
    }
    assert tpk["grid_search"][0]["params"] == tpk["best_params"]
    assert tpk["test_metrics"]["rulebook"]["calibration"][0]["count"] > 0


def test_table_has_header_and_a_row_per_label_and_model(
    small_training: TrainedSurrogate,
) -> None:
    lines = metrics_table(small_training.report).splitlines()
    assert lines[0].startswith("label")
    assert len(lines) == 1 + 2 * 4
    assert any(line.startswith("tpk") and MAIN_MODEL_NAME in line for line in lines)


def test_table_marks_missing_reference_error(small_training: TrainedSurrogate) -> None:
    tpk = small_training.report.labels["tpk"]
    without_reference = TrainingReport(
        train_encounters=1,
        test_encounters=1,
        labels={"tpk": replace(tpk, reference_error={}, equivalent_simulations={})},
    )
    assert all(line.endswith("-") for line in metrics_table(without_reference).splitlines()[1:])
