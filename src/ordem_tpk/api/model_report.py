"""GET /api/model: what the trained model learned and how it scores, from the stored reports.

Reads the parsed reports/metrics.json (scripts/train_model.py) and
reports/experiments/summary.json (scripts/run_experiments.py) of the active catalog. Each block
comes from one part of one report; a missing file, or a report from an older run that lacks
that part, leaves the block out instead of failing the whole screen.
"""

from collections import defaultdict
from collections.abc import Callable, Mapping
from statistics import mean
from typing import Any

from ordem_tpk.api import schemas
from ordem_tpk.demo.labels import FEATURE_LABELS, MODEL_LABELS, label

# ordem_tpk.model.training.MAIN_MODEL_NAME, not imported so the API starts without sklearn.
MAIN_MODEL_KEY = "boosting_calibrated"
# The label the statistics screen describes; the any-death model is a secondary output.
REPORTED_LABEL = "tpk"
# Experiment model name -> key of a learning-curve point (docs/api.md).
CURVE_KEYS: Mapping[str, str] = {MAIN_MODEL_KEY: "model", "logistic": "logistic"}


def model_view(
    metrics: Mapping[str, Any] | None, experiments: Mapping[str, Any] | None
) -> schemas.ModelView:
    """Every block whose report part exists.

    ``model_view(json.loads(Path("reports/metrics.json").read_text()), None).metrics[0].label``
    """
    return schemas.ModelView(
        trained_on=report_block(trained_on, metrics),
        metrics=report_block(model_metrics, metrics),
        calibration=report_block(calibration, metrics),
        importance=report_block(importance, metrics),
        learning_curve=report_block(learning_curve, experiments),
    )


def report_block[T](
    build: Callable[[Mapping[str, Any]], T], report: Mapping[str, Any] | None
) -> T | None:
    """``build(report)``, or None when the report is missing or lacks what ``build`` reads.

    >>> report_block(lambda report: report["a"], {"b": 1}) is None
    True
    """
    if report is None:
        return None
    try:
        return build(report)
    except (KeyError, TypeError, ValueError):
        return None


def trained_on(metrics: Mapping[str, Any]) -> schemas.TrainedOn:
    """How many encounters the model was fit on and tested on."""
    return schemas.TrainedOn(
        train_encounters=int(metrics["train_encounters"]),
        test_encounters=int(metrics["test_encounters"]),
    )


def model_metrics(metrics: Mapping[str, Any]) -> list[schemas.ModelMetrics]:
    """Test scores of every model in the report, in the report's order (rulebook first)."""
    report = metrics["labels"][REPORTED_LABEL]
    errors = report.get("reference_error", {})
    return [
        schemas.ModelMetrics(
            model=name,
            label=label(MODEL_LABELS, name),
            roc_auc=scores["roc_auc"],
            brier=scores["brier"],
            mae_vs_mc=errors.get(name),
        )
        for name, scores in report["test_metrics"].items()
    ]


def calibration(metrics: Mapping[str, Any]) -> dict[str, list[schemas.CalibrationBin]]:
    """Predicted against observed TPK rate per bin of each model, as training stored them."""
    tests = metrics["labels"][REPORTED_LABEL]["test_metrics"]
    return {
        name: [
            schemas.CalibrationBin(
                predicted=bin_["mean_predicted"],
                observed=bin_["observed_rate"],
                count=bin_["count"],
            )
            for bin_ in scores["calibration"]
        ]
        for name, scores in tests.items()
    }


def importance(metrics: Mapping[str, Any]) -> list[schemas.Importance]:
    """Mean |SHAP| per feature over the test set, most important first."""
    ranked = metrics["labels"][REPORTED_LABEL]["global_importance"]
    return [
        schemas.Importance(feature=name, label=label(FEATURE_LABELS, name), value=value)
        for name, value in ranked.items()
    ]


def learning_curve(experiments: Mapping[str, Any]) -> list[schemas.LearningPoint]:
    """ROC-AUC by training-set size, averaged over seeds, smallest size first."""
    scores: defaultdict[int, defaultdict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for run in experiments["learning_curve"]:
        key = CURVE_KEYS.get(run["model"])
        if key is not None:
            scores[int(run["train_rows"])][key].append(run["roc_auc"])
    return [
        schemas.LearningPoint(rows=rows, **{key: mean(values) for key, values in by_key.items()})
        for rows, by_key in sorted(scores.items())
    ]
