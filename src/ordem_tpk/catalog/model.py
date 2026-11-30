"""The loaded catalog: every spec the simulator and the dataset generator draw from."""

from collections.abc import Mapping
from dataclasses import dataclass, field

from ordem_tpk.rules.agents import (
    ClassRules,
    ProtectionModification,
    ProtectionSpec,
    WeaponModification,
    WeaponSpec,
)
from ordem_tpk.rules.reactions import ReactionRules
from ordem_tpk.rules.threats import ThreatSpec
from ordem_tpk.rules.trails import Trail


@dataclass(frozen=True)
class Catalog:
    """Rules numbers plus threats, keyed by their config ids.

    ``excluded_threats`` lists threat ids kept in the catalog but never sampled into
    encounters (docs/adr/0003); ``calculator_only_threats`` lists ids the calculator offers but
    the sampler never draws, being far outside the training data (docs/adr/0007).
    ``encounter_balance`` maps easy/balanced/hard to the ratio
    of summed threat VD over summed party NEX (rulebook p. 177).
    """

    nex_levels: tuple[int, ...]
    classes: Mapping[str, ClassRules]
    weapons: Mapping[str, WeaponSpec]
    protections: Mapping[str, ProtectionSpec]
    threats: Mapping[str, ThreatSpec]
    excluded_threats: frozenset[str]
    encounter_balance: Mapping[str, float]
    defense_base: int = 10
    calculator_only_threats: frozenset[str] = frozenset()
    # From configs/powers.yaml (docs/adr/0008), keyed by id; empty without that file.
    weapon_modifications: Mapping[str, WeaponModification] = field(default_factory=dict)
    protection_modifications: Mapping[str, ProtectionModification] = field(default_factory=dict)
    # Reactions, surprise and conditions of configs/rules.yaml (docs/adr/0009); None without them.
    reaction_rules: ReactionRules | None = None
    # From configs/trails.yaml (docs/adr/0009): class -> trail id -> trail; empty without it.
    trails: Mapping[str, Mapping[str, Trail]] = field(default_factory=dict)

    @property
    def sampleable_threats(self) -> dict[str, ThreatSpec]:
        """Threats the encounter sampler may draw.

        ``catalog.sampleable_threats["blood_zombie"].challenge_value``
        """
        return {
            threat_id: spec
            for threat_id, spec in self.selectable_threats.items()
            if threat_id not in self.calculator_only_threats
        }

    @property
    def selectable_threats(self) -> dict[str, ThreatSpec]:
        """Threats the calculator offers: the sampleable ones plus the calculator-only ones.

        ``catalog.selectable_threats["the_devil"].challenge_value``
        """
        return {
            threat_id: spec
            for threat_id, spec in self.threats.items()
            if threat_id not in self.excluded_threats
        }
