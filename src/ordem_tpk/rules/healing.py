"""The SAN and healing rules one combat plays (configs/rules.yaml first_aid,
configs/sanity.yaml, docs/adr/0009)."""

from dataclasses import dataclass

from ordem_tpk.rules.sanity import SanityRules


@dataclass(frozen=True)
class FirstAidRules:
    """Medicina "Primeiros Socorros" (p. 46): ``skill`` against ``dc`` (+``dc_step`` per earlier
    stabilization of that ally) leaves a dying ally at ``sets_hit_points_to`` HP; without a
    kit the test takes ``no_kit_penalty``."""

    skill: str
    dc: int
    dc_step: int
    sets_hit_points_to: int
    no_kit_penalty: int


@dataclass(frozen=True)
class CareRules:
    """What one combat needs to play SAN and healing; None in a combat leaves both out."""

    sanity: SanityRules
    first_aid: FirstAidRules
