"""Combat state of a being (agent or threat): attacks, defenses and wound status."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import Enum
from typing import TYPE_CHECKING

from ordem_tpk.rules.damage import DamageComponent, DamageDefenses
from ordem_tpk.rules.policy import OPTIMAL_POLICY, DecisionPolicy
from ordem_tpk.rules.powers import DamageRitual, Powers
from ordem_tpk.rules.trails import TrailState

if TYPE_CHECKING:
    from ordem_tpk.rules.gm_style import GmStyle


class Side(Enum):
    PARTY = "party"
    THREATS = "threats"


class Status(Enum):
    ACTIVE = "active"
    DYING = "dying"
    DEAD = "dead"
    # Three turns going insane at SAN 0 (rulebook p. 88): out of the fight like the dead.
    INSANE = "insane"


@dataclass(frozen=True)
class CheckBonus:
    """A skill check as dice count plus flat bonus, e.g. ``2O+5`` -> ``CheckBonus(2, 5)``."""

    dice: int
    bonus: int


@dataclass(frozen=True)
class Attack:
    """One attack option of a standard Agredir action (docs/adr/0002).

    >>> claws = Attack("claws", 2, CheckBonus(2, 5), (DamageComponent(1, 6, 5, "slashing"),))
    >>> claws.count
    2
    """

    name: str
    count: int
    check: CheckBonus
    damage: tuple[DamageComponent, ...]
    threat_range: int = 20
    multiplier: int = 2
    # Block and counterattack answer only melee attacks (rulebook p. 88).
    melee: bool = True
    # A critical deals maximum damage instead of rolling (Atirar para Matar, rulebook p. 30).
    max_on_critical: bool = False
    # Points of the target's RD this attack ignores (Perfurante, rulebook p. 26).
    ignore_resistance: int = 0
    # Shot after the move action Mirar, which needs trained Pontaria (rulebook p. 87); the
    # simulator has no movement, so a trained shooter always has the move action for it.
    aimed: bool = False


@dataclass(frozen=True)
class DisturbingPresence:
    """A creature's Presença Perturbadora (rulebook p. 180): Will against ``dc`` or take
    ``dice``d``sides`` mental damage; agents at ``immune_from_nex`` or above are immune
    (None: nobody is). ``challenge_value`` picks the presence among several creatures."""

    dc: int
    dice: int
    sides: int
    immune_from_nex: int | None
    challenge_value: int = 0


@dataclass
class CareState:
    """What a scene counts for one being's mind and wounds (rulebook p. 44, 46, 88)."""

    # Turns started going insane this scene; not reset by Acalmar ("not in a row", p. 88).
    insane_turns: int = 0
    # Times calmed (Acalmar) and stabilized (first aid) this scene: each adds +5 DC.
    calmed: int = 0
    stabilized: int = 0
    # Dropped by a failed massive-damage test: Reanimação cannot bring it back (p. 31).
    massive_drop: bool = False


@dataclass(frozen=True)
class SustainedRitual:
    """A sustained ritual still hurting its target (rulebook p. 120): who keeps it up, and
    how many saves in a row the target has passed (two end it, p. 132)."""

    caster: "Being"
    ritual: DamageRitual
    passes: int = 0


@dataclass
class Being:
    """A combatant's stats plus its mutable wound state during one simulated combat.

    >>> save = CheckBonus(2, 5)
    >>> zombie = Being("zombie", Side.THREATS, 17, 45, (), save, save, reflexes=save, will=save)
    >>> (zombie.hit_points, zombie.is_active)
    (45, True)
    """

    name: str
    side: Side
    defense: int
    max_hit_points: int
    attacks: tuple[Attack, ...]
    initiative: CheckBonus
    fortitude: CheckBonus
    defenses: DamageDefenses = field(default_factory=DamageDefenses)
    reflexes: CheckBonus = field(kw_only=True)
    will: CheckBonus = field(kw_only=True)
    powers: Powers = field(default_factory=Powers, kw_only=True)
    # Skills with a grade above untrained; the defensive reactions need them (p. 88).
    trained: frozenset[str] = field(default=frozenset(), kw_only=True)
    # A creature's element moves its saves against rituals (rulebook p. 118); None = none.
    element: str | None = field(default=None, kw_only=True)
    nex: int = field(default=0, kw_only=True)
    # SAN pool; 0 = no SAN tracked, as for threats (paranormal origin, rulebook p. 180).
    max_sanity: int = field(default=0, kw_only=True)
    # Out-of-combat skills combat still rolls: medicine, occultism, diplomacy (p. 41-46).
    skills: Mapping[str, CheckBonus] = field(default_factory=dict, kw_only=True)
    # Attribute values some DCs add (Cai Dentro, rulebook p. 27); empty for threats.
    attributes: Mapping[str, int] = field(default_factory=dict, kw_only=True)
    disturbing_presence: DisturbingPresence | None = field(default=None, kw_only=True)
    hit_points: int = field(init=False)
    # PE left in this combat: every combat starts with a fresh being at its maximum.
    effort_points: int = field(init=False)
    status: Status = field(init=False, default=Status.ACTIVE)
    dying_turns: int = field(init=False, default=0)
    sustained: SustainedRitual | None = field(init=False, default=None)
    trail_state: TrailState = field(init=False, default_factory=TrailState)
    sanity: int = field(init=False)
    care: CareState = field(init=False, default_factory=CareState)
    # How well this being's side plays its choices (rules.policy); run_combat sets it.
    policy: DecisionPolicy = field(init=False, default=OPTIMAL_POLICY, compare=False, repr=False)
    # The GM's mercy, shared by the threats of one combat (rules.gm_style); None = focus fire.
    gm_style: "GmStyle | None" = field(init=False, default=None, compare=False, repr=False)

    def __post_init__(self) -> None:
        if self.max_hit_points <= 0:
            raise ValueError(
                f"max_hit_points must be a positive int, got {self.max_hit_points!r} "
                f"for being {self.name!r}"
            )
        self.hit_points = self.max_hit_points
        self.effort_points = self.powers.max_effort_points
        self.sanity = self.max_sanity

    @property
    def is_active(self) -> bool:
        return self.status is Status.ACTIVE
