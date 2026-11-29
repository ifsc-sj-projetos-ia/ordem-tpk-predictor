"""Audit the coverage omit list: it names I/O adapters, never a way to skip a test."""

import tomllib
from pathlib import Path

ROOT = Path(__file__).parents[1]


def coverage_omit_list() -> list[str]:
    """Read ``[tool.coverage.run].omit`` from pyproject.toml.

    >>> isinstance(coverage_omit_list(), list)
    True
    """
    config = tomllib.loads((ROOT / "pyproject.toml").read_text())
    omitted: list[str] = config["tool"]["coverage"]["run"]["omit"]
    return omitted


def test_every_omitted_path_exists() -> None:
    missing = [entry for entry in coverage_omit_list() if not (ROOT / entry).exists()]
    assert missing == []


def test_rules_domain_is_never_omitted() -> None:
    in_rules = [entry for entry in coverage_omit_list() if "ordem_tpk/rules" in entry]
    assert in_rules == []


def test_omitted_files_declare_themselves_adapters() -> None:
    # An omitted file must say so in its module docstring, so the exemption is visible
    # to anyone reading the file, not only to someone reading pyproject.toml.
    undeclared = [
        entry
        for entry in coverage_omit_list()
        if "adapter" not in (ROOT / entry).read_text().split('"""')[1].lower()
    ]
    assert undeclared == []
