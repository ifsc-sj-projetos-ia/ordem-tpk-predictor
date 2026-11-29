"""The rules domain is the dataset's ground truth, so it must stay pure Python."""

import ast
from pathlib import Path

RULES_DIR = Path(__file__).parents[2] / "src" / "ordem_tpk" / "rules"
FORBIDDEN_ROOTS = frozenset({"numpy", "pandas", "sklearn", "scipy", "xgboost", "shap"})


def imported_roots(source: str) -> set[str]:
    """Return the top-level package of every import in ``source``.

    >>> sorted(imported_roots("import numpy as np\\nfrom pandas import DataFrame"))
    ['numpy', 'pandas']
    """
    roots: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".")[0] for alias in node.names)
        if isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            roots.add(node.module.split(".")[0])
    return roots


def test_imported_roots_reads_both_import_forms() -> None:
    assert imported_roots("import numpy.linalg\nfrom sklearn.svm import SVC") == {
        "numpy",
        "sklearn",
    }


def test_imported_roots_ignores_relative_imports() -> None:
    assert imported_roots("from . import dice") == set()


def test_rules_package_imports_no_third_party_numeric_libs() -> None:
    offenders = {
        path.name: imported_roots(path.read_text()) & FORBIDDEN_ROOTS
        for path in RULES_DIR.rglob("*.py")
    }
    assert {name: libs for name, libs in offenders.items() if libs} == {}
