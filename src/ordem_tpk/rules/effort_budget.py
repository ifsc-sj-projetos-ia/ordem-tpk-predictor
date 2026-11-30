"""Spending the whole PE limit of a turn on the trail's abilities (docs/adr/0009).

``tactics`` picks one ritual or one attack with its Ataque Especial; that alone left most of
a high-NEX limit idle (20 PE at NEX 99, rulebook p. 23). Around that choice, the turn now
keeps buying trail abilities while the PE and the limit left allow it.

Each purchase scores its candidates in one currency, the expected HP of damage they add
against the enemy, and buys the best (``best_option``; on a tie the cheaper, then the first
listed; a finite ``DecisionPolicy`` draws it by softmax, docs/adr/0013). The candidates
follow what a sensible player of each trail does, in this order:
- at the turn start: Surto de Adrenalina (one more standard action), Oficial Comandante
  (each ally acts once more, for this agent's action), Discurso Motivador (the party's
  tests get dice for the scene, for this agent's action), the occultist's buff rituals (a
  party member's numbers for the scene, for this agent's action, ``rules.ritual_buffs``),
  the hex rituals (an enemy's numbers for the scene, for this agent's action,
  ``rules.ritual_hexes``),
  Amaldiçoar Arma (scene, as a move action). A scene buff counts ``SCENE_ROUNDS`` rounds of
  gain;
- on each weapon attack: the Aniquilador's techniques (Letal, Destruidor, Perfurante), the
  Atirador de Elite's aimed shot and the Energética curse, at most one of each kind;
- after the action: Ataque Extra, Amplo (the attack also hits a second enemy), Brecha na
  Guarda, Conjuração Marcial (a melee attack after a ritual) and Acelerar Ritual (a second
  ritual as a free action).
So a combatant buys actions and attacks first and technique on each of them; a specialist
spends on the speech and the aim; an occultist on the curse and a second ritual.

Left to other parts of the simulator, so a no-op here: Ataque Furtivo and Assassinar (they
need a flat-footed target, which surprise owns) and Revidar (needs a block). Healing and mind
care (heal, remove_condition, revive) are options of ``rules.healing`` the turn weighs
against its plan; the reactions (taunt, reroll) live in ``rules.trail_reactions``, halving a
hit and acting while dying in ``rules.trail_runtime``, save bonuses in ``rules.sanity``.
Rituals bought at the turn start (buff rituals, Amaldiçoar Arma) pay SAN like any cast,
on the total PE of the form (``SanityPayer``).
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field, replace
from random import Random

from ordem_tpk.rules.attack import best_attack, expected_damage
from ordem_tpk.rules.being import Attack, Being, CheckBonus, Side
from ordem_tpk.rules.damage import DamageComponent
from ordem_tpk.rules.healing import CareTurn, care_options
from ordem_tpk.rules.policy import OPTIMAL_POLICY
from ordem_tpk.rules.powers import BuffRitual, DamageRitual, HexRitual
from ordem_tpk.rules.reactions import CombatReactions
from ordem_tpk.rules.ritual_buffs import apply_buff, buff_candidates
from ordem_tpk.rules.ritual_hexes import cast_hex, hex_candidates
from ordem_tpk.rules.rituals import cast_ritual, expected_ritual_damage
from ordem_tpk.rules.sanity import pay_ritual_sanity
from ordem_tpk.rules.scoring import SCENE_ROUNDS, Option, best_option
from ordem_tpk.rules.tactics import TurnPlan, choose_ritual, expected_turn_damage, plan_turn
from ordem_tpk.rules.trail_reactions import reroll_miss, taunted_target
from ordem_tpk.rules.trail_runtime import can_spend, effects_of, pay_effort
from ordem_tpk.rules.trails import TrailEffect

# Elements Amaldiçoar Arma may take (rulebook p. 124): the one the target suffers most from.
CURSE_ELEMENTS = ("blood", "death", "knowledge", "energy")
BOOST_KINDS = frozenset(
    {"threat_range_bonus", "multiplier_bonus", "ignore_resistance", "energize", "element_bane"}
)
# "Ignores damage resistance" with no number (Energética, rulebook p. 146): more than any RD.
IGNORE_ALL_RESISTANCE = 10**6
FREE_RITUAL = "ritual_as_free_action"
# Turn-start options that are ritual casts, by name prefix: they cost SAN (p. 121).
TURN_START_RITUALS = ("buff:", "hex:", "curse_weapon")


@dataclass(frozen=True)
class TurnContext:
    """The being whose turn it is, everyone in the fight, and the dice."""

    rng: Random
    being: Being
    order: Sequence[Being]
    # Strikes go through the defensive reactions (rules.reactions); none by default.
    reactions: CombatReactions = field(default_factory=CombatReactions)

    def enemies(self) -> list[Being]:
        return enemies_of(self.being, self.order)

    def allies(self) -> list[Being]:
        return allies_of(self.being, self.order)


def enemies_of(being: Being, order: Sequence[Being]) -> list[Being]:
    """The standing beings of the other side: ``enemies_of(agent, order)`` -> threats."""
    return [other for other in order if other.side is not being.side and other.is_active]


def allies_of(being: Being, order: Sequence[Being]) -> list[Being]:
    """The standing beings of ``being``'s side, itself left out."""
    side = being.side
    return [
        other for other in order if other.side is side and other is not being and other.is_active
    ]


