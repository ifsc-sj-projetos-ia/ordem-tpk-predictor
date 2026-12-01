"""The trained model as the demo sees it: optional, loaded once, explained in Portuguese.

The demo codes against these protocols rather than ``model.predictor`` so it starts without
importing pandas, sklearn and SHAP when there is no model file, and so tests can use a fake.
"""

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

from ordem_tpk.demo.labels import FEATURE_LABELS, label
from ordem_tpk.demo.sources import CatalogSource

if TYPE_CHECKING:
    from ordem_tpk.model.tree_paths import TreePath


class RiskEstimate(Protocol):
    """What ``model.predictor.Prediction`` offers the demo."""

    @property
    def p_tpk(self) -> float: ...

    @property
    def p_any_death(self) -> float: ...

    @property
    def top_factors(self) -> Sequence[tuple[str, float]]: ...

    @property
    def contributions(self) -> Sequence[tuple[str, float]]: ...

    @property
    def base_log_odds(self) -> float: ...

    @property
    def raw_p_tpk(self) -> float: ...


class RiskPredictor(Protocol):
    """What ``model.predictor.TpkPredictor`` offers the demo."""

    def predict(self, features: Mapping[str, float]) -> RiskEstimate: ...

    def predict_many(
        self, encounters: Sequence[Mapping[str, float]]
    ) -> Sequence[tuple[float, float]]: ...

    def ood_score(self, features: Mapping[str, float]) -> float | None: ...

    def tpk_trajectory(self, features: Mapping[str, float]) -> Sequence[tuple[int, float]]: ...

    def tpk_tree_paths(self, features: Mapping[str, float]) -> Sequence["TreePath"]: ...


@dataclass(frozen=True)
class PredictorStatus:
    """The loaded predictor, or None with a Portuguese notice saying why the demo runs without."""

    predictor: RiskPredictor | None
    notice: str | None


def load_predictor(
    path: Path, load: Callable[[Path], RiskPredictor], train_command: str
) -> PredictorStatus:
    """Load the model if its file is there; any failure leaves the demo on Monte Carlo only.

    A model pickled by other library versions can fail to load on a machine; the demo
    must still work, so the error becomes a notice instead of a crash.
    ``load_predictor(Path("models/tpk_predictor.joblib"), TpkPredictor.load, "make train")``
    """
    if not path.exists():
        return PredictorStatus(
            None,
            f"Modelo não encontrado em {path}. A demo segue só com a simulação Monte Carlo; "
            f"para ter a previsão instantânea, rode {train_command}.",
        )
    try:
        return PredictorStatus(load(path), None)
    except Exception as error:  # noqa: BLE001 - any load failure degrades to Monte Carlo
        return PredictorStatus(
            None,
            f"Não foi possível carregar o modelo em {path} ({type(error).__name__}: {error}). "
            "A demo segue só com a simulação Monte Carlo.",
        )


def load_catalog_predictor(
    source: CatalogSource, load: Callable[[Path], RiskPredictor]
) -> PredictorStatus:
    """Load the model trained on the active catalog; never the other catalog's model.

    When only the other catalog's model is on disk the demo runs on Monte Carlo and says how
    to train the right one: that model learned other threats and would mislead the GM.
    ``load_catalog_predictor(catalog_source(Path(".")), TpkPredictor.load).notice``
    """
    if not source.model_path.exists() and source.other_model_path.exists():
        return PredictorStatus(
            None,
            f"O único modelo neste computador ({source.other_model_path}) foi treinado no "
            "outro catálogo de ameaças e erraria aqui, então a demo segue só com a simulação "
            f"Monte Carlo. Para ter a previsão instantânea, rode {source.train_command}.",
        )
    return load_predictor(source.model_path, load, source.train_command)


@dataclass(frozen=True)
class PredictionOutcome:
    """The model's estimate, or None with a Portuguese notice saying why it is missing."""

    estimate: RiskEstimate | None
    notice: str | None


def predict_or_notice(predictor: RiskPredictor, features: Mapping[str, float]) -> PredictionOutcome:
    """Run the model; a runtime failure becomes a notice so Monte Carlo still answers.

    A model that loaded can still fail on one encounter (a library mismatch on another
    machine, an unexpected feature value); the page must not crash in front of the audience.
    ``predict_or_notice(predictor, assessment.features).estimate``
    """
    try:
        return PredictionOutcome(predictor.predict(features), None)
    except Exception as error:  # noqa: BLE001 - any prediction failure degrades to Monte Carlo
        return PredictionOutcome(
            None,
            f"O modelo falhou neste encontro ({type(error).__name__}: {error}). "
            "A resposta abaixo vem só da simulação Monte Carlo.",
        )


def describe_factor(feature: str, contribution: float) -> str:
    """One SHAP factor as a Portuguese sentence; contributions are booster log-odds.

    >>> describe_factor("challenge_to_nex_ratio", 1.8)
    'Razão VD/NEX aumenta o risco de TPK (+1.80)'
    """
    direction = "aumenta" if contribution > 0 else "reduz"
    return f"{label(FEATURE_LABELS, feature)} {direction} o risco de TPK ({contribution:+.2f})"
