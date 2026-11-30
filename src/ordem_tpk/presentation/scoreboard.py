"""The closing evidence: the trained model against the rulebook rule, from reports/metrics.json.

Reads the parsed JSON document that scripts/train_model.py writes. Row names describe what
each number means for the GM; the metric's usual name stays in parentheses for readers who know it.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from ordem_tpk.demo.formatting import format_count, format_decimal

RULEBOOK_KEY = "rulebook"
MAIN_MODEL_KEY = "boosting_calibrated"
COLUMN_TITLES = ("Medida (rótulo TPK)", "Regra do livro (p. 177)", "Modelo treinado")
NOT_AVAILABLE = "—"


@dataclass(frozen=True)
class Scoreboard:
    """Rows of the closing table and the sentence saying what it was measured on."""

    columns: tuple[str, ...]
    rows: tuple[tuple[str, str, str], ...]
    caption: str


def build_scoreboard(metrics: Mapping[str, Any]) -> Scoreboard:
    """The rulebook-versus-model table of the TPK label; KeyError if the report lacks it.

    ``build_scoreboard(json.loads(Path("reports/metrics.json").read_text())).rows[0]``
    """
    label_report = metrics["labels"]["tpk"]
    tests = label_report["test_metrics"]
    errors = label_report.get("reference_error", {})
    rulebook, model = tests[RULEBOOK_KEY], tests[MAIN_MODEL_KEY]
    rows = (
        (
            "Separa encontros perigosos de seguros (AUC; 1 é perfeito)",
            format_decimal(rulebook["roc_auc"]),
            format_decimal(model["roc_auc"]),
        ),
        (
            "Erro das probabilidades (Brier; 0 é perfeito)",
            format_decimal(rulebook["brier"], 3),
            format_decimal(model["brier"], 3),
        ),
        (
            "Erro médio contra o simulador (em pontos percentuais)",
            _points(errors.get(RULEBOOK_KEY)),
            _points(errors.get(MAIN_MODEL_KEY)),
        ),
    )
    count = format_count(int(metrics["test_encounters"]))
    # test_encounters counts distinct feature vectors (the split groups repeated encounters),
    # not combats, so the caption says encounters.
    caption = f"Medido em {count} encontros que o modelo não viu no treino."
    return Scoreboard(COLUMN_TITLES, rows, caption)


def _points(error: float | None) -> str:
    if error is None:
        return NOT_AVAILABLE
    return f"{format_decimal(error * 100, 1)} p.p."
