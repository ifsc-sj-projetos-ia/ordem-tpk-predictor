"""Pre-flight checks before a demo (RF04.a): run each, time it, print OK or FALHA.

The checks themselves live in scripts/demo_check.py; this module only runs them so that one
failure never hides the others, and formats the report the presenter reads.
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass

from ordem_tpk.demo.formatting import format_seconds

# A check returns a short detail for the report, or raises to fail.
type Check = Callable[[], str]


@dataclass(frozen=True)
class CheckResult:
    """The outcome of one named check."""

    name: str
    passed: bool
    detail: str
    seconds: float


def run_checks(
    checks: Sequence[tuple[str, Check]], clock: Callable[[], float] = time.perf_counter
) -> list[CheckResult]:
    """Run every check in order; an exception fails that check and the next ones still run.

    ``run_checks([("catálogo", load_catalog)])[0].passed``
    """
    results = []
    for name, check in checks:
        started = clock()
        try:
            detail, passed = check(), True
        except Exception as error:  # noqa: BLE001 - any failure is reported, not raised
            detail, passed = f"{type(error).__name__}: {error}", False
        results.append(CheckResult(name, passed, detail, clock() - started))
    return results


def report_line(result: CheckResult) -> str:
    """One line of the report.

    >>> report_line(CheckResult("catálogo", True, "8 ameaças", 0.25))
    'OK     catálogo (0,25 s): 8 ameaças'
    """
    status = "OK" if result.passed else "FALHA"
    return f"{status:<6} {result.name} ({format_seconds(result.seconds)}): {result.detail}"


def exit_status(results: Sequence[CheckResult]) -> int:
    """0 when every check passed, 1 otherwise.

    >>> exit_status([CheckResult("a", True, "", 0.0), CheckResult("b", False, "", 0.0)])
    1
    """
    return 0 if all(result.passed for result in results) else 1
