"""Named fakes shared by tests."""

from collections import deque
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
