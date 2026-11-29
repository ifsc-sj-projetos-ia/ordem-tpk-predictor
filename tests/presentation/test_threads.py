from collections.abc import Mapping

from ordem_tpk.model.predictor import Prediction
from ordem_tpk.presentation.threads import predict_on_one_thread


class RecordingPredictor:
    """Same public interface as TpkPredictor; remembers the features it was asked about."""

    def __init__(self) -> None:
        self.seen: list[Mapping[str, float]] = []

    def predict(self, features: Mapping[str, float]) -> Prediction:
        self.seen.append(features)
        return Prediction(0.1, 0.2, [])


def test_returns_the_predictors_answer() -> None:
    predictor = RecordingPredictor()
    assert predict_on_one_thread(predictor, {"party_size": 4.0}).p_tpk == 0.1
    assert predictor.seen == [{"party_size": 4.0}]