def attack_value(attack: Attack, target: Being) -> float:
    """Expected damage of ``attack`` on ``target``: the common currency of every score.

    ``attack_value(sword, zombie) == expected_damage(sword, zombie.defense, zombie.defenses)``
    """
    return expected_damage(attack, target.defense, target.defenses)


# Pays the SAN of a ritual cast for that many PE (rules.sanity); None casts for free.
SanityPayer = Callable[[Being, int], None] | None


def start_turn(
    being: Being, order: Sequence[Being], pay_sanity: SanityPayer = None, rng: Random | None = None
) -> int:
    """Reset the turn's PE count, buy what the turn start offers, and return how many
    standard actions the being takes this turn; rituals it buys go through ``pay_sanity``.
    Hex rituals need ``rng`` for the target's save and are not offered without it.

    ``start_turn(operator_at_nex_65, order)`` -> 2 after Surto de Adrenalina.
    """
    state = being.trail_state
    for lent_to, defense in state.lent_defense:
        lent_to.defense -= defense
    state.lent_defense.clear()
    state.spent = 0
    state.used_this_round.clear()
    state.turns += 1
    actions, state.granted_actions = 1 + state.granted_actions, 0
    enemies = enemies_of(being, order)
    powers = being.powers
    if not (powers.trail_effects or powers.buff_rituals or powers.hex_rituals) or not enemies:
        return actions
    if state.turns == 1:
        starts = effects_of(being, "extra_action")
        actions += sum(effect.frequency == "combat_start" for effect in starts)
    party = allies_of(being, order)
    return _buy_turn_start(being, (party, enemies), actions, pay_sanity, rng)


def _buy_turn_start(
    being: Being,
    sides: tuple[list[Being], list[Being]],
    actions: int,
    pay_sanity: SanityPayer,
    rng: Random | None,
) -> int:
    allies, enemies = sides
    while True:
        options = _turn_start_options(being, allies, enemies, actions)
        if rng is not None and actions >= 1:
            options += _hex_options(rng, being, [being, *allies], enemies)
        option = best_option((o for o in options if can_spend(being, o.cost)), being.policy)
        if option is None:
            return actions
        pay_effort(being, option.cost)
        if pay_sanity is not None and option.name.startswith(TURN_START_RITUALS):
            pay_sanity(being, option.cost)
        actions += option.payload()


def _turn_start_options(
    being: Being, allies: list[Being], enemies: list[Being], actions: int
) -> list[Option[Callable[[], int]]]:
    target = min(enemies, key=lambda enemy: enemy.hit_points)
    # The agent's own turn is what an action-costing option gives up; skip it when unused.
    own_kinds = {"extra_action", "dice_bonus"}
    uses_own = bool(being.powers.buff_rituals or being.powers.hex_rituals) or any(
        effect.kind in own_kinds for effect in being.powers.trail_effects
    )
    own = expected_turn_damage(being, target) if uses_own else 0.0
    options = _self_action_options(being, own)
    if actions >= 1:
        options += _command_options(being, allies, target, own)
        options += _speech_options(being, allies, target, own)
        options += _buff_options(being, [being, *allies], enemies, own)
    return options + _curse_options(being, target)


