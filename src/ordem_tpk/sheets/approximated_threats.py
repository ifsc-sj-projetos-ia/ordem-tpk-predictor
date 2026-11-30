"""Threats whose special abilities the simulator only approximates (configs/encounters.yaml).

Regeneration, auras, extra actions and the like are left out of the simulation, so for these
threats both answers, the model's and the Monte Carlo's, carry the same caveat.
"""

from collections.abc import Mapping

# The list started as calculator_only_threats (docs/adr/0007); newer configs may name it
# after what it means. Every key present is read, so either config works.
APPROXIMATED_THREAT_KEYS = ("approximated_threats", "calculator_only_threats")


def parse_approximated_threats(encounters_doc: object) -> frozenset[str]:
    """Ids under any of ``APPROXIMATED_THREAT_KEYS``, given as ``id: reason`` or as a list.

    >>> sorted(parse_approximated_threats({"calculator_only_threats": {"nidere": "regenerates"}}))
    ['nidere']
    >>> sorted(parse_approximated_threats({"approximated_threats": ["kerberos"]}))
    ['kerberos']
    """
    if not isinstance(encounters_doc, Mapping):
        raise ValueError(f"encounters config must be a mapping, got {encounters_doc!r}")
    ids: set[str] = set()
    for key in APPROXIMATED_THREAT_KEYS:
        ids |= _listed_ids(key, encounters_doc.get(key) or [])
    return frozenset(ids)


def _listed_ids(key: str, listed: object) -> set[str]:
    # A mapping iterates over its keys, the threat ids; a list is the ids themselves.
    if not isinstance(listed, Mapping | list) or not all(isinstance(i, str) for i in listed):
        raise ValueError(f"{key} must map threat id to reason or list ids, got {listed!r}")
    return set(listed)
