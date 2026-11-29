"""Each layer package is importable and documents its responsibility."""

import importlib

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
        "ordem_tpk.presentation",
        "ordem_tpk.sheets",
        "ordem_tpk.api",
    ],
)
def test_layer_package_documents_its_responsibility(module_name: str) -> None:
    module = importlib.import_module(module_name)
    assert module.__doc__
