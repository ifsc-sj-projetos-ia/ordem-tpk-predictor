"""Class powers that grow with NEX: effort points, Ataque Especial and damage rituals.

The class-wide numbers come from configs/rules.yaml and configs/powers.yaml (docs/adr/0008);
``agent_powers`` resolves them for one agent at one NEX.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.trails import TrailEffect, TrailRitual

EFFORT_LIMIT_TERM = "effort_limit"


@dataclass(frozen=True)
class AttackBoost:
    """One step of the combatant's Ataque Especial: ``cost`` PE for +``bonus`` on the attack
    test or on the damage roll (rulebook p. 24)."""

    from_nex: int
    cost: int
    bonus: int


@dataclass(frozen=True)
class DamageRitual:
    """A direct-damage ritual in one of its forms (rulebook p. 119-132, docs/adr/0008).

    The rolled damage is multiplied by ``times``; each target rolls ``save`` against the
    caster's ritual DC and takes ``pass_damage`` when set, else half (``half_on_save``) or
    nothing, on a success. ``save`` "none" never lets the target save.
    """

    ritual_id: str
    circle: int
    from_nex: int
    cost: int
    damage: DamageComponent
    save: str
    times: int = 1
    half_on_save: bool = True
    # Flat damage added once after ``times`` (Ritual Potente, rulebook p. 34).
    bonus: int = 0
    # Hits every enemy instead of one target (targets: all_in_area).
    area: bool = False
    hits_allies: bool = False
    # Strikes again on each target turn while the caster pays 1 PE (rulebook p. 120, 132).
    sustained: bool = False
    # basic, discente or verdadeiro; an advanced form must fit the PE limit (p. 121).
    form: str = "basic"
    # What a passed "parcial" save deals instead, e.g. Inexistir's 2d12 (p. 134).
    pass_damage: DamageComponent | None = None
    # The ritual's element and the creature element it oppresses: a creature of
    # ``oppresses`` saves with ``element_save_dice`` fewer dice, one of ``element`` with
    # that many more (p. 118).
    element: str = ""
    oppresses: str = ""
    element_save_dice: int = 0


@dataclass(frozen=True)
class BuffRitual:
    """A scene buff ritual in one form (rulebook p. 125, 136): what it adds to the party
    member it lands on. ``to`` is "self" (the caster only) or "any" party member; a melee
    buff changes only melee attacks; ``attribute_bonus`` is that much more Strength or
    Agility: as many d20 more on attacks, and that much more melee damage.
    """

    ritual_id: str
    form: str
    circle: int
    from_nex: int
    cost: int
    to: str = "any"
    melee_only: bool = False
    attack_bonus: int = 0
    damage_bonus: int = 0
    threat_range_bonus: int = 0
    attribute_bonus: int = 0
    defense_bonus: int = 0
    # Added to ballistic, slashing, impact and piercing RD.
    physical_resistance: int = 0
    # One more melee attack after each Agredir (Ódio Incontrolável discente).
    extra_melee_attack: bool = False
    # The target cannot cast rituals while it lasts, so casters never take it.
    bars_casting: bool = False
    # Illusory copies (Embaralhar, p. 131): each attack that misses the member takes one
    # away and its share of ``defense_bonus`` with it.
    images: int = 0


@dataclass(frozen=True)
class Hex:
    """What a hex ritual leaves on one enemy for the scene (conditions, rulebook p. 310-311):
    d20 lost on its attack tests and on its Fortitude and Reflexes saves (fraco, debilitado),
    and a Defense change (vulnerável -2)."""

    attack_dice: int = 0
    physical_save_dice: int = 0
    defense: int = 0


@dataclass(frozen=True)
class HexRitual:
    """A ritual that weakens one enemy for the scene, in one form (Espirais da Perdição,
    Definhar; rulebook p. 129, 132). The target saves with ``save`` against the ritual DC
    ("none": it cannot) and takes ``on_pass`` instead of ``on_fail`` when it passes; the
    element fields move its save as a damage ritual's do (p. 118).

    >>> HexRitual("doom_spirals", "basic", 1, 5, 1, "none", Hex(attack_dice=1)).on_pass
    Hex(attack_dice=0, physical_save_dice=0, defense=0)
    """

    ritual_id: str
    form: str
    circle: int
    from_nex: int
    cost: int
    save: str
    on_fail: Hex
    on_pass: Hex = Hex()
    element: str = ""
    oppresses: str = ""
    element_save_dice: int = 0


@dataclass(frozen=True)
class HealingRitual:
    """A healing ritual form (rulebook p. 126, 142): heals ``heal`` HP, or moves up to
    ``transfer_max`` HP from the caster (never below 1 HP) to the target.

    >>> HealingRitual("scarring", 1, 5, 1, heal=DamageComponent(3, 8, 3, "healing")).circle
    1
    """

    ritual_id: str
    circle: int
    from_nex: int
    cost: int
    heal: DamageComponent | None = None
    transfer_max: int = 0


@dataclass(frozen=True)
class ClassPowers:
    """A class's power progression, before any NEX is chosen; the default has no powers."""

    effort_initial: int = 0
    effort_per_level: int = 0
    special_attack: tuple[AttackBoost, ...] = ()
    # (from_nex, PE limit per turn) in ascending NEX (rulebook p. 23).
    effort_limits: tuple[tuple[int, int], ...] = ()
    rituals: tuple[DamageRitual, ...] = ()
    buff_rituals: tuple[BuffRitual, ...] = ()
    hex_rituals: tuple[HexRitual, ...] = ()
    healing_rituals: tuple[HealingRitual, ...] = ()
    ritual_dc_base: int = 0
    # Each term is "effort_limit" or an attribute name (rulebook p. 78, 121).
    ritual_dc_terms: tuple[str, ...] = ()
    # Proficiency -> NEX the class gains it at, e.g. combatant heavy protection (p. 25).
    proficiency_unlocks: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Powers:
    """What one agent can spend in combat; threats keep the empty default."""

    max_effort_points: int = 0
    effort_limit: int = 0
    special_attack: tuple[AttackBoost, ...] = ()
    rituals: tuple[DamageRitual, ...] = ()
    buff_rituals: tuple[BuffRitual, ...] = ()
    hex_rituals: tuple[HexRitual, ...] = ()
    healing_rituals: tuple[HealingRitual, ...] = ()
    ritual_dc: int = 0
    # Trail effects spent or checked during combat (docs/adr/0009); the passive ones are
    # already in the being's numbers (rules.trail_build).
    trail_effects: tuple[TrailEffect, ...] = ()
    # Ritual forms the trail teaches, e.g. Amaldiçoar Arma (configs/trails.yaml).
    trail_rituals: tuple[TrailRitual, ...] = ()
    # Added to the PE limit only when the PE go to rituals (Presença Poderosa, p. 35).
    ritual_effort_bonus: int = 0
    # Trail conditions the agent's weapon and training meet (rules.trail_build).
    trail_conditions: frozenset[str] = frozenset()


