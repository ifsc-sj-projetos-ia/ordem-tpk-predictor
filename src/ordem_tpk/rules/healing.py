"""Care on an agent's turn: first aid, healing rituals, Paramédico, Acalmar, Equipe de Trauma
and Reanimação (configs/rules.yaml first_aid, configs/sanity.yaml, configs/powers.yaml
healing_rituals, configs/trails.yaml field_medic; docs/adr/0009).

Each is an ``Option`` in expected HP (``rules.scoring``): HP put back, plus an ally's
``fight_worth`` when the action brings it back into the fight, times the chance it works.
The turn plays the best of them only when it beats the attack it planned.
Reading choices (docs/adr/0009): healing HP wakes a dying agent but does not end dying, only
first aid (or Reanimação) does; Equipe de Trauma can end going insane.
shortcut: every agent trained in Medicine carries a medicine kit (category 0, never limited,
rulebook p. 53, 63) and nobody else does; upgrade if sheets list the kit.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from random import Random

from ordem_tpk.rules.attack import hit_probability
from ordem_tpk.rules.being import Being, CheckBonus, Status
from ordem_tpk.rules.dice import roll_dice_sum, roll_test
from ordem_tpk.rules.powers import HealingRitual
from ordem_tpk.rules.sanity import SanityRules, is_going_insane, pay_ritual_sanity, skill_check
from ordem_tpk.rules.scoring import Option, fight_worth
from ordem_tpk.rules.tactics import expected_turn_damage
from ordem_tpk.rules.trail_runtime import can_spend, effects_of, pay_effort, refresh_hurt_bonus
from ordem_tpk.rules.trails import TrailEffect
from ordem_tpk.rules.wounds import DYING_TURNS_TO_DEATH

CareOption = Option[Callable[[], None]]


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


@dataclass(frozen=True)
class CareTurn:
    """The agent acting, its party (itself included), the enemy it would attack, the dice."""

    rng: Random
    being: Being
    party: Sequence[Being]
    enemy: Being
    rules: CareRules

    def worth(self, ally: Being) -> float:
        return fight_worth(ally, self.enemy)


def care_options(turn: CareTurn) -> list[CareOption]:
    """Every care action ``turn.being`` could take now, each scored in expected HP.

    ``best_option(care_options(CareTurn(rng, medic, party, zombie, rules)))``
    """
    if not any(_needs_care(member) for member in turn.party):
        return []
    options = _first_aid_options(turn) + _calm_options(turn)
    options += _heal_options(turn) + _trail_mind_options(turn) + _revive_options(turn)
    return [option for option in options if can_spend(turn.being, option.cost)]


def _needs_care(being: Being) -> bool:
    return being.status is not Status.INSANE and (
        being.hit_points < being.max_hit_points or is_going_insane(being)
    )


def _others(turn: CareTurn, status: Status) -> list[Being]:
    return [m for m in turn.party if m is not turn.being and m.status is status]


def first_aid_check(medic: Being, rules: FirstAidRules) -> CheckBonus:
    """The medic's first-aid test: Medicine, -5 without the kit the untrained lack (p. 46).

    ``first_aid_check(untrained_agent, rules).bonus == -5``
    """
    check = skill_check(medic, rules.skill)
    if rules.skill in medic.trained:
        return check
    return CheckBonus(check.dice, check.bonus + rules.no_kit_penalty)


def _first_aid_options(turn: CareTurn) -> list[CareOption]:
    rules = turn.rules.first_aid
    check = first_aid_check(turn.being, rules)
    options = []
    for ally in _others(turn, Status.DYING):
        dc = rules.dc + rules.dc_step * ally.care.stabilized
        value = hit_probability(check, dc) * (rules.sets_hit_points_to + turn.worth(ally))
        options.append(Option("first_aid", 0, value, _stabilizer(turn, ally, check, dc)))
    return options


def _stabilizer(turn: CareTurn, ally: Being, check: CheckBonus, dc: int) -> Callable[[], None]:
    def stabilize() -> None:
        ally.care.stabilized += 1
        if roll_test(turn.rng, check.dice, check.bonus).total < dc:
            return
        ally.status = Status.ACTIVE
        ally.hit_points = max(ally.hit_points, turn.rules.first_aid.sets_hit_points_to)
        _after_care(turn.being, ally)

    return stabilize


def _calm_options(turn: CareTurn) -> list[CareOption]:
    rules = turn.rules.sanity.calm
    if rules.skill not in turn.being.trained:
        return []
    check = skill_check(turn.being, rules.skill)
    options = []
    for ally in _others(turn, Status.ACTIVE):
        if not is_going_insane(ally):
            continue
        dc = rules.dc + rules.dc_step * ally.care.calmed
        value = hit_probability(check, dc) * turn.worth(ally)
        options.append(Option("calm", 0, value, _calmer(turn, ally, check, dc)))
    return options


def _calmer(turn: CareTurn, ally: Being, check: CheckBonus, dc: int) -> Callable[[], None]:
    def calm() -> None:
        ally.care.calmed += 1
        if roll_test(turn.rng, check.dice, check.bonus).total >= dc:
            ally.sanity = max(ally.sanity, turn.rules.sanity.calm.sets_sanity_to)

    return calm


def heal_value(turn: CareTurn, target: Being, amount: float) -> float:
    """Expected HP an ``amount`` heal is worth on ``target``: the HP it can still take, plus
    the turns a dying agent at 0 HP acts once awake (p. 88; it stays dying).

    ``heal_value(turn, hurt_ally, 11.0) == min(11.0, hurt_ally's missing HP)``
    """
    value = min(amount, target.max_hit_points - target.hit_points)
    if target.status is Status.DYING and target.hit_points == 0:
        turns = max(DYING_TURNS_TO_DEATH - 1 - target.dying_turns, 0)
        value += turns * expected_turn_damage(target, turn.enemy)
    return value


def _heal_targets(turn: CareTurn) -> list[Being]:
    return [
        member
        for member in turn.party
        if member.status in (Status.ACTIVE, Status.DYING)
        and member.hit_points < member.max_hit_points
    ]


def _heal_options(turn: CareTurn) -> list[CareOption]:
    options = []
    for target in _heal_targets(turn):
        options += _ritual_heal_options(turn, target)
        options += [
            option
            for effect in effects_of(turn.being, "heal")
            for option in _paramedic_options(turn, effect, target)
        ]
    return options


def _ritual_heal_options(turn: CareTurn, target: Being) -> list[CareOption]:
    caster = turn.being
    options = []
    for ritual in caster.powers.healing_rituals:
        if not can_spend(caster, ritual.cost, for_ritual=True):
            continue
        if ritual.heal is not None:
            value = heal_value(turn, target, ritual.heal.average)
        elif target is caster:
            continue
        else:
            moved = _transfer(ritual, caster, target)
            # The party only gains when the HP wake a dying ally: the caster pays them all.
            value = heal_value(turn, target, moved) - moved
        options.append(Option(ritual.ritual_id, 0, value, _ritualist(turn, ritual, target)))
    return options


def _ritualist(turn: CareTurn, ritual: HealingRitual, target: Being) -> Callable[[], None]:
    def cast() -> None:
        caster = turn.being
        pay_effort(caster, ritual.cost, for_ritual=True)
        pay_ritual_sanity(turn.rng, caster, ritual.cost, turn.rules.sanity.ritual)
        if ritual.heal is not None:
            heal = ritual.heal
            amount = roll_dice_sum(turn.rng, heal.dice, heal.sides) + heal.bonus
        else:
            amount = _transfer(ritual, caster, target)
            caster.hit_points -= amount
            refresh_hurt_bonus(caster)
        restore_hit_points(target, amount)
        _after_care(caster, target)

    return cast


def _transfer(ritual: HealingRitual, caster: Being, target: Being) -> int:
    # Transfusão Vital: up to the max, never below 1 HP for the caster (p. 142).
    missing = target.max_hit_points - target.hit_points
    return max(min(ritual.transfer_max, caster.hit_points - 1, missing), 0)


def _paramedic_options(turn: CareTurn, effect: TrailEffect, target: Being) -> list[CareOption]:
    steps = effect.params.get("extra_dice_at_nex", ())
    options = []
    for extra in range(sum(turn.being.nex >= nex for nex in steps) + 1):
        dice = effect.number("dice") + extra
        cost = effect.cost + extra * effect.number("extra_die_cost")
        amount = dice * (effect.number("sides") + 1) / 2
        payload = _paramedic(turn, target, dice, effect.number("sides"), cost)
        options.append(Option("paramedic", cost, heal_value(turn, target, amount), payload))
    return options


def _paramedic(  # noqa: PLR0913 - the heal's target, dice and price
    turn: CareTurn, target: Being, dice: int, sides: int, cost: int
) -> Callable[[], None]:
    def heal() -> None:
        pay_effort(turn.being, cost)
        restore_hit_points(target, roll_dice_sum(turn.rng, dice, sides))
        _after_care(turn.being, target)

    return heal


def restore_hit_points(target: Being, amount: int) -> None:
    """Heal ``amount`` HP up to the max; a dying agent wakes but stays dying (p. 88).

    ``restore_hit_points(ally, 11)``
    """
    target.hit_points = min(target.hit_points + amount, target.max_hit_points)
    refresh_hurt_bonus(target)


def _trail_mind_options(turn: CareTurn) -> list[CareOption]:
    # Equipe de Trauma removes a negative condition but dying; going insane is the one the
    # simulator tracks, and ending it leaves the ally at SAN 1 like Acalmar (docs/adr/0009).
    removers = effects_of(turn.being, "remove_condition")
    return [
        Option("remove_condition", effect.cost, turn.worth(ally), _trauma_care(turn, ally, effect))
        for effect in removers
        for ally in _others(turn, Status.ACTIVE)
        if is_going_insane(ally)
    ]


def _trauma_care(turn: CareTurn, ally: Being, effect: TrailEffect) -> Callable[[], None]:
    def remove() -> None:
        pay_effort(turn.being, effect.cost)
        ally.sanity = max(ally.sanity, turn.rules.sanity.calm.sets_sanity_to)
        _after_care(turn.being, ally)

    return remove


def _revive_options(turn: CareTurn) -> list[CareOption]:
    being = turn.being
    if "revive" in being.trail_state.used_this_scene:
        return []
    return [
        Option(
            "revive",
            effect.cost,
            effect.number("returns_at_hit_points") + turn.worth(ally),
            _reviver(turn, ally, effect),
        )
        for effect in effects_of(being, "revive")
        for ally in _others(turn, Status.DEAD)
        if not ally.care.massive_drop
    ]


def _reviver(turn: CareTurn, ally: Being, effect: TrailEffect) -> Callable[[], None]:
    def revive() -> None:
        pay_effort(turn.being, effect.cost)
        turn.being.trail_state.used_this_scene.add("revive")
        # Back conscious and not dying, at 1 HP: the book gives no HP (docs/adr/0009).
        ally.status = Status.ACTIVE
        ally.dying_turns = 0
        ally.hit_points = effect.number("returns_at_hit_points")
        refresh_hurt_bonus(ally)

    return revive


def _after_care(carer: Being, ally: Being) -> None:
    """Resgate (rulebook p. 31): after healing an ally, both get Defense until the carer's
    next turn starts (``effort_budget.start_turn`` takes it back)."""
    if ally is carer:
        return
    rescues = [e for e in effects_of(carer, "defense_bonus") if e.condition == "after_heal"]
    for effect in rescues:
        value = effect.number("value")
        for being in (carer, ally):
            being.defense += value
            carer.trail_state.lent_defense.append((being, value))
