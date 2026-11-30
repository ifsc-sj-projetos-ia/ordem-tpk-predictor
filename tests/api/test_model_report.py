"""GET /api/model over hand-written reports: blocks, labels and what a missing part leaves out."""

from typing import Any

from tests.api.fixtures import client


def metrics_report() -> dict[str, Any]:
    def scores(roc_auc: float, brier: float) -> dict[str, Any]:
        calibration = [{"mean_predicted": 0.1, "observed_rate": 0.05, "count": 40}]
        return {"roc_auc": roc_auc, "brier": brier, "pr_auc": 0.5, "calibration": calibration}

    tpk = {
        "test_metrics": {
            "rulebook": scores(0.78, 0.20),
            "boosting_calibrated": scores(0.97, 0.07),
        },
        "reference_error": {"boosting_calibrated": 0.05},
        "global_importance": {"rounds_for_threats_to_drop_party": 1.9, "mystery": 0.1},
    }
    return {"train_encounters": 400, "test_encounters": 100, "labels": {"tpk": tpk}}


def experiments_summary() -> dict[str, Any]:
    runs = [
        (1000, 0, "boosting_calibrated", 0.9),
        (1000, 1, "boosting_calibrated", 1.0),
        (1000, 0, "logistic", 0.94),
        (1000, 0, "random_forest", 0.90),
        (500, 0, "logistic", 0.91),
    ]
    return {
        "learning_curve": [
            {"train_rows": rows, "seed": seed, "model": model, "roc_auc": auc}
            for rows, seed, model, auc in runs
        ]
    }


def test_model_view_has_every_block_with_portuguese_labels() -> None:
    api = client(metrics=metrics_report(), experiments=experiments_summary())
    body = api.get("/api/model").json()
    assert body["trained_on"] == {"train_encounters": 400, "test_encounters": 100}
    assert body["metrics"] == [
        {"model": "rulebook", "label": "Regra do livro", "roc_auc": 0.78, "brier": 0.20},
        {
            "model": "boosting_calibrated",
            "label": "Gradient Boosting",
            "roc_auc": 0.97,
            "brier": 0.07,
            "mae_vs_mc": 0.05,
        },
    ]
    assert body["calibration"]["rulebook"] == [{"predicted": 0.1, "observed": 0.05, "count": 40}]
    assert body["importance"] == [
        {
            "feature": "rounds_for_threats_to_drop_party",
            "label": "Rodadas para as ameaças derrubarem o grupo",
            "value": 1.9,
        },
        {"feature": "mystery", "label": "mystery", "value": 0.1},
    ]
    assert body["learning_curve"] == [
        {"rows": 500, "logistic": 0.91},
        {"rows": 1000, "model": 0.95, "logistic": 0.94},
    ]


def test_missing_reports_leave_every_block_out() -> None:
    assert client().get("/api/model").json() == {}


def test_report_from_an_older_run_keeps_the_blocks_it_has() -> None:
    old = metrics_report()
    del old["labels"]["tpk"]["global_importance"]
    body = client(metrics=old, experiments={"stability": {}}).get("/api/model").json()
    assert set(body) == {"trained_on", "metrics", "calibration"}