def effort_limit_at(limits: Sequence[tuple[int, int]], nex: int) -> int:
    """The PE limit per turn at ``nex``: the last step whose NEX is reached, else 0.

    >>> effort_limit_at([(5, 1), (10, 2)], 15)
    2
    """
    reached = [limit for from_nex, limit in limits if nex >= from_nex]
    return reached[-1] if reached else 0


def agent_powers(
    powers: ClassPowers, nex: int, levels_after_first: int, attributes: Mapping[str, int]
) -> Powers:
    """The powers of an agent at ``nex``: PE = initial + Presence, then per level + Presence
    (rulebook p. 25, 29, 33), the Ataque Especial steps and rituals already reached, and the
    ritual DC, base plus its terms (p. 78, 121).

    >>> agent_powers(ClassPowers(2, 2), 10, 1, {"presence": 1}).max_effort_points
    6
    """
    presence = attributes["presence"]
    effort = powers.effort_initial + presence
    effort += levels_after_first * (powers.effort_per_level + presence)
    limit = effort_limit_at(powers.effort_limits, nex)
    dc_terms = (_dc_term(term, limit, attributes) for term in powers.ritual_dc_terms)
    return Powers(
        max_effort_points=effort,
        effort_limit=limit,
        special_attack=tuple(step for step in powers.special_attack if nex >= step.from_nex),
        rituals=tuple(ritual for ritual in powers.rituals if nex >= ritual.from_nex),
        buff_rituals=tuple(buff for buff in powers.buff_rituals if nex >= buff.from_nex),
        hex_rituals=tuple(
            hex_ritual for hex_ritual in powers.hex_rituals if nex >= hex_ritual.from_nex
        ),
        healing_rituals=tuple(r for r in powers.healing_rituals if nex >= r.from_nex),
        ritual_dc=powers.ritual_dc_base + sum(dc_terms),
    )


def _dc_term(term: str, limit: int, attributes: Mapping[str, int]) -> int:
    if term == EFFORT_LIMIT_TERM:
        return limit
    if term not in attributes:
        raise ValueError(
            f"ritual DC term {term!r} is unknown; expected {EFFORT_LIMIT_TERM!r} or one of "
            f"{sorted(attributes)}"
        )
    return attributes[term]