def _buff_options(
    being: Being, party: list[Being], enemies: list[Being], own: float
) -> list[Option[Callable[[], int]]]:
    target = min(enemies, key=lambda enemy: enemy.hit_points)
    return [
        Option(
            f"buff:{buff.ritual_id}", buff.cost, SCENE_ROUNDS * gain - own, _buffer(buff, member)
        )
        for buff, member, gain in buff_candidates(being, party, enemies, target)
    ]


def _hex_options(
    rng: Random, being: Being, party: list[Being], enemies: list[Being]
) -> list[Option[Callable[[], int]]]:
    target = min(enemies, key=lambda enemy: enemy.hit_points)
    own = expected_turn_damage(being, target)
    return [
        Option(
            f"hex:{hexed.ritual_id}",
            hexed.cost,
            SCENE_ROUNDS * gain - own,
            _hexer(rng, being, hexed, enemy),
        )
        for hexed, enemy, gain in hex_candidates(being, party, enemies)
    ]


def _hexer(rng: Random, being: Being, hex_ritual: HexRitual, enemy: Being) -> Callable[[], int]:
    def cast() -> int:
        cast_hex(rng, being, hex_ritual, enemy)
        return -1

    return cast


def _buffer(buff: BuffRitual, member: Being) -> Callable[[], int]:
    def cast_buff() -> int:
        apply_buff(buff, member)
        return -1

    return cast_buff


def _self_action_options(being: Being, own: float) -> list[Option[Callable[[], int]]]:
    used = being.trail_state.used_this_round
    return [
        Option(f"extra_action:{effect.cost}", effect.cost, own, _mark_extra_action(being, effect))
        for effect in effects_of(being, "extra_action")
        if effect.to == "self"
        and effect.frequency == "once_per_round"
        and f"extra_action:{effect.cost}" not in used
    ]


def _mark_extra_action(being: Being, effect: TrailEffect) -> Callable[[], int]:
    def gain_action() -> int:
        being.trail_state.used_this_round.add(f"extra_action:{effect.cost}")
        return 1

    return gain_action


def _command_options(
    being: Being, allies: list[Being], target: Being, own: float
) -> list[Option[Callable[[], int]]]:
    commands = [e for e in effects_of(being, "extra_action") if e.to == "each_ally"]
    if not commands:
        return []
    gain = sum(expected_turn_damage(ally, target) for ally in allies) - own

    def command() -> int:
        for ally in allies:
            ally.trail_state.granted_actions += 1
        return -1

    return [Option("command", effect.cost, gain, command) for effect in commands]


def _speech_options(
    being: Being, allies: list[Being], target: Being, own: float
) -> list[Option[Callable[[], int]]]:
    speeches = effects_of(being, "dice_bonus")
    if not speeches or "dice_bonus" in being.trail_state.used_this_scene:
        return []
    party = [being, *allies]
    return [
        Option(
            "dice_bonus",
            effect.cost,
            SCENE_ROUNDS * _dice_gain(party, effect.number("dice"), target) - own,
            _speak(being, party, effect.number("dice")),
        )
        for effect in speeches
    ]


def _dice_gain(party: list[Being], dice: int, target: Being) -> float:
    gain = 0.0
    for member in party:
        attack = best_attack(member, target)
        boosted = replace(attack, check=_more_dice(attack.check, dice))
        gain += attack_value(boosted, target) - attack_value(attack, target)
    return gain


def _more_dice(check: CheckBonus, dice: int) -> CheckBonus:
    return replace(check, dice=check.dice + dice)


def _speak(being: Being, party: list[Being], dice: int) -> Callable[[], int]:
    # Discurso Motivador: +dice on every skill test, attacks and saves alike (docs/adr/0009).
    def speak() -> int:
        being.trail_state.used_this_scene.add("dice_bonus")
        for member in party:
            member.attacks = tuple(
                replace(attack, check=_more_dice(attack.check, dice)) for attack in member.attacks
            )
            member.fortitude = _more_dice(member.fortitude, dice)
            member.reflexes = _more_dice(member.reflexes, dice)
            member.will = _more_dice(member.will, dice)
        return -1

    return speak


