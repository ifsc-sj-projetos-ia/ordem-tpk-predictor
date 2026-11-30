"""Rules check of an adventure sheet, in plain Portuguese, and its build for the simulator.

Legality follows configs/rules.yaml (rulebook p. 11, 13-14, 26, 54, 62) and the item limits
per rank in configs/encounters.yaml (rulebook p. 52, rank assumed from NEX, docs/adr/0005).
"""

from collections import Counter
from collections.abc import Mapping
from dataclasses import replace

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.characters import TRAIL_FROM_NEX
from ordem_tpk.dataset.settings import CharacterRules, SamplingSettings, item_limits_at
from ordem_tpk.demo.labels import (
    ATTRIBUTE_LABELS,
    CLASS_LABELS,
    GRADE_LABELS,
    PROTECTION_LABELS,
    SKILL_LABELS,
    WEAPON_LABELS,
)
from ordem_tpk.demo.labels import label as pt_label
from ordem_tpk.demo.party_form import (
    ALWAYS_TRAINED_IN_ATTACK,
    ATTACK_GRADES,
    attack_grade_bonus,
    attribute_problems,
)
from ordem_tpk.rules.agents import (
    AgentBuild,
    ClassRules,
    StatOverrides,
    WeaponSpec,
    has_proficiency,
)
from ordem_tpk.rules.trail_build import agent_conditions, trail_grants_proficiency
from ordem_tpk.rules.trails import TRAIL_REQUIRED_SKILLS, Trail, category_reduction
from ordem_tpk.sheets.gear_legality import (
    gear_categories,
    modification_problems,
    power_problems,
    sheet_class_powers,
    sheet_gear,
)
from ordem_tpk.sheets.sheet import AgentSheet, SheetOverrides

# The skills a sheet grades: combat (rulebook p. 11, 15, 82, 88) and the ones combat still
# rolls, for first aid, the SAN cost of rituals and Acalmar (p. 44-46).
COMBAT_SKILLS = (
    "melee",
    "ranged",
    "fortitude",
    "reflexes",
    "will",
    "initiative",
    "medicine",
    "occultism",
    "diplomacy",
)
ROMAN_CATEGORIES = ("0", "I", "II", "III", "IV")


def sheet_problems(catalog: Catalog, settings: SamplingSettings, sheet: AgentSheet) -> list[str]:
    """Every rules problem of one sheet, in Portuguese, prefixed by the agent's name.

    ``sheet_problems(catalog, settings, sheet) == []`` before ``build_from_sheet``.
    """
    return [
        f"{sheet.name}: {problem}" for _, problem in sheet_field_problems(catalog, settings, sheet)
    ]


def sheet_field_problems(
    catalog: Catalog, settings: SamplingSettings, sheet: AgentSheet
) -> list[tuple[str, str]]:
    """Every rules problem of one sheet as ``(sheet field, Portuguese message)``.

    The field is the sheet key the GM must change (``"attributes"``, ``"weapon"``...), so a
    form can show the message next to it.
    ``sheet_field_problems(catalog, settings, sheet) == [("nex", "NEX 7% não existe; ...")]``
    """
    rules = settings.character_rules
    groups = (
        ("class", _class_problems(catalog, sheet)),
        ("nex", _nex_problems(catalog, sheet)),
        ("attributes", attribute_problems(rules, sheet.attributes, sheet.nex)),
        (
            "grades",
            skill_grade_problems(rules, sheet.grades, sheet.nex)
            + grade_raise_count_problems(rules, sheet.grades, sheet.attributes)
            + attack_training_problems(sheet),
        ),
        (
            "weapon",
            _weapon_problems(catalog, sheet) + _item_limit_problems(catalog, settings, sheet),
        ),
        ("protection", _protection_problems(catalog, sheet)),
        ("trail", _trail_problems(catalog, sheet)),
        ("modifications", modification_problems(catalog, sheet)),
        ("powers", power_problems(catalog, sheet)),
        ("overrides", override_problems(sheet.overrides)),
    )
    return [(field, problem) for field, problems in groups for problem in problems]


def _class_problems(catalog: Catalog, sheet: AgentSheet) -> list[str]:
    if sheet.class_name in catalog.classes:
        return []
    known = [pt_label(CLASS_LABELS, name) for name in sorted(catalog.classes)]
    return [f"Classe '{sheet.class_name}' não existe; use uma de {known}."]


def _nex_problems(catalog: Catalog, sheet: AgentSheet) -> list[str]:
    if sheet.nex in catalog.nex_levels:
        return []
    return [f"NEX {sheet.nex}% não existe; use um de {list(catalog.nex_levels)}."]


def skill_grade_problems(rules: CharacterRules, grades: Mapping[str, str], nex: int) -> list[str]:
    """Unknown skills or grades, and grades the NEX does not reach yet (rulebook p. 26).

    ``skill_grade_problems(rules, {"melee": "veteran"}, nex=20)``
    -> ``["Grau de Luta 'Veterano' exige NEX ≥ 35%; a ficha tem NEX 20%."]``
    """
    problems = [
        f"Perícia '{skill}' não é de combate; use uma de {list(COMBAT_SKILLS)}."
        for skill in grades
        if skill not in COMBAT_SKILLS
    ]
    for skill, grade in grades.items():
        problems += _grade_problem(rules, skill, grade, nex)
    return problems


