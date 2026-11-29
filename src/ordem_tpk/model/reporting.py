"""Turn a training report into a JSON-ready document and a plain-text metrics table."""

from dataclasses import asdict

from ordem_tpk.model.evaluation import ClassificationMetrics
from ordem_tpk.model.training import TrainingReport

TABLE_HEADER = ("label", "model", "ROC-AUC", "PR-AUC", "Brier", "log loss", "MAE vs MC")
COLUMN_WIDTHS = (16, 20, 8, 8, 8, 9, 10)


def report_document(report: TrainingReport) -> dict[str, object]:
    """Nested plain dicts and lists, ready for ``json.dumps``.

    >>> report_document(report)["test_encounters"]  # doctest: +SKIP
    400
    """
    return asdict(report)


def format_row(cells: tuple[str, ...]) -> str:
    """Left-align text columns and right-align numbers to the table widths.

    >>> format_row(("tpk", "rulebook", "0.700", "0.400", "0.180", "0.550", "-"))[:20]
    'tpk             rule'
    """
    labels = [cell.ljust(width) for cell, width in zip(cells[:2], COLUMN_WIDTHS, strict=False)]
    numbers = [cell.rjust(width) for cell, width in zip(cells[2:], COLUMN_WIDTHS[2:], strict=True)]
    return "".join(labels + numbers).rstrip()


def metric_cells(metrics: ClassificationMetrics, reference_error: float | None) -> tuple[str, ...]:
    """The numeric cells of one table row, three decimals, '-' without a reference.

    >>> metric_cells(metrics, None)[-1]  # doctest: +SKIP
    '-'
    """
    error = "-" if reference_error is None else f"{reference_error:.3f}"
    scores = (metrics.roc_auc, metrics.pr_auc, metrics.brier, metrics.log_loss)
    return (*(f"{score:.3f}" for score in scores), error)


def metrics_table(report: TrainingReport) -> str:
    """One row per label and model with the test metrics and the Monte Carlo error.

    >>> print(metrics_table(report))  # doctest: +SKIP
    label           model                ROC-AUC  PR-AUC ...
    """
    rows = [format_row(TABLE_HEADER)]
    for label, label_report in report.labels.items():
        rows.extend(
            format_row(
                (label, model, *metric_cells(metrics, label_report.reference_error.get(model)))
            )
            for model, metrics in label_report.test_metrics.items()
        )
    return "\n".join(rows)