def _curse_options(being: Being, target: Being) -> list[Option[Callable[[], int]]]:
    curses = [form for form in being.powers.trail_rituals if form.extra_damage]
    if not curses or "curse_weapon" in being.trail_state.used_this_scene:
        return []
    circle = max((ritual.circle for ritual in being.powers.rituals), default=0)
    faster = [e.params.get("faster_cast") or {} for e in effects_of(being, "learn_ritual")]
    extra_cost = max((int(cast.get("extra_cost", 0)) for cast in faster), default=0)
    before = attack_value(best_attack(being, target), target)
    options = []
    for form in curses:
        if form.extra_damage is None or form.circle > circle:
            continue
        cursed = _cursed_attacks(being, form.extra_damage, target)
        gain = max(attack_value(attack, target) for attack in cursed) - before
        options.append(
            Option(
                "curse_weapon", form.cost + extra_cost, SCENE_ROUNDS * gain, _curse(being, cursed)
            )
        )
    return options


def _cursed_attacks(being: Being, dice: tuple[int, int], target: Being) -> tuple[Attack, ...]:
    def with_element(attack: Attack, element: str) -> Attack:
        extra = DamageComponent(*dice, 0, element, multiplies=False)
        return replace(attack, damage=(*attack.damage, extra))

    return tuple(
        max(
            (with_element(attack, element) for element in CURSE_ELEMENTS),
            key=lambda cursed: attack_value(cursed, target),
        )
        for attack in being.attacks
    )


def _curse(being: Being, cursed: tuple[Attack, ...]) -> Callable[[], int]:
    def curse() -> int:
        being.trail_state.used_this_scene.add("curse_weapon")
        being.attacks = cursed
        return 0

    return curse


def play_plan(context: TurnContext, plan: TurnPlan, target: Being) -> None:
    """Pay for and carry out ``plan``, then buy the follow-ups the trail offers. An agent
    first weighs caring for the party (rules.healing) against the plan; a threat's attack
    may be taunted onto another agent (Cai Dentro).

    ``play_plan(TurnContext(rng, operator, order), plan_turn(operator, zombie), zombie)``
    """
    being = context.being
    if being.side is Side.THREATS and plan.ritual is None:
        target = taunted_target(context.rng, being, plan.attack, target, context.order)
    elif _plays_care(context, plan, target):
        return
    if plan.ritual is not None:
        pay_effort(being, plan.effort_cost, for_ritual=True)
        _cast(context, plan.ritual, target)
        used = None
    else:
        pay_effort(being, plan.effort_cost)
        used = _strike(context, plan.attack, target)
    if being.powers.trail_effects:
        _follow_ups(context, used, target, after_ritual=plan.ritual is not None)


def _plays_care(context: TurnContext, plan: TurnPlan, target: Being) -> bool:
    """Play the best care action instead of ``plan`` when it is worth more; True if played."""
    care, being = context.reactions.care, context.being
    if care is None or being.side is not Side.PARTY:
        return False
    party = [member for member in context.order if member.side is being.side]
    options = care_options(CareTurn(context.rng, being, party, target, care))
    if not options:
        return False
    planned = Option("plan", plan.effort_cost, plan_value(being, plan, target), _keep_plan)
    option = best_option([planned, *options], being.policy)
    if option is None or option is planned:
        return False
    option.payload()
    return True


def _keep_plan() -> None:
    """The planned attack's payload: ``play_plan`` carries it out itself."""


def plan_value(being: Being, plan: TurnPlan, target: Being) -> float:
    """Expected damage of ``plan`` on ``target``, before any technique is bought.

    ``plan_value(fighter, plan_turn(fighter, zombie), zombie) > 0``
    """
    if plan.ritual is not None:
        return expected_ritual_damage(plan.ritual, being.powers.ritual_dc, target)
    return attack_value(plan.attack, target)


def boost_attack(being: Being, attack: Attack, target: Being, *, pay: bool = True) -> Attack:
    """``attack`` with the paid technique options worth their PE, already paid; ``pay=False``
    only previews them, ignoring the PE, to score an attack not made yet.

    ``boost_attack(annihilator, katana_attack, kerberos).multiplier`` -> 3 after Destruidor.
    """
    boosts = [e for e in being.powers.trail_effects if e.kind in BOOST_KINDS and e.cost > 0]
    while boosts:
        base = attack_value(attack, target)
        boosted = [
            (e, BOOSTS[e.kind](attack, e, target))
            for e in boosts
            if not pay or can_spend(being, e.cost)
        ]
        option = best_option(
            (
                Option(e.kind, e.cost, attack_value(better, target) - base, better)
                for e, better in boosted
            ),
            being.policy if pay else OPTIMAL_POLICY,
        )
        if option is None:
            return attack
        if pay:
            pay_effort(being, option.cost)
        attack = option.payload
        boosts = [e for e in boosts if e.kind != option.name]
    return attack


