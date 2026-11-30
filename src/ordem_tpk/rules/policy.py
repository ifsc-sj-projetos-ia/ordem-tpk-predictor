"""How well a side plays: a softmax over options scored in expected HP (docs/adr/0013).

Every turn choice (target, attack, ritual, Ataque Especial, trail abilities, care, defensive
reactions) scores its options in one currency, expected HP, and draws one with
``P(option) ∝ exp(tactics * utility / scale)``. ``tactics`` (λ) is the precision of
quantal response (McKelvey & Palfrey 1995): 0 plays at random, larger plays closer to the
best option, and ``OPTIMAL`` (λ = ∞) skips the draw and keeps the argmax each decision had
before, tie-breaks included, without touching the dice.

``scale`` is the largest absolute utility among the options, floored at ``SCALE_FLOOR_HP``:
the options of one decision then sit in [-1, 1] whatever their size (a NEX 5 knife or a
NEX 99 ritual), utilities of any sign work (an all-negative set still prefers the least
bad), and options a fraction of an HP apart stay near a coin flip instead of being blown up
to the full range.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from random import Random

OPTIMAL = math.inf
# Options closer than about one HP are hard to tell apart at a real table.
SCALE_FLOOR_HP = 1.0


@dataclass(frozen=True)
class DecisionPolicy:
    """One side's precision ``tactics`` (λ) and the dice its draws use.

    >>> DecisionPolicy().optimal
    True
    """

    tactics: float = OPTIMAL
    rng: Random | None = None

    def __post_init__(self) -> None:
        if math.isnan(self.tactics) or self.tactics < 0:
            raise ValueError(f"tactics must be a float >= 0 or OPTIMAL, got {self.tactics!r}")
        if not self.optimal and self.rng is None:
            raise ValueError(f"tactics {self.tactics!r} draws its choices; expected an rng")

    @property
    def optimal(self) -> bool:
        return self.tactics == OPTIMAL

    def sample[T](self, options: Sequence[T], utility: Callable[[T], float]) -> T:
        """One of ``options``, drawn with weight ``exp(tactics * utility / scale)``.

        ``DecisionPolicy(5, Random(1)).sample([None, attack], value)`` -> mostly ``attack``.
        """
        if not options:
            raise ValueError(f"sample needs at least one option, got {list(options)!r}")
        if len(options) == 1 or self.rng is None:
            return max(options, key=utility)
        values = [utility(option) for option in options]
        scale = max(SCALE_FLOOR_HP, *(abs(value) for value in values))
        top = max(values)
        weights = [math.exp(self.tactics * (value - top) / scale) for value in values]
        return self.rng.choices(options, weights)[0]


OPTIMAL_POLICY = DecisionPolicy()
