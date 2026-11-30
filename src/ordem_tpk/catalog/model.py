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
from ordem_tpk.rules.curses import AccessoryCurse, CurseRules
from ordem_tpk.rules.healing import CareRules
from ordem_tpk.rules.reactions import ReactionRules
from ordem_tpk.rules.threats import ThreatSpec
from ordem_tpk.rules.trails import ClassPower, Trail


@dataclass(frozen=True)
class Catalog:
    """Rules numbers plus threats, keyed by their config ids.

    ``excluded_threats`` lists threat ids kept in the catalog but never sampled into
    encounters (docs/adr/0003); ``approximated_threats`` maps the ids whose special abilities
    the simulator only approximates to the reason (docs/adr/0011); they are sampled as usual.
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
    approximated_threats: Mapping[str, str] = field(default_factory=dict)
    # From configs/powers.yaml (docs/adr/0008), keyed by id; empty without that file.
    weapon_modifications: Mapping[str, WeaponModification] = field(default_factory=dict)
    protection_modifications: Mapping[str, ProtectionModification] = field(default_factory=dict)
    # Reactions, surprise and conditions of configs/rules.yaml (docs/adr/0009); None without them.
    reaction_rules: ReactionRules | None = None
    # From configs/trails.yaml (docs/adr/0009): class -> trail id -> trail; empty without it.
    trails: Mapping[str, Mapping[str, Trail]] = field(default_factory=dict)
    # Cursed items of configs/powers.yaml (rulebook p. 144-147): weapon and protection curses
    # sit in the two modification maps above (element set); accessory curses by id here.
    accessory_curses: Mapping[str, AccessoryCurse] = field(default_factory=dict)
    curse_rules: CurseRules = field(default_factory=CurseRules)
    # Class powers of configs/powers.yaml by class, in the sampler's priority order, and the
    # NEX of each pick (rulebook p. 25, 29, 33); empty without them.
    class_powers: Mapping[str, tuple[ClassPower, ...]] = field(default_factory=dict)
    class_power_picks: tuple[int, ...] = ()
    # SAN and healing (configs/sanity.yaml, rules.yaml first_aid); None without sanity.yaml.
    care_rules: CareRules | None = None

    @property
    def sampleable_threats(self) -> dict[str, ThreatSpec]:
        """Threats the encounter sampler may draw: since docs/adr/0011, the selectable ones.

        ``catalog.sampleable_threats["blood_zombie"].challenge_value``
        """
        return self.selectable_threats

    @property
    def selectable_threats(self) -> dict[str, ThreatSpec]:
        """Threats the calculator offers: every threat not excluded (docs/adr/0003).

        ``catalog.selectable_threats["the_devil"].challenge_value``
        """
        return {
            threat_id: spec
            for threat_id, spec in self.threats.items()
            if threat_id not in self.excluded_threats
        }