def _energized(attack: Attack, effect: TrailEffect, target: Being) -> Attack:
    # Energética: +5 on the test, no RD, every damage part becomes Energy (rulebook p. 146).
    element = str(effect.params["damage_type"])
    return replace(
        attack,
        check=replace(attack.check, bonus=attack.check.bonus + effect.number("attack_bonus")),
        damage=tuple(replace(part, damage_type=element) for part in attack.damage),
        ignore_resistance=IGNORE_ALL_RESISTANCE,
    )


def _baned(attack: Attack, effect: TrailEffect, target: Being) -> Attack:
    # Antielemento: extra dice of the weapon's type, only on a creature of that element
    # (rulebook p. 145); they do not multiply on a critical.
    if target.element != effect.params["element"]:
        return attack
    dice = DamageComponent(
        effect.number("dice"), effect.number("sides"), 0, attack.damage[0].damage_type, False
    )
    return replace(attack, damage=(*attack.damage, dice))


def _value(effect: TrailEffect) -> int:
    return effect.number("value")


# How each paid technique or curse changes one attack against ``target``.
BOOSTS: dict[str, Callable[[Attack, TrailEffect, Being], Attack]] = {
    "threat_range_bonus": lambda a, e, _: replace(a, threat_range=a.threat_range - _value(e)),
    "multiplier_bonus": lambda a, e, _: replace(a, multiplier=a.multiplier + _value(e)),
    "ignore_resistance": lambda a, e, _: replace(
        a, ignore_resistance=a.ignore_resistance + _value(e)
    ),
    "energize": _energized,
    "element_bane": _baned,
}


def _strike(context: TurnContext, attack: Attack, target: Being) -> Attack:
    being = context.being
    attack = boost_attack(being, attack, target)
    hits = context.reactions.resolve(context.rng, attack, being, target)
    if hits < attack.count and target.is_active:
        hits += reroll_miss(
            context.rng,
            context.reactions,
            attack,
            attacker=being,
            target=target,
            order=context.order,
        )
    # Gladiador Paranormal: +2 temporary PE per melee hit, up to the PE limit per scene.
    for effect in effects_of(being, "temporary_effort"):
        room = being.powers.effort_limit - being.trail_state.temporary_effort
        gained = min(effect.number("value") * hits, room)
        being.trail_state.temporary_effort += gained
        being.effort_points += gained
    return attack


def sanity_payer(rng: Random, reactions: CombatReactions) -> SanityPayer:
    """What casting a ritual costs in SAN in this combat; None without care rules.

    ``start_turn(occultist, order, sanity_payer(rng, reactions))``
    """
    care = reactions.care
    if care is None:
        return None
    return lambda caster, cost: pay_ritual_sanity(rng, caster, cost, care.sanity.ritual)


def _cast(context: TurnContext, ritual: DamageRitual, target: Being) -> None:
    pay_sanity = sanity_payer(context.rng, context.reactions)
    if pay_sanity is not None:
        pay_sanity(context.being, ritual.cost)
    enemies = context.enemies()
    cast_ritual(context.rng, context.being, ritual, enemies if ritual.area else [target])
    dropped = len(enemies) - len(context.enemies())
    # Absorver Agonia: temporary PE equal to the circle per enemy the ritual drops.
    absorbs = [e for e in effects_of(context.being, "temporary_effort") if e.params.get("circle")]
    context.being.effort_points += len(absorbs) * ritual.circle * dropped


def _follow_ups(
    context: TurnContext, used: Attack | None, target: Being, *, after_ritual: bool
) -> None:
    taken: set[str] = set()
    while context.enemies():
        options = _follow_up_options(context, used, target, after_ritual)
        fresh = [o for o in options if o.name not in taken and can_spend(context.being, o.cost)]
        option = best_option(fresh, context.being.policy)
        if option is None:
            return
        pay_effort(context.being, option.cost, for_ritual=option.name == FREE_RITUAL)
        taken.add(option.name)
        context.being.trail_state.used_this_round.add(option.name)
        option.payload()


