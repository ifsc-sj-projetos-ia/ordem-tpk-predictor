"""The tracking helpers: flat params, numeric leaves, file digests and provenance tags."""

import hashlib
from enum import Enum
from pathlib import Path

from ordem_tpk.tracking import (
    GitState,
    file_sha256,
    files_sha256,
    flatten_params,
    numeric_leaves,
    provenance_tags,
)


class Color(Enum):
    RED = "red"


def test_nested_settings_become_dotted_text_params() -> None:
    flat = flatten_params({"boundary": {"band": 0.5, "off": None}, Color.RED: (1, 2), 7: True})
    assert flat == {"boundary.band": "0.5", "boundary.off": "None", "red": "(1, 2)", "7": "True"}


def test_sets_are_logged_in_sorted_order() -> None:
    assert flatten_params({"excluded": frozenset({"b", "a"})}) == {"excluded": "['a', 'b']"}


def test_numeric_leaves_skip_text_and_flags() -> None:
    leaves = numeric_leaves({"a": {"b": 1, "c": "x", "d": False}, "e": [1], "f": float("inf")})
    assert leaves == {"a.b": 1.0, "f": float("inf")}


def test_file_digest_matches_sha256sum(tmp_path: Path) -> None:
    path = tmp_path / "rows.parquet"
    path.write_bytes(b"rows")
    assert file_sha256(path) == hashlib.sha256(b"rows").hexdigest()


def write_tree(root: Path, rule: str) -> None:
    (root / "configs" / "__pycache__").mkdir(parents=True)
    (root / "configs" / "rules.yaml").write_text(rule)
    (root / "configs" / "__pycache__" / "x.pyc").write_text("cache")
    (root / "src" / "ordem_tpk" / "rules").mkdir(parents=True)
    (root / "src" / "ordem_tpk" / "rules" / "dice.py").write_text("roll")


def test_simulator_version_changes_with_a_rule_only(tmp_path: Path) -> None:
    first, second = tmp_path / "a", tmp_path / "b"
    write_tree(first, "dc: 10")
    write_tree(second, "dc: 10")
    (second / "configs" / "__pycache__" / "x.pyc").write_text("other cache")
    git = GitState("abc", dirty=False)
    assert provenance_tags(first, git) == provenance_tags(second, git)
    (second / "configs" / "rules.yaml").write_text("dc: 12")
    assert provenance_tags(first, git) != provenance_tags(second, git)


def test_provenance_tags_carry_commit_and_dirty_flag(tmp_path: Path) -> None:
    write_tree(tmp_path, "dc: 10")
    tags = provenance_tags(tmp_path, GitState("abc", dirty=True))
    assert (tags["git_commit"], tags["git_dirty"]) == ("abc", "true")


def test_a_single_file_is_hashed_too(tmp_path: Path) -> None:
    (tmp_path / "a.yaml").write_text("x")
    assert files_sha256([tmp_path / "a.yaml"], tmp_path) != files_sha256([], tmp_path)
