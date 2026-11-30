"""Threats whose special abilities the simulator only approximates (configs/encounters.yaml).

Regeneration, auras, extra actions and the like are left out of the simulation, so for these
threats both answers, the model's and the Monte Carlo's, carry the same caveat.
"""

from collections.abc import Mapping

APPROXIMATED_THREATS_KEY = "approximated_threats"


def parse_approximated_threats(encounters_doc: object) -> frozenset[str]:
    """Ids under ``approximated_threats`` (docs/adr/0011), given as ``id: reason`` or as a list.

    >>> sorted(parse_approximated_threats({"approximated_threats": {"nidere": "regenerates"}}))
    ['nidere']
    >>> sorted(parse_approximated_threats({"approximated_threats": ["kerberos"]}))
    ['kerberos']
    """
    if not isinstance(encounters_doc, Mapping):
        raise ValueError(f"encounters config must be a mapping, got {encounters_doc!r}")
    key = APPROXIMATED_THREATS_KEY
    return frozenset(_listed_ids(key, encounters_doc.get(key) or []))


def _listed_ids(key: str, listed: object) -> set[str]:
    # A mapping iterates over its keys, the threat ids; a list is the ids themselves.
    if not isinstance(listed, Mapping | list) or not all(isinstance(i, str) for i in listed):
        raise ValueError(f"{key} must map threat id to reason or list ids, got {listed!r}")
    return set(listed)
