"""Agent builds from the demo's form choices, with legality problems in Portuguese for the GM.

Legality follows configs/rules.yaml (rulebook p. 11, 13-14, 26). Problems are returned as
readable sentences so the UI can list them; building an illegal agent raises instead.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.settings import CharacterRules
from ordem_tpk.demo.labels import ATTRIBUTE_LABELS, CLASS_LABELS, WEAPON_LABELS, label
from ordem_tpk.rules.agents import AgentBuild, ClassRules, ProtectionSpec, WeaponSpec

# Attack grades in rulebook order (p. 11); each step after "trained" needs one grade raise.
ATTACK_GRADES = ("untrained", "trained", "veteran", "expert")

# Classes trained in an attack skill by definition: a combatant is trained in Melee or
# Ranged (rulebook p. 25), so "untrained" is not a legal choice for them.
ALWAYS_TRAINED_IN_ATTACK = frozenset({"combatant"})

# A typical fighter at creation (9 points, rulebook p. 13-14); NEX increases then go to the
# attributes that matter in combat, in this order.
SUGGESTED_CREATION = {"agility": 2, "strength": 3, "intellect": 1, "presence": 1, "vigor": 2}
STRENGTH = "strength"
INCREASE_ORDER = (STRENGTH, "vigor", "agility")


@dataclass(frozen=True)
class AgentChoice:
    """What the GM picks for one agent in the form, by config names."""

    class_name: str
    nex: int
    attributes: Mapping[str, int]
    weapon_name: str
    protection_name: str | None
    attack_grade: str


def increases_at(rules: CharacterRules, nex: int) -> int:
    """Attribute increases earned up to ``nex`` (rulebook p. 26).

    ``increases_at(rules, nex=50) == 2``
    """
    return sum(nex >= mark for mark in rules.increase_at_nex)


def suggested_attributes(
    rules: CharacterRules, nex: int, focus: str = "strength"
) -> dict[str, int]:
    """A legal attribute set at ``nex`` to prefill the form, built around ``focus``.

    ``focus`` takes Strength's place in the creation points and the increase order; an
    occultist focuses Presence, its ritual DC (rulebook p. 121, docs/adr/0011).
    ``attribute_problems(rules, suggested_attributes(rules, 50, "presence"), 50) == []``
    """
    attributes = dict(SUGGESTED_CREATION)
    attributes[STRENGTH], attributes[focus] = attributes[focus], attributes[STRENGTH]
    order = [focus if name == STRENGTH else name for name in INCREASE_ORDER]
    for step in range(increases_at(rules, nex)):
        open_slots = [name for name in order if attributes[name] < rules.max_value]
        # Every combat attribute maxed: the remaining increases go to the others.
        candidates = open_slots or [
            name for name in rules.attribute_names if attributes[name] < rules.max_value
        ]
        attributes[candidates[step % len(candidates)]] += 1
    return attributes


def expected_attribute_total(rules: CharacterRules, nex: int) -> int:
    """Sum every legal attribute set has at ``nex``; lowering one to 0 adds the point back.

    ``expected_attribute_total(rules, nex=5) == 9``
    """
    creation = rules.start_value * len(rules.attribute_names) + rules.points_to_distribute
    return creation + increases_at(rules, nex)


def attribute_problems(rules: CharacterRules, attributes: Mapping[str, int], nex: int) -> list[str]:
    """Why an attribute set is illegal at ``nex``, in Portuguese; empty when legal.

    ``attribute_problems(rules, {"agility": 2, "strength": 3, ...}, nex=5) == []``
    """
    if set(attributes) != set(rules.attribute_names):
        expected = ", ".join(label(ATTRIBUTE_LABELS, name) for name in rules.attribute_names)
        return [f"Informe exatamente os atributos {expected}."]
    return (
        _range_problems(rules, attributes)
        + _zero_problems(rules, attributes)
        + _total_problems(rules, attributes, nex)
        + _creation_cap_problems(rules, attributes, nex)
    )


def _range_problems(rules: CharacterRules, attributes: Mapping[str, int]) -> list[str]:
    return [
        f"{label(ATTRIBUTE_LABELS, name)} {value} está fora do intervalo 0 a {rules.max_value}."
        for name, value in attributes.items()
        if not 0 <= value <= rules.max_value
    ]


def _zero_problems(rules: CharacterRules, attributes: Mapping[str, int]) -> list[str]:
    zeros = [label(ATTRIBUTE_LABELS, name) for name, value in attributes.items() if value == 0]
    allowed = 1 if rules.may_lower_one_to_zero else 0
    if len(zeros) <= allowed:
        return []
    return [
        f"No máximo {allowed} atributo(s) pode(m) ficar em 0 (livro p. 14); "
        f"em 0 estão: {', '.join(zeros)}."
    ]


def _total_problems(rules: CharacterRules, attributes: Mapping[str, int], nex: int) -> list[str]:
    total = sum(attributes.values())
    expected = expected_attribute_total(rules, nex)
    if total == expected:
        return []
    return [
        f"Os atributos somam {total}, mas no NEX {nex}% devem somar {expected} "
        f"({expected - increases_at(rules, nex)} na criação + {increases_at(rules, nex)} "
        "por aumento de NEX)."
    ]


def _creation_cap_problems(
    rules: CharacterRules, attributes: Mapping[str, int], nex: int
) -> list[str]:
    excess = sum(max(0, value - rules.max_at_creation) for value in attributes.values())
    available = increases_at(rules, nex)
    if excess <= available:
        return []
    return [
        f"Acima de {rules.max_at_creation} só com aumentos de NEX: os atributos precisam de "
        f"{excess} aumento(s), mas no NEX {nex}% há {available}."
    ]


def grade_problems(rules: CharacterRules, attack_grade: str, nex: int) -> list[str]:
    """Why an attack grade is unreachable at ``nex``, in Portuguese; empty when reachable.

    A veteran needs the first grade raise (NEX 35%):
    ``grade_problems(rules, "veteran", nex=20) != []``
    """
    if attack_grade not in ATTACK_GRADES:
        return [f"Grau de ataque {attack_grade!r} desconhecido; use um de {list(ATTACK_GRADES)}."]
    raises_needed = max(0, ATTACK_GRADES.index(attack_grade) - 1)
    if raises_needed == 0:
        return []
    raise_nex = rules.grade_raise_at_nex[raises_needed - 1]
    if nex >= raise_nex:
        return []
    return [f"O grau de ataque escolhido só fica disponível a partir do NEX {raise_nex}%."]


def attack_grade_options(class_name: str) -> tuple[str, ...]:
    """The attack grades the form offers ``class_name``: no "untrained" for combatants.

    >>> attack_grade_options("combatant")
    ('trained', 'veteran', 'expert')
    """
    if class_name in ALWAYS_TRAINED_IN_ATTACK:
        return ATTACK_GRADES[1:]
    return ATTACK_GRADES


def training_problems(choice: AgentChoice) -> list[str]:
    """Why the class cannot be untrained in its attack skill, in Portuguese; empty when fine.

    ``training_problems(untrained_combatant) == ["Combatente é sempre treinado ..."]``
    """
    if choice.attack_grade in attack_grade_options(choice.class_name):
        return []
    class_label = label(CLASS_LABELS, choice.class_name)
    return [f"{class_label} é sempre treinado em Luta ou Pontaria (livro p. 25)."]


def attack_grade_bonus(rules: CharacterRules, attack_grade: str) -> int:
    """The skill bonus of a grade: 0 untrained, then the configured trained/veteran/expert.

    ``attack_grade_bonus(rules, "veteran") == 10``
    """
    if attack_grade not in ATTACK_GRADES:
        raise ValueError(f"unknown attack grade {attack_grade!r}; expected one of {ATTACK_GRADES}")
    index = ATTACK_GRADES.index(attack_grade)
    return 0 if index == 0 else rules.grade_bonuses[index - 1]


def weapon_options(catalog: Catalog, class_name: str, excluded: frozenset[str]) -> list[WeaponSpec]:
    """Weapons the class is proficient with, minus ``excluded``, sorted by name.

    ``[weapon.name for weapon in weapon_options(catalog, "occultist", frozenset({"unarmed"}))]``
    """
    proficiencies = class_rules_of(catalog, class_name).proficiencies
    return [
        weapon
        for name, weapon in sorted(catalog.weapons.items())
        if weapon.proficiency in proficiencies and name not in excluded
    ]


def protection_options(catalog: Catalog, class_name: str) -> list[ProtectionSpec]:
    """Protections the class is proficient with, sorted by name.

    ``protection_options(catalog, "occultist") == []``
    """
    proficiencies = class_rules_of(catalog, class_name).proficiencies
    return [
        protection
        for _, protection in sorted(catalog.protections.items())
        if protection.proficiency in proficiencies
    ]


def class_rules_of(catalog: Catalog, class_name: str) -> ClassRules:
    """The ClassRules of ``class_name``, or ValueError naming the known classes.

    ``class_rules_of(catalog, "combatant").hit_points_initial == 20``
    """
    if class_name not in catalog.classes:
        raise ValueError(f"unknown class {class_name!r}; expected one of {sorted(catalog.classes)}")
    return catalog.classes[class_name]


def gear_problems(catalog: Catalog, choice: AgentChoice) -> list[str]:
    """Why the weapon or protection does not fit the class, in Portuguese; empty when fine.

    ``gear_problems(catalog, choice_with_sword_for_occultist) != []``
    """
    if choice.class_name not in catalog.classes:
        return [f"Classe {choice.class_name!r} desconhecida."]
    class_label = label(CLASS_LABELS, choice.class_name)
    proficient = {weapon.name for weapon in weapon_options(catalog, choice.class_name, frozenset())}
    protections = {spec.name for spec in protection_options(catalog, choice.class_name)}
    problems = []
    if choice.weapon_name not in proficient:
        weapon = label(WEAPON_LABELS, choice.weapon_name)
        problems.append(f"{class_label} não tem proficiência com {weapon}.")
    if choice.protection_name is not None and choice.protection_name not in protections:
        problems.append(f"{class_label} não tem proficiência com essa proteção.")
    return problems


def choice_problems(catalog: Catalog, rules: CharacterRules, choice: AgentChoice) -> list[str]:
    """Every legality problem of one agent choice, in Portuguese; empty when legal.

    ``choice_problems(catalog, rules, choice) == []`` before calling ``build_from_choice``.
    """
    nex_problems = [] if choice.nex in catalog.nex_levels else [f"NEX {choice.nex}% não existe."]
    return (
        nex_problems
        + attribute_problems(rules, choice.attributes, choice.nex)
        + grade_problems(rules, choice.attack_grade, choice.nex)
        + training_problems(choice)
        + gear_problems(catalog, choice)
    )


def build_from_choice(
    catalog: Catalog, rules: CharacterRules, choice: AgentChoice, name: str
) -> AgentBuild:
    """The AgentBuild of a legal choice; ValueError listing the problems otherwise.

    The attack skill follows the weapon: Melee for melee weapons, Ranged for the rest.
    ``build_from_choice(catalog, rules, choice, "agent1").grades == {"melee": 5}``
    """
    problems = choice_problems(catalog, rules, choice)
    if problems:
        raise ValueError(
            f"agent choice {choice!r} is illegal; expected no problems, got {problems}"
        )
    weapon = catalog.weapons[choice.weapon_name]
    skill = "melee" if weapon.kind == "melee" else "ranged"
    protection = catalog.protections[choice.protection_name] if choice.protection_name else None
    return AgentBuild(
        name=name,
        class_rules=catalog.classes[choice.class_name],
        nex=choice.nex,
        attributes=dict(choice.attributes),
        weapon=weapon,
        protection=protection,
        grades={skill: attack_grade_bonus(rules, choice.attack_grade)},
    )
