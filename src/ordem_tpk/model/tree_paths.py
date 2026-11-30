"""The route one encounter takes down a few of the booster's own trees, for the page to draw.

Each fitted tree is a ``TreePredictor`` whose ``nodes`` array holds, per split, the feature
column and the raw-valued threshold (``num_threshold``, already mapped back from the bins):
a value at or below it goes left. A leaf's ``value`` is the log-odds that tree adds, with the
learning rate already applied, so the baseline plus every leaf on the way is the booster's
``decision_function``.
"""

import math
from dataclasses import dataclass

import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier

from ordem_tpk.model.trajectory import stage_marks

# The first tree, one from the middle and the last: enough to show the route, quick to watch.
DEFAULT_PATH_TREES = 3


@dataclass(frozen=True)
class PathStep:
    """One split on the way down: the feature asked, its threshold, and the side taken."""

    feature: str
    threshold: float
    went_left: bool


@dataclass(frozen=True)
class TreePath:
    """The encounter's route down tree number ``tree`` (1-based) and the leaf it lands on."""

    tree: int
    steps: list[PathStep]
    leaf_value: float


def tree_path(booster: HistGradientBoostingClassifier, row: pd.DataFrame, tree: int) -> TreePath:
    """Walk the first row of ``row`` (the booster's feature matrix) down tree ``tree`` (1-based).

    shortcut: numeric splits only, as every feature of this model is numeric; categorical
    splits (bitsets) would need ``is_categorical`` handled if a categorical feature lands.
    ``tree_path(booster, row, 1).steps[-1].went_left`` says where the last split sent it.
    """
    nodes = booster._predictors[tree - 1][0].nodes  # noqa: SLF001 - sklearn keeps no public view
    values = row.to_numpy(dtype=float)[0]
    steps: list[PathStep] = []
    node = nodes[0]
    while not node["is_leaf"]:
        value = values[node["feature_idx"]]
        left = (
            bool(node["missing_go_to_left"])
            if math.isnan(value)
            else value <= node["num_threshold"]
        )
        steps.append(
            PathStep(str(row.columns[node["feature_idx"]]), float(node["num_threshold"]), left)
        )
        node = nodes[node["left"] if left else node["right"]]
    return TreePath(tree, steps, float(node["value"]))


def sampled_tree_paths(
    booster: HistGradientBoostingClassifier, row: pd.DataFrame, trees: int = DEFAULT_PATH_TREES
) -> list[TreePath]:
    """The routes down ``trees`` trees spread evenly from the first to the last.

    ``[path.tree for path in sampled_tree_paths(booster, row)] == [1, 150, 300]``
    """
    return [tree_path(booster, row, mark) for mark in stage_marks(booster.n_iter_, trees)]
