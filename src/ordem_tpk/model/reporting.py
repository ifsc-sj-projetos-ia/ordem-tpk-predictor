"""Turn a training report into a JSON-ready document and a plain-text metrics table."""

from dataclasses import asdict

from ordem_tpk.model.evaluation import ClassificationMetrics
from ordem_tpk.model.training import TrainingReport

TABLE_HEADER = ("label", "model", "ROC-AUC", "PR-AUC", "Brier", "log loss", "MAE vs MC", "MC sims")
COLUMN_WIDTHS = (16, 20, 8, 8, 8, 9, 10, 8)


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


def metric_cells(
    metrics: ClassificationMetrics, reference_error: float | None, simulations: float | None
) -> tuple[str, ...]:
    """The numeric cells of one table row, three decimals, '-' without a reference; the
    Monte Carlo combats the model is worth (E2) to one decimal.

    >>> metric_cells(metrics, None, None)[-2:]  # doctest: +SKIP
    ('-', '-')
    """
    error = "-" if reference_error is None else f"{reference_error:.3f}"
    worth = "-" if simulations is None else f"{simulations:.1f}"
    scores = (metrics.roc_auc, metrics.pr_auc, metrics.brier, metrics.log_loss)
    return (*(f"{score:.3f}" for score in scores), error, worth)


def metrics_table(report: TrainingReport) -> str:
    """One row per label and model: test metrics, Monte Carlo error and its E2 equivalent.

    >>> print(metrics_table(report))  # doctest: +SKIP
    label           model                ROC-AUC  PR-AUC ...
    """
    rows = [format_row(TABLE_HEADER)]
    for label, label_report in report.labels.items():
        errors, worth = label_report.reference_error, label_report.equivalent_simulations
        rows.extend(
            format_row((label, model, *metric_cells(metrics, errors.get(model), worth.get(model))))
            for model, metrics in label_report.test_metrics.items()
        )
    return "\n".join(rows)
