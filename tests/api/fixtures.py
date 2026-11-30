"""A tiny ApiContext for the API tests: tiny catalog, fake predictors, no files read."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from ordem_tpk.api.app import create_app
from ordem_tpk.api.context import ApiContext
from ordem_tpk.demo.risk import PredictorStatus
from ordem_tpk.demo.sources import CatalogSource, DemoContext
from ordem_tpk.model.tree_paths import PathStep, TreePath
from ordem_tpk.sheets.presets import parse_party_presets, parse_scenario_presets
from tests.sheets.preset_docs import CREATION, party_doc, scenario_doc
from tests.tiny_catalog import tiny_catalog, tiny_settings

SOURCE = CatalogSource(Path("r"), Path("t"), Path("e"), is_real=False)
DEMO = DemoContext(
    SOURCE,
    tiny_catalog(),
    tiny_settings(focus_attribute_by_class={"occultist": "presence"}),
    {"zombie": "Zumbi"},
)
WIDE_REGION = {"threat_count": (1.0, 12.0)}

AGENT: dict[str, Any] = {
    "name": "Ana",
    "class": "combatant",
    "nex": 5,
    "attributes": CREATION,
    "grades": {"melee": 5},
    "weapon": "sword",
    "protection": "light",
}
ENCOUNTER: dict[str, Any] = {"party": [AGENT], "threats": [{"id": "zombie", "count": 1}]}


@dataclass(frozen=True)
class FixedEstimate:
    p_tpk: float
    p_any_death: float
    contributions: Sequence[tuple[str, float]] = field(default_factory=list)
    base_log_odds: float = -1.0
    raw_p_tpk: float = 0.4

    @property
    def top_factors(self) -> Sequence[tuple[str, float]]:
        return self.contributions[:2]


class FixedPredictor:
    """A model that always answers ``p_tpk`` and weighs the threats' strongest VD.

    ``ood`` is its fixed out-of-distribution score; None is an artifact without the detector.
    """

    def __init__(self, p_tpk: float, ood: float | None = None) -> None:
        self.p_tpk = p_tpk
        self.ood = ood

    def predict(self, features: Mapping[str, float]) -> FixedEstimate:
        factors = [("challenge_value_max", 1.2), ("party_size", -0.3), ("nex_min", 0.1)]
        return FixedEstimate(self.p_tpk, min(1.0, self.p_tpk + 0.1), factors)

    def predict_many(self, encounters: Sequence[Mapping[str, float]]) -> list[tuple[float, float]]:
        return [(self.p_tpk, min(1.0, self.p_tpk + 0.1))] * len(encounters)

    def ood_score(self, features: Mapping[str, float]) -> float | None:
        return self.ood

    def tpk_trajectory(self, features: Mapping[str, float]) -> list[tuple[int, float]]:
        return [(1, 0.5), (40, self.p_tpk)]

    def tpk_tree_paths(self, features: Mapping[str, float]) -> list[TreePath]:
        return [TreePath(1, [PathStep("challenge_value_max", 2.5, went_left=True)], 0.1)]


class CrowdPredictor(FixedPredictor):
    """Risk grows with the threat count; counts its batch calls, so a test sees one per sweep."""

    def __init__(self) -> None:
        super().__init__(0.0)
        self.batches = 0

    def predict_many(self, encounters: Sequence[Mapping[str, float]]) -> list[tuple[float, float]]:
        self.batches += 1
        return [(row["threat_count"] / 20, row["threat_count"] / 10) for row in encounters]


class StagelessPredictor(FixedPredictor):
    """Predicts, but cannot replay its trees, like an artifact whose booster lacks the stages."""

    def tpk_trajectory(self, features: Mapping[str, float]) -> list[tuple[int, float]]:
        raise AttributeError("'Booster' object has no attribute 'staged_predict_proba'")

    def tpk_tree_paths(self, features: Mapping[str, float]) -> list[TreePath]:
        raise AttributeError("'Booster' object has no attribute '_predictors'")


class BrokenPredictor:
    """Loads, then fails on every encounter, like a model pickled by other library versions."""

    def predict(self, features: Mapping[str, float]) -> FixedEstimate:
        raise AttributeError("'Booster' object has no attribute 'missing_go_to_left'")

    def predict_many(self, encounters: Sequence[Mapping[str, float]]) -> list[tuple[float, float]]:
        raise AttributeError("'Booster' object has no attribute 'missing_go_to_left'")

    def ood_score(self, features: Mapping[str, float]) -> float | None:
        raise AttributeError("'Booster' object has no attribute 'missing_go_to_left'")

    def tpk_trajectory(self, features: Mapping[str, float]) -> list[tuple[int, float]]:
        raise AttributeError("'Booster' object has no attribute 'missing_go_to_left'")

    def tpk_tree_paths(self, features: Mapping[str, float]) -> list[TreePath]:
        raise AttributeError("'Booster' object has no attribute 'missing_go_to_left'")


def api_context(**changes: Any) -> ApiContext:
    """The tiny context with a 50% model; keyword arguments replace its fields."""
    context = ApiContext(
        demo=DEMO,
        predictor=PredictorStatus(FixedPredictor(0.5), None),
        region=WIDE_REGION,
        threat_tags={"zombie": ("creature", "blood")},
        parties=parse_party_presets({"parties": [party_doc()]}),
        scenarios=parse_scenario_presets({"scenarios": [scenario_doc()]}),
        metrics=None,
        experiments=None,
        web_dist=Path("/nonexistent/web/dist"),
        art_dir=Path("/nonexistent/web/public/art"),
    )
    return replace(context, **changes)


def client(**changes: Any) -> TestClient:
    """A test client over ``api_context(**changes)``."""
    return TestClient(create_app(api_context(**changes)))
