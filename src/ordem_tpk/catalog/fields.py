"""Typed reads from parsed YAML: each one names the bad value and the shape it expected."""

from collections.abc import Mapping
from typing import Any


def require_mapping(value: object, where: str) -> Mapping[str, Any]:
    """``value`` as a mapping, or a ValueError naming ``where``.

    ``require_mapping(doc["classes"], "classes")``
    """
    if not isinstance(value, Mapping):
        raise ValueError(f"{where} must be a mapping, got {value!r}")
    return value


def require_list(value: object, where: str) -> list[Any]:
    """``value`` as a list, or a ValueError naming ``where``.

    ``require_list(doc["creatures"], "creatures")``
    """
    if not isinstance(value, list):
        raise ValueError(f"{where} must be a list, got {value!r}")
    return value


def require_int(value: object, where: str) -> int:
    """``value`` as an int (bools rejected), or a ValueError naming ``where``.

    ``require_int(entry["defense"], "blood_zombie.defense")``
    """
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{where} must be an int, got {value!r}")
    return value


def require_number(value: object, where: str) -> float:
    """``value`` as a float from an int or float, or a ValueError naming ``where``.

    ``require_number(balance["easy"], "encounter_balance.easy")``
    """
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise ValueError(f"{where} must be a number, got {value!r}")
    return float(value)


def require_str(value: object, where: str) -> str:
    """``value`` as a non-empty string, or a ValueError naming ``where``.

    ``require_str(entry["id"], "creatures[0].id")``
    """
    if not isinstance(value, str) or not value:
        raise ValueError(f"{where} must be a non-empty string, got {value!r}")
    return value


def require_key(mapping: Mapping[str, Any], key: str, where: str) -> Any:
    """``mapping[key]``, or a ValueError naming the missing key and the keys present.

    ``require_key(doc, "weapons", "rules")``
    """
    if key not in mapping:
        raise ValueError(f"{where} is missing key {key!r}; got keys {sorted(mapping)}")
    return mapping[key]


def require_int_pair(value: object, where: str) -> tuple[int, int]:
    """A two-int list such as ``[1, 6]``, or a ValueError naming ``where``.

    ``require_int_pair(weapon["damage"], "weapons.sword.damage")`` -> ``(1, 8)``
    """
    items = require_list(value, where)
    if len(items) != 2:  # noqa: PLR2004 - a pair
        raise ValueError(f"{where} must be a two-int list like [1, 6], got {value!r}")
    return require_int(items[0], f"{where}[0]"), require_int(items[1], f"{where}[1]")
