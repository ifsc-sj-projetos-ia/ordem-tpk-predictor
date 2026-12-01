"""Record a training run in the injected tracker: one parent run, one child run per model.

The parent holds the recipe (config, features, monotonic directions, catalog), the split
sizes, the dataset digests and the written files; each child holds one model's
hyperparameters and its test and Monte Carlo scores for both labels.
"""

from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

from ordem_tpk.dataset.schema import FEATURE_COLUMNS, RISK_DIRECTION_BY_LABEL
from ordem_tpk.model.estimators import ProbabilisticClassifier
from ordem_tpk.model.training import (
    MAIN_MODEL_NAME,
    LabelModels,
    TrainedSurrogate,
    TrainingConfig,
)
from ordem_tpk.tracking import Tracker, file_sha256, flatten_params

SCALAR_TYPES = (str, int, float, bool, type(None))


@dataclass(frozen=True)
class TrainingFiles:
    """What the run read and wrote, and which catalog the dataset was drawn from."""

    dataset: Path
    reference: Path | None
    catalog_source: str
    artifacts: Sequence[Path]


def recipe_params(config: TrainingConfig, files: TrainingFiles) -> dict[str, str]:
    """Config, feature list, monotonic directions per label and inputs, as flat params.

    >>> recipe_params(TrainingConfig(), files)["config.seed"]  # doctest: +SKIP
    '0'
    """
    return flatten_params(
        {
            "config": asdict(config),
            "features": ",".join(FEATURE_COLUMNS),
            "monotonic_cst": RISK_DIRECTION_BY_LABEL,
            "catalog_source": files.catalog_source,
            "dataset": files.dataset,
            "reference": files.reference,
        }
    )


def scalar_params(model: ProbabilisticClassifier) -> dict[str, object]:
    """The model's hyperparameters that read as values; nested estimators are left out.

    >>> scalar_params(build_logistic())["logisticregression__max_iter"]  # doctest: +SKIP
    1000
    """
    return {
        name: value
        for name, value in model.get_params().items()
        if isinstance(value, SCALAR_TYPES) or _is_scalar_list(value)
    }


def _is_scalar_list(value: object) -> bool:
    return isinstance(value, list | tuple) and all(isinstance(v, SCALAR_TYPES) for v in value)


def fitted_model(models: LabelModels, name: str) -> ProbabilisticClassifier:
    """The fitted model reported under ``name``: a candidate or the main booster."""
    return models.main.booster if name == MAIN_MODEL_NAME else models.candidates[name]


def model_metrics(trained: TrainedSurrogate, name: str) -> dict[str, float]:
    """Test metrics and Monte Carlo error of model ``name``, keyed ``<label>.<metric>``.

    >>> model_metrics(trained, "rulebook")["tpk.brier"]  # doctest: +SKIP
    0.18
    """
    metrics: dict[str, float] = {}
    for label, report in trained.report.labels.items():
        scores = report.test_metrics[name]
        metrics |= {
            f"{label}.roc_auc": scores.roc_auc,
            f"{label}.pr_auc": scores.pr_auc,
            f"{label}.brier": scores.brier,
            f"{label}.log_loss": scores.log_loss,
        }
        if name in report.reference_error:
            metrics[f"{label}.mae_vs_mc"] = report.reference_error[name]
            metrics[f"{label}.equivalent_simulations"] = report.equivalent_simulations[name]
    return metrics


def dataset_tags(files: TrainingFiles) -> dict[str, str]:
    """SHA-256 of the training set and, when given, of the reference set."""
    tags = {"dataset_sha256": file_sha256(files.dataset)}
    if files.reference is not None:
        tags["reference_sha256"] = file_sha256(files.reference)
    return tags


def log_model_run(tracker: Tracker, trained: TrainedSurrogate, name: str) -> None:
    """One child run: the model's hyperparameters per label and its scores."""
    params: Mapping[str, object] = {
        label: scalar_params(fitted_model(models, name))
        for label, models in trained.label_models.items()
    }
    with tracker.run(name):
        tracker.log_params(flatten_params(params))
        tracker.log_metrics(model_metrics(trained, name))


def log_training(
    tracker: Tracker, trained: TrainedSurrogate, config: TrainingConfig, files: TrainingFiles
) -> None:
    """Record one training in ``tracker``: parent run with the recipe, a child per model.

    >>> log_training(MlflowTracker("training"), trained, config, files)  # doctest: +SKIP
    """
    report = trained.report
    with tracker.run("train"):
        tracker.set_tags(dataset_tags(files))
        tracker.log_params(recipe_params(config, files))
        tracker.log_metrics(
            {
                "train_encounters": report.train_encounters,
                "test_encounters": report.test_encounters,
                "reference_encounters": report.reference_encounters,
                "reference_dropped": report.reference_dropped,
            }
        )
        for path in files.artifacts:
            tracker.log_artifact(path)
        for name in next(iter(report.labels.values())).test_metrics:
            log_model_run(tracker, trained, name)
