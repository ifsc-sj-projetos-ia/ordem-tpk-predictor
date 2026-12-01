"""scripts/evaluate_ood.py, loaded from its file since scripts/ is not a package."""

import importlib.util
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parents[1] / "scripts" / "evaluate_ood.py"
spec = importlib.util.spec_from_file_location("evaluate_ood", SCRIPT)
assert spec is not None
assert spec.loader is not None
evaluate_ood = importlib.util.module_from_spec(spec)
spec.loader.exec_module(evaluate_ood)


def test_keeps_only_the_approximated_threats_of_the_catalog() -> None:
    assert evaluate_ood.approximated_threat_ids({"angel", "not_a_threat"}) == ["angel"]


def test_generic_catalog_names_the_real_one_instead_of_missing_columns() -> None:
    # Regression: without livro/ the generic catalog left no rows, and the empty frame failed
    # in the model as "frame lacks columns [every feature]".
    with pytest.raises(ValueError, match="livro/creatures.yaml"):
        evaluate_ood.approximated_threat_ids({"not_a_threat"})
