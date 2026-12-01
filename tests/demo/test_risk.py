from collections.abc import Mapping, Sequence
from pathlib import Path

from ordem_tpk.dataset.schema import FEATURE_COLUMNS
from ordem_tpk.demo.labels import FEATURE_LABELS
from ordem_tpk.demo.risk import (
    RiskPredictor,
    describe_factor,
    load_catalog_predictor,
    load_predictor,
    predict_or_notice,
)
from ordem_tpk.demo.sources import CatalogSource
from ordem_tpk.model.predictor import Prediction
from ordem_tpk.model.tree_paths import TreePath


class FakePredictor:
    """Same public interface as TpkPredictor, with a fixed answer."""

    def predict(self, features: Mapping[str, float]) -> Prediction:
        return Prediction(0.25, 0.5, [("challenge_to_nex_ratio", 1.2)], -1.0)

    def predict_many(self, encounters: Sequence[Mapping[str, float]]) -> list[tuple[float, float]]:
        return [(0.25, 0.5)] * len(encounters)

    def ood_score(self, features: Mapping[str, float]) -> float | None:
        return None

    def tpk_trajectory(self, features: Mapping[str, float]) -> list[tuple[int, float]]:
        return [(1, 0.5), (40, 0.25)]

    def tpk_tree_paths(self, features: Mapping[str, float]) -> list[TreePath]:
        return []


class BrokenPredictor:
    """Loads fine but fails at predict time, like a model built by other library versions."""

    def predict(self, features: Mapping[str, float]) -> Prediction:
        raise AttributeError("'Booster' object has no attribute 'missing_go_to_left'")

    def predict_many(self, encounters: Sequence[Mapping[str, float]]) -> list[tuple[float, float]]:
        raise AttributeError("'Booster' object has no attribute 'missing_go_to_left'")

    def ood_score(self, features: Mapping[str, float]) -> float | None:
        raise AttributeError("'Booster' object has no attribute 'missing_go_to_left'")

    def tpk_trajectory(self, features: Mapping[str, float]) -> list[tuple[int, float]]:
        raise AttributeError("'Booster' object has no attribute 'missing_go_to_left'")

    def tpk_tree_paths(self, features: Mapping[str, float]) -> list[TreePath]:
        raise AttributeError("'Booster' object has no attribute 'missing_go_to_left'")


def load_fake(path: Path) -> RiskPredictor:
    return FakePredictor()


def load_broken(path: Path) -> RiskPredictor:
    raise ModuleNotFoundError("No module named 'sklearn.old'")


def test_every_feature_has_a_label() -> None:
    assert set(FEATURE_LABELS) == set(FEATURE_COLUMNS)


def test_missing_model_file_gives_notice(tmp_path: Path) -> None:
    status = load_predictor(tmp_path / "absent.joblib", load_fake, "make demo-model")
    assert status.predictor is None
    assert status.notice is not None
    assert "Monte Carlo" in status.notice
    assert "make demo-model" in status.notice


def test_present_model_file_loads(tmp_path: Path) -> None:
    path = tmp_path / "model.joblib"
    path.write_bytes(b"")
    status = load_predictor(path, load_fake, "make demo-model")
    assert status.notice is None
    assert status.predictor is not None
    assert status.predictor.predict({}).p_tpk == 0.25


def test_load_failure_degrades_to_notice(tmp_path: Path) -> None:
    path = tmp_path / "model.joblib"
    path.write_bytes(b"")
    status = load_predictor(path, load_broken, "make demo-model")
    assert status.predictor is None
    assert status.notice is not None
    assert "ModuleNotFoundError: No module named 'sklearn.old'" in status.notice


def test_factor_sentences_state_direction() -> None:
    assert describe_factor("party_size", -0.4) == "Tamanho do grupo reduz o risco de TPK (-0.40)"
    assert describe_factor("nex_sum", 0.31).startswith("Soma de NEX aumenta")


def test_prediction_passes_through() -> None:
    outcome = predict_or_notice(FakePredictor(), {})
    assert outcome.notice is None
    assert outcome.estimate is not None
    assert outcome.estimate.p_tpk == 0.25


def test_prediction_failure_becomes_notice() -> None:
    # Regression: an exception in predictor.predict used to crash the whole page.
    outcome = predict_or_notice(BrokenPredictor(), {})
    assert outcome.estimate is None
    assert outcome.notice is not None
    assert "AttributeError" in outcome.notice
    assert "Monte Carlo" in outcome.notice


def generic_source(root: Path) -> CatalogSource:
    return CatalogSource(root / "r", root / "t", root / "e", is_real=False, repo_root=root)


def test_catalog_model_loads_when_present(tmp_path: Path) -> None:
    source = generic_source(tmp_path)
    source.model_path.parent.mkdir(parents=True)
    source.model_path.write_bytes(b"")
    status = load_catalog_predictor(source, load_fake)
    assert status.predictor is not None
    assert status.notice is None


def test_other_catalog_model_is_never_used(tmp_path: Path) -> None:
    # Regression: the real catalog's model on the generic catalog said 16.5% where Monte
    # Carlo said 69.6%, so a model of the other catalog counts as no model.
    source = generic_source(tmp_path)
    source.other_model_path.parent.mkdir(parents=True)
    source.other_model_path.write_bytes(b"")
    status = load_catalog_predictor(source, load_fake)
    assert status.predictor is None
    assert status.notice is not None
    assert "outro catálogo" in status.notice
    assert "make demo-model" in status.notice


def test_no_model_at_all_keeps_the_missing_notice(tmp_path: Path) -> None:
    status = load_catalog_predictor(generic_source(tmp_path), load_fake)
    assert status.predictor is None
    assert status.notice is not None
    assert "não encontrado" in status.notice