def attack_training_problems(sheet: AgentSheet) -> list[str]:
    """A combatant without a trained attack skill, in Portuguese (rulebook p. 25).

    ``attack_training_problems(combatant_with_no_grades) == ["Combatente é sempre ..."]``
    """
    if sheet.class_name not in ALWAYS_TRAINED_IN_ATTACK:
        return []
    if any(sheet.grades.get(skill, "untrained") != "untrained" for skill in ("melee", "ranged")):
        return []
    class_label = pt_label(CLASS_LABELS, sheet.class_name)
    return [f"{class_label} é sempre treinado em Luta ou Pontaria (livro p. 25)."]


def grade_raise_count_problems(
    rules: CharacterRules, grades: Mapping[str, str], attributes: Mapping[str, int]
) -> list[str]:
    """Skills raised past what the grade raises allow (rulebook p. 26).

    Each raise (NEX 35% and 70%) moves up only 2 + Intellect trained skills by one grade, so
    at most that many skills are veteran or better, and at most that many are expert.
    ``grade_raise_count_problems(rules, {"melee": "veteran", ...}, {"intellect": 0, ...})``
    """
    allowed = rules.grade_raise_skill_base + attributes.get(rules.grade_raise_skill_attribute, 0)
    problems = []
    for raise_number, raise_nex in enumerate(rules.grade_raise_at_nex, start=1):
        grade = ATTACK_GRADES[raise_number + 1]
        raised = [
            SKILL_LABELS.get(skill, skill)
            for skill, name in grades.items()
            if name in ATTACK_GRADES and ATTACK_GRADES.index(name) >= raise_number + 1
        ]
        if len(raised) > allowed:
            problems.append(_raise_count_message(rules, raised, grade, raise_nex, allowed))
    return problems


def _raise_count_message(
    rules: CharacterRules, raised: list[str], grade: str, raise_nex: int, allowed: int
) -> str:
    attribute = pt_label(ATTRIBUTE_LABELS, rules.grade_raise_skill_attribute)
    return (
        f"{len(raised)} perícias chegaram a {pt_label(GRADE_LABELS, grade)} ou mais "
        f"({', '.join(raised)}), mas o aumento de grau do NEX {raise_nex}% sobe só "
        f"{rules.grade_raise_skill_base} + {attribute} = {allowed} perícia(s) (livro p. 26)."
    )


def _grade_problem(rules: CharacterRules, skill: str, grade: str, nex: int) -> list[str]:
    skill_label = SKILL_LABELS.get(skill, skill)
    if grade not in ATTACK_GRADES:
        return [f"Grau de {skill_label} '{grade}' não existe; use um de {list(ATTACK_GRADES)}."]
    raises_needed = max(0, ATTACK_GRADES.index(grade) - 1)
    if raises_needed == 0 or nex >= rules.grade_raise_at_nex[raises_needed - 1]:
        return []
    return [
        f"Grau de {skill_label} '{pt_label(GRADE_LABELS, grade)}' exige NEX ≥ "
        f"{rules.grade_raise_at_nex[raises_needed - 1]}%; a ficha tem NEX {nex}%."
    ]


def _weapon_problems(catalog: Catalog, sheet: AgentSheet) -> list[str]:
    weapon = catalog.weapons.get(sheet.weapon)
    if weapon is None:
        return [f"Arma '{sheet.weapon}' não existe; use uma de {sorted(catalog.weapons)}."]
    class_rules = catalog.classes.get(sheet.class_name)
    if class_rules and not _proficient(
        class_rules, weapon, _sheet_trail(catalog, sheet), sheet.nex
    ):
        class_label = pt_label(CLASS_LABELS, sheet.class_name)
        return [f"{class_label} não sabe usar {pt_label(WEAPON_LABELS, weapon.name)}."]
    return []


def _proficient(class_rules: ClassRules, weapon: WeaponSpec, trail: Trail | None, nex: int) -> bool:
    # Mira de Elite makes a sniper proficient with long-bullet rifles (rulebook p. 30), and
    # class powers (Armamento Pesado...) ride on the trail from _sheet_trail.
    conditions = agent_conditions(weapon.kind, weapon.damage_type, weapon.ammo, aims=False)
    return weapon.proficiency in class_rules.proficiencies or trail_grants_proficiency(
        trail, nex, conditions, weapon.proficiency
    )


def _trail_problems(catalog: Catalog, sheet: AgentSheet) -> list[str]:
    if sheet.trail is None:
        return []
    trails = catalog.trails.get(sheet.class_name, {})
    class_label = pt_label(CLASS_LABELS, sheet.class_name)
    if sheet.trail not in trails:
        return [f"Trilha '{sheet.trail}' não é de {class_label}; use uma de {sorted(trails)}."]
    if sheet.nex < TRAIL_FROM_NEX:
        return [f"A trilha vem no NEX {TRAIL_FROM_NEX}%; a ficha tem NEX {sheet.nex}%."]
    skill = TRAIL_REQUIRED_SKILLS.get(sheet.trail)
    if skill is None or sheet.grades.get(skill, "untrained") != "untrained":
        return []
    return [f"A trilha '{sheet.trail}' pede {SKILL_LABELS[skill]} treinada (livro p. 31)."]