def _follow_up_options(
    context: TurnContext, used: Attack | None, target: Being, after_ritual: bool
) -> list[Option[Callable[[], None]]]:
    being = context.being
    used_this_round = being.trail_state.used_this_round
    options = [
        option
        for effect in effects_of(being, "extra_attack")
        for option in _extra_attack_option(context, effect, used, target, after_ritual)
    ]
    options += _free_ritual_options(context)
    return [o for o in options if o.name not in used_this_round or o.name == "wide"]


def _extra_attack_option(
    context: TurnContext,
    effect: TrailEffect,
    used: Attack | None,
    target: Being,
    after_ritual: bool,
) -> list[Option[Callable[[], None]]]:
    name = effect.effect_id or f"extra_attack:{effect.condition}"
    if effect.params.get("same_attack_roll"):
        return _wide_option(context, effect, used, target)
    if not _extra_attack_allowed(context, effect, used, after_ritual):
        return []
    victim = min(context.enemies(), key=lambda enemy: enemy.hit_points)
    # Scored with the boosts it would buy, so an attack only Energética lands still counts.
    preview = boost_attack(context.being, best_attack(context.being, victim), victim, pay=False)
    score = attack_value(preview, victim)
    return [Option(name, effect.cost, score, lambda: _weapon_attack(context, victim))]


def _extra_attack_allowed(
    context: TurnContext, effect: TrailEffect, used: Attack | None, after_ritual: bool
) -> bool:
    # shortcut: Brecha na Guarda is a reaction to an ally's hit; here the agent makes the
    # extra attack on its own turn whenever an ally stands. Revidar needs a block, which the
    # defensive reactions own. Upgrade when reactions can trigger trail powers.
    allowed = {
        None: used is not None,
        # Segurar o Gatilho: weapon conditions unmet never reach the turn (rules.trail_build).
        "firearm": used is not None,
        "ally_damaged_enemy": bool(context.allies()),
        "standard_action_ritual": after_ritual and "melee" in context.being.powers.trail_conditions,
    }
    return allowed.get(effect.condition, False)


def _wide_option(
    context: TurnContext, effect: TrailEffect, used: Attack | None, target: Being
) -> list[Option[Callable[[], None]]]:
    others = [enemy for enemy in context.enemies() if enemy is not target]
    if used is None or not others:
        return []
    second = min(others, key=lambda enemy: enemy.hit_points)

    # shortcut: Amplo reuses the attack roll on the second enemy; here it rolls again, which
    # keeps each enemy's expected damage and loses only the correlation between the two.
    def hit_second() -> None:
        context.reactions.resolve(context.rng, used, context.being, second)

    return [Option("wide", effect.cost, attack_value(used, second), hit_second)]


def _weapon_attack(context: TurnContext, target: Being) -> None:
    being = context.being
    # A caster's extra attack is a weapon attack (Conjuração Marcial), never another ritual.
    if being.powers.rituals:
        plan = TurnPlan(best_attack(being, target, being.policy))
    else:

        def preview(attack: Attack) -> Attack:
            return boost_attack(being, attack, target, pay=False)

        plan = plan_turn(being, target, policy=being.policy, preview=preview)
    pay_effort(being, plan.effort_cost)
    _strike(context, plan.attack, target)


def _free_ritual_options(context: TurnContext) -> list[Option[Callable[[], None]]]:
    being, enemies = context.being, context.enemies()
    target = min(enemies, key=lambda enemy: enemy.hit_points)
    options = []
    for effect in effects_of(being, FREE_RITUAL):
        surcharge = effect.number("extra_cost")
        # The surcharge counts as spent while choosing, so the ritual must fit what is left.
        being.trail_state.spent += surcharge
        ritual = choose_ritual(
            being, target, bool(context.allies()), _sustaining(context), policy=being.policy
        )
        being.trail_state.spent -= surcharge
        if ritual is None:
            continue
        score = expected_ritual_damage(ritual, being.powers.ritual_dc, target)
        options.append(
            Option(FREE_RITUAL, ritual.cost + surcharge, score, _caster(context, ritual, target))
        )
    return options


def _sustaining(context: TurnContext) -> bool:
    return any(
        enemy.sustained and enemy.sustained.caster is context.being for enemy in context.enemies()
    )


def _caster(context: TurnContext, ritual: DamageRitual, target: Being) -> Callable[[], None]:
    return lambda: _cast(context, ritual, target)
