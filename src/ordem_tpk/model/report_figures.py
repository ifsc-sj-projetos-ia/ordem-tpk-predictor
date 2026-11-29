"""Matplotlib adapter: draws the report figures and writes them as PNG files.

Kept thin and out of coverage (see pyproject.toml); the numbers it plots come from the
covered training report. It builds ``Figure`` objects directly, never pyplot, so it needs
no display and no GUI backend on whatever machine runs it.
"""

from pathlib import Path

from matplotlib.figure import Figure

from ordem_tpk.model.training import TrainingReport

LABEL_TITLES = {"tpk": "TPK", "any_agent_death": "Morte de algum agente"}


def save_figure(figure: Figure, path: Path) -> None:
    """Write ``figure`` as a PNG, creating parent folders."""
    path.parent.mkdir(parents=True, exist_ok=True)
    figure.savefig(path, dpi=150, bbox_inches="tight")


def save_calibration_curves(report: TrainingReport, path: Path) -> None:
    """One panel per label: observed rate against mean predicted probability, per model.

    >>> save_calibration_curves(report, Path("reports/figures/calibration.png"))  # doctest: +SKIP
    """
    figure = Figure(figsize=(5 * len(report.labels), 4.5))
    axes = figure.subplots(1, len(report.labels), squeeze=False)[0]
    for ax, (label, label_report) in zip(axes, report.labels.items(), strict=True):
        ax.plot([0, 1], [0, 1], linestyle=":", color="gray", label="calibração perfeita")
        for model, metrics in label_report.test_metrics.items():
            predicted = [bin_.mean_predicted for bin_ in metrics.calibration]
            observed = [bin_.observed_rate for bin_ in metrics.calibration]
            ax.plot(predicted, observed, marker="o", label=model)
        ax.set(
            title=LABEL_TITLES.get(label, label),
            xlabel="probabilidade prevista",
            ylabel="frequência observada",
            xlim=(0, 1),
            ylim=(0, 1),
        )
        ax.legend(loc="upper left", fontsize="small")
    save_figure(figure, path)


def save_shap_importance(importance: dict[str, float], title: str, path: Path) -> None:
    """Horizontal bars of mean |SHAP| per feature, the most important on top.

    >>> save_shap_importance(ranking, "TPK", Path("reports/shap.png"))  # doctest: +SKIP
    """
    names = list(importance)[::-1]
    figure = Figure(figsize=(7, 0.3 * len(names) + 1.2))
    ax = figure.subplots()
    ax.barh(names, [importance[name] for name in names], color="#3b6ea5")
    ax.set(title=f"Importância SHAP global: {title}", xlabel="média de |SHAP| (log-odds)")
    save_figure(figure, path)


def save_report_figures(report: TrainingReport, figures_dir: Path) -> list[Path]:
    """Write the calibration curves and one SHAP bar chart per label; return the paths."""
    calibration_path = figures_dir / "calibration_curves.png"
    save_calibration_curves(report, calibration_path)
    written = [calibration_path]
    for label, label_report in report.labels.items():
        shap_path = figures_dir / f"shap_importance_{label}.png"
        save_shap_importance(
            label_report.global_importance, LABEL_TITLES.get(label, label), shap_path
        )
        written.append(shap_path)
    return written