def _protection_problems(catalog: Catalog, sheet: AgentSheet) -> list[str]:
    if sheet.protection is None:
        return []
    protection = catalog.protections.get(sheet.protection)
    if protection is None:
        known = sorted(catalog.protections)
        return [f"Proteção '{sheet.protection}' não existe; use uma de {known} ou nenhuma."]
    class_rules = catalog.classes.get(sheet.class_name)
    if class_rules and not has_proficiency(class_rules, protection.proficiency, sheet.nex):
        class_label = pt_label(CLASS_LABELS, sheet.class_name)
        return [f"{class_label} não sabe usar {pt_label(PROTECTION_LABELS, protection.name)}."]
    return []


def _item_limit_problems(
    catalog: Catalog, settings: SamplingSettings, sheet: AgentSheet
) -> list[str]:
    used = Counter(category for category in _item_categories(catalog, sheet) if category > 0)
    limits = item_limits_at(settings, sheet.nex)
    return [
        f"Os itens somam {count} item(ns) de categoria {ROMAN_CATEGORIES[category]}, "
        f"mas no NEX {sheet.nex}% a patente permite {limits.get(category, 0)} (livro p. 52)."
        for category, count in sorted(used.items())
        if count > limits.get(category, 0)
    ]


def _item_categories(catalog: Catalog, sheet: AgentSheet) -> list[int]:
    # The favorite weapon counts categories lower (Aniquilador, rulebook p. 26).
    reduction = category_reduction(_chosen_trail(catalog, sheet), sheet.nex)
    return gear_categories(catalog, sheet, reduction)


def _chosen_trail(catalog: Catalog, sheet: AgentSheet) -> Trail | None:
    return catalog.trails.get(sheet.class_name, {}).get(sheet.trail or "")


def _sheet_trail(catalog: Catalog, sheet: AgentSheet) -> Trail | None:
    # The chosen trail with the sheet's class powers folded in, as rules.agents does.
    trail, powers = _chosen_trail(catalog, sheet), sheet_class_powers(catalog, sheet)
    if not powers:
        return trail
    base = trail or Trail("", sheet.class_name, ())
    return replace(base, powers=(*base.powers, *(power.as_trail_power() for power in powers)))


def override_problems(overrides: SheetOverrides) -> list[str]:
    """Adjusted values no being can have: PV below 1, negative Defense or resistance.

    ``override_problems(SheetOverrides(max_hit_points=Adjustment(0))) != []``
    """
    problems = []
    if overrides.max_hit_points and overrides.max_hit_points.value < 1:
        problems.append(f"Ajuste de PV máximo deve ser ≥ 1; veio {overrides.max_hit_points.value}.")
    if overrides.defense and overrides.defense.value < 0:
        problems.append(f"Ajuste de Defesa deve ser ≥ 0; veio {overrides.defense.value}.")
    resistances = overrides.resistances.value if overrides.resistances else {}
    problems += [
        f"Ajuste de resistência a '{kind}' deve ser ≥ 0; veio {value}."
        for kind, value in resistances.items()
        if value < 0
    ]
    return problems


def build_from_sheet(catalog: Catalog, settings: SamplingSettings, sheet: AgentSheet) -> AgentBuild:
    """The simulator build of a legal sheet; ValueError listing the problems otherwise.

    ``build_from_sheet(catalog, settings, sheet).overrides.defense``
    """
    problems = sheet_problems(catalog, settings, sheet)
    if problems:
        raise ValueError(f"sheet {sheet.name!r} is illegal; expected no problems, got {problems}")
    rules, gear = settings.character_rules, sheet_gear(catalog, sheet)
    return AgentBuild(
        name=sheet.name,
        class_rules=catalog.classes[sheet.class_name],
        nex=sheet.nex,
        attributes=dict(sheet.attributes),
        weapon=catalog.weapons[sheet.weapon],
        protection=catalog.protections[sheet.protection] if sheet.protection else None,
        grades={skill: attack_grade_bonus(rules, grade) for skill, grade in sheet.grades.items()},
        overrides=stat_overrides(sheet.overrides),
        trail=_chosen_trail(catalog, sheet),
        weapon_modifications=gear.weapon,
        protection_modifications=gear.protection,
        accessory_curses=gear.accessory,
        class_powers=sheet_class_powers(catalog, sheet),
    )


def stat_overrides(overrides: SheetOverrides) -> StatOverrides:
    """The simulator's overrides: the sheet's adjusted values without their notes.

    ``stat_overrides(SheetOverrides(defense=Adjustment(20, "Escudo"))).defense == 20``
    """
    return StatOverrides(
        **{name: getattr(overrides, name).value for name in overrides.set_fields()}
    )
