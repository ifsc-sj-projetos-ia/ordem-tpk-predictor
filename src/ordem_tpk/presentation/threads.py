"""One-encounter predictions on a single OpenMP thread.

scikit-learn's gradient boosting starts every OpenMP thread even for one row. Measured on
2026-11-29 (12 threads, WSL2): 13 s per prediction with the default pool, 0.05 s on one
thread. Campus machines are unknown, so the presentation always predicts on one thread.
"""

from collections.abc import Mapping

from threadpoolctl import threadpool_limits  # type: ignore[import-untyped]

from ordem_tpk.demo.risk import RiskEstimate, RiskPredictor


def predict_on_one_thread(predictor: RiskPredictor, features: Mapping[str, float]) -> RiskEstimate:
    """``predictor.predict(features)`` with OpenMP limited to one thread for the call.

    ``predict_on_one_thread(status.predictor, assessment.features).p_tpk``
    """
    with threadpool_limits(limits=1, user_api="openmp"):
        return predictor.predict(features)
