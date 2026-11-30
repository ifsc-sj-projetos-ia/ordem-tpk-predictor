"""Cursed items (rulebook p. 144-147): how curses raise an item's category, which elements may
share an item, and what a cursed accessory adds to an agent.

Weapon and protection curses ride on ``WeaponModification`` and ``ProtectionModification``
(rules.agents), as the book says curses work like modifications (p. 144); the accessory is
the one item the simulator adds only for them.
"""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Protocol

from ordem_tpk.rules.being import Being


class CategoryRow(Protocol):
    """A modification or curse as far as the item's category goes."""

    @property
    def category_increase(self) -> int: ...

    @property
    def curse_surcharge(self) -> int: ...


@dataclass(frozen=True)
class CurseRules:
    """The ``curses:`` rules of configs/powers.yaml; the default allows none.

    ``oppresses`` maps each element to the one it oppresses (rulebook p. 101-107).
    """

    # Special agents and up (rulebook p. 144), i.e. NEX 30 under docs/adr/0005.
    from_nex: int = 1000
    # Utensils and garments are category I items (rulebook p. 63).
    accessory_category: int = 1
    oppresses: Mapping[str, str] = field(default_factory=dict)

    def allowed_at(self, nex: int) -> bool:
        """Whether an agent at ``nex`` may take cursed items.

        >>> CurseRules(from_nex=30).allowed_at(25)
        False
        """
        return nex >= self.from_nex


@dataclass(frozen=True)
class AccessoryCurse:
    """An accessory curse (rulebook p. 147): flat numbers on the agent that wears it."""

    curse_id: str
    element: str
    category_increase: int = 1
    curse_surcharge: int = 0
    defense_bonus: int = 0
    hit_points_bonus: int = 0
    effort_bonus: int = 0
    dc_bonus: int = 0
    attributes: Mapping[str, int] = field(default_factory=dict)


def item_category(base: int, rows: Iterable[CategoryRow]) -> int:
    """An item's category with its modifications and curses: each adds its increase, and the
    first curse adds its surcharge once (II instead of I, rulebook p. 144).

    >>> item_category(1, [AccessoryCurse("defense", "energy", curse_surcharge=1)])
    3
    """
    chosen = list(rows)
    surcharge = max((row.curse_surcharge for row in chosen), default=0)
    return base + sum(row.category_increase for row in chosen) + surcharge


def curses_clash(elements: Collection[str | None], oppresses: Mapping[str, str]) -> bool:
    """Whether two curses of one item have elements where one oppresses the other (p. 144);
    None stands for a plain modification, which never clashes.

    >>> curses_clash(["death", "blood", None], {"death": "blood"})
    True
    """
    present = {element for element in elements if element}
    return any(oppresses.get(element) in present for element in present)


def cursed_attributes(
    attributes: Mapping[str, int], curses: Iterable[AccessoryCurse]
) -> dict[str, int]:
    """``attributes`` raised by the accessory curses; items may pass the cap of 5, which only
    binds NEX increases (rulebook p. 26).

    shortcut: the raised attribute feeds every number, HP from Vigor included; only Carisma
    and Sagacidade say they give no PE or skills, and both are left out of the config.
    ``cursed_attributes({"strength": 5}, [might])["strength"] == 6``
    """
    raised = dict(attributes)
    for curse in curses:
        for name, bonus in curse.attributes.items():
            raised[name] = raised.get(name, 0) + bonus
    return raised


def with_accessory(agent: Being, curses: Iterable[AccessoryCurse]) -> Being:
    """A fresh ``agent`` with the accessory's Defense, HP, PE and DC (rulebook p. 147).

    ``with_accessory(agent, [defense]).defense == agent.defense + 5``
    """
    chosen = list(curses)
    if not chosen:
        return agent
    powers = agent.powers
    return replace(
        agent,
        defense=agent.defense + sum(curse.defense_bonus for curse in chosen),
        max_hit_points=agent.max_hit_points + sum(curse.hit_points_bonus for curse in chosen),
        powers=replace(
            powers,
            max_effort_points=powers.max_effort_points + sum(c.effort_bonus for c in chosen),
            ritual_dc=powers.ritual_dc + sum(curse.dc_bonus for curse in chosen),
        ),
    )
