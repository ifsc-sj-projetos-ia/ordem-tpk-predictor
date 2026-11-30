"""The one currency every turn choice is scored in: expected HP (docs/adr/0009).

Damage an option deals to the enemy and HP it keeps on the party count the same. An agent
brought back into the fight (first aid, Acalmar, Reanimação) is worth ``SCENE_ROUNDS`` turns
of its expected damage. ``best_option`` is the one place a choice is made, so a softmax
policy can replace it later.
"""

from collections.abc import Iterable
from dataclasses import dataclass

from ordem_tpk.rules.being import Being
from ordem_tpk.rules.tactics import expected_turn_damage

# shortcut: a scene buff is valued over three more rounds (simulated fights last about four);
# upgrade to the expected rounds left if the features need it.
SCENE_ROUNDS = 3


@dataclass(frozen=True)
class Option[T]:
    """One thing the turn could buy: its PE, its score in expected HP, and what buying it
    does (``payload``)."""

    name: str
    cost: int
    score: float
    payload: T


def best_option[T](options: Iterable[Option[T]]) -> Option[T] | None:
    """The candidate with the highest positive score; cheaper, then earlier, on a tie.

    >>> best_option([Option("a", 2, 3.0, None), Option("b", 1, 3.0, None)]).name
    'b'
    """
    worth = [option for option in options if option.score > 0]
    return max(worth, key=lambda option: (option.score, -option.cost)) if worth else None


def fight_worth(agent: Being, enemy: Being) -> float:
    """What keeping ``agent`` in the fight is worth: ``SCENE_ROUNDS`` of its turns on ``enemy``.

    ``fight_worth(dying_fighter, zombie) == 3 * expected_turn_damage(dying_fighter, zombie)``
    """
    return SCENE_ROUNDS * expected_turn_damage(agent, enemy)
