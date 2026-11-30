"""Each layer package is importable and documents its responsibility."""

import importlib
import subprocess
import sys

import pytest


@pytest.mark.parametrize(
    "module_name",
    [
        "ordem_tpk",
        "ordem_tpk.rules",
        "ordem_tpk.dataset",
        "ordem_tpk.model",
        "ordem_tpk.catalog",
        "ordem_tpk.demo",
        "ordem_tpk.sheets",
        "ordem_tpk.api",
    ],
)
def test_layer_package_documents_its_responsibility(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert module.__doc__


def test_serving_the_api_never_imports_mlflow() -> None:
    # MLflow belongs to the train dependency group; a demo machine may not have it.
    probe = "import sys, ordem_tpk.api.app; sys.exit('mlflow' in sys.modules)"
    assert subprocess.run([sys.executable, "-c", probe], check=False).returncode == 0
