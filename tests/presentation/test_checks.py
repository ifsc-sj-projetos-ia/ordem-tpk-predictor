from collections import deque

from ordem_tpk.presentation.checks import CheckResult, exit_status, report_line, run_checks


class SteppingClock:
    """A clock that returns scripted readings, so elapsed time is exact."""

    def __init__(self, readings: list[float]) -> None:
        self._readings = deque(readings)

    def __call__(self) -> float:
        return self._readings.popleft()


def broken_check() -> str:
    raise FileNotFoundError("models/tpk_predictor.joblib")


def test_a_failure_does_not_stop_the_next_checks() -> None:
    checks = [("modelo", broken_check), ("catálogo", lambda: "8 ameaças")]
    results = run_checks(checks, clock=SteppingClock([0.0, 0.5, 1.0, 1.25]))
    assert results == [
        CheckResult("modelo", False, "FileNotFoundError: models/tpk_predictor.joblib", 0.5),
        CheckResult("catálogo", True, "8 ameaças", 0.25),
    ]
    assert exit_status(results) == 1


def test_all_passing_exits_zero() -> None:
    assert exit_status([CheckResult("a", True, "", 0.0)]) == 0


def test_report_line_is_aligned_portuguese() -> None:
    line = report_line(CheckResult("modelo", False, "sem arquivo", 1.5))
    assert line == "FALHA  modelo (1,50 s): sem arquivo"
