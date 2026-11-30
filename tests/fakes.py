"""Named fakes shared by tests."""

from collections import deque
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from random import Random


class ScriptedRandom(Random):
    """A Random whose ``randint`` returns a fixed script of faces, in order.

    Lets a test state exactly which dice come up, so rule arithmetic is checked by hand.
    """

    def __init__(self, faces: list[int]) -> None:
        super().__init__(0)
        self._faces = deque(faces)

    def randint(self, a: int, b: int) -> int:
        if not self._faces:
            raise AssertionError(f"dice script exhausted; expected a roll in [{a}, {b}]")
        face = self._faces.popleft()
        if not a <= face <= b:
            raise AssertionError(f"scripted face {face} outside expected range [{a}, {b}]")
        return face

    @property
    def remaining(self) -> int:
        return len(self._faces)


@dataclass
class RecordedRun:
    """Everything logged to one run of a :class:`RecordingTracker`."""

    name: str
    parent: str | None
    params: dict[str, str] = field(default_factory=dict)
    metrics: list[tuple[str, float, int | None]] = field(default_factory=list)
    artifacts: list[Path] = field(default_factory=list)
    tags: dict[str, str] = field(default_factory=dict)

    def metric(self, key: str) -> float:
        """The last value logged under ``key``."""
        return [value for name, value, _ in self.metrics if name == key][-1]


class RecordingTracker:
    """An in-memory experiment tracker: keeps every run and what was logged to it."""

    def __init__(self) -> None:
        self.runs: list[RecordedRun] = []
        self._open: list[RecordedRun] = []

    @contextmanager
    def run(self, name: str) -> Iterator[None]:
        parent = self._open[-1].name if self._open else None
        self.runs.append(RecordedRun(name, parent))
        self._open.append(self.runs[-1])
        try:
            yield
        finally:
            self._open.pop()

    def named(self, name: str) -> RecordedRun:
        """The only run called ``name``."""
        (found,) = [run for run in self.runs if run.name == name]
        return found

    def _current(self) -> RecordedRun:
        if not self._open:
            raise AssertionError("logged outside any run; expected an open tracker.run(...)")
        return self._open[-1]

    def log_params(self, params: Mapping[str, str]) -> None:
        self._current().params.update(params)

    def log_metrics(self, metrics: Mapping[str, float], step: int | None = None) -> None:
        self._current().metrics.extend((key, value, step) for key, value in metrics.items())

    def log_artifact(self, path: Path) -> None:
        self._current().artifacts.append(path)

    def set_tags(self, tags: Mapping[str, str]) -> None:
        self._current().tags.update(tags)
