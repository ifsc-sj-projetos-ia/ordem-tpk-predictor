"""Rules check of an adventure sheet, in plain Portuguese, and its build for the simulator.

Legality follows configs/rules.yaml (rulebook p. 11, 13-14, 26, 54, 62) and the item limits
per rank in configs/encounters.yaml (rulebook p. 52, rank assumed from NEX, docs/adr/0005).
"""

from collections import Counter
from collections.abc import Mapping

from ordem_tpk.catalog.model import Catalog
from ordem_tpk.dataset.settings import CharacterRules, SamplingSettings, item_limits_at
from ordem_tpk.demo.labels import CLASS_LABELS, GRADE_LABELS, PROTECTION_LABELS, WEAPON_LABELS
from ordem_tpk.demo.labels import label as pt_label
from ordem_tpk.demo.party_form import ATTACK_GRADES, attack_grade_bonus, attribute_problems
from ordem_tpk.rules.agents import AgentBuild, StatOverrides
from ordem_tpk.sheets.sheet import AgentSheet, SheetOverrides

# The four combat skills a sheet grades (rulebook p. 11, 15, 82).
COMBAT_SKILLS = ("melee", "ranged", "fortitude", "initiative")
SKILL_LABELS: Mapping[str, str] = {
    "melee": "Luta",
    "ranged": "Pontaria",
    "fortitude": "Fortitude",
    "initiative": "Iniciativa",
}
ROMAN_CATEGORIES = ("0", "I", "II", "III", "IV")


def sheet_problems(catalog: Catalog, settings: SamplingSettings, sheet: AgentSheet) -> list[str]:
    """Every rules problem of one sheet, in Portuguese, prefixed by the agent's name.

    ``sheet_problems(catalog, settings, sheet) == []`` before ``build_from_sheet``.
    """
    rules = settings.character_rules
    problems = (
        _class_and_nex_problems(catalog, sheet)
        + attribute_problems(rules, sheet.attributes, sheet.nex)
        + skill_grade_problems(rules, sheet.grades, sheet.nex)
        + _gear_problems(catalog, sheet)
        + _item_limit_problems(catalog, settings, sheet)
        + override_problems(sheet.overrides)
    )
    return [f"{sheet.name}: {problem}" for problem in problems]


def _class_and_nex_problems(catalog: Catalog, sheet: AgentSheet) -> list[str]:
    problems = []
    if sheet.class_name not in catalog.classes:
        known = [pt_label(CLASS_LABELS, name) for name in sorted(catalog.classes)]
        problems.append(f"Classe '{sheet.class_name}' não existe; use uma de {known}.")
    if sheet.nex not in catalog.nex_levels:
        problems.append(f"NEX {sheet.nex}% não existe; use um de {list(catalog.nex_levels)}.")
    return problems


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


def _gear_problems(catalog: Catalog, sheet: AgentSheet) -> list[str]:
    class_rules = catalog.classes.get(sheet.class_name)
    proficiencies = class_rules.proficiencies if class_rules else frozenset()
    class_label = pt_label(CLASS_LABELS, sheet.class_name)
    problems = []
    weapon = catalog.weapons.get(sheet.weapon)
    if weapon is None:
        problems.append(f"Arma '{sheet.weapon}' não existe; use uma de {sorted(catalog.weapons)}.")
    elif class_rules and weapon.proficiency not in proficiencies:
        problems.append(f"{class_label} não sabe usar {pt_label(WEAPON_LABELS, weapon.name)}.")
    problems += _protection_problems(catalog, sheet, proficiencies, class_label)
    return problems


def _protection_problems(
    catalog: Catalog, sheet: AgentSheet, proficiencies: frozenset[str], class_label: str
) -> list[str]:
    if sheet.protection is None:
        return []
    protection = catalog.protections.get(sheet.protection)
    if protection is None:
        known = sorted(catalog.protections)
        return [f"Proteção '{sheet.protection}' não existe; use uma de {known} ou nenhuma."]
    if sheet.class_name in catalog.classes and protection.proficiency not in proficiencies:
        shown = pt_label(PROTECTION_LABELS, protection.name)
        return [f"{class_label} não sabe usar {shown}."]
    return []


def _item_limit_problems(
    catalog: Catalog, settings: SamplingSettings, sheet: AgentSheet
) -> list[str]:
    used = Counter(category for category in _item_categories(catalog, sheet) if category > 0)
    limits = item_limits_at(settings, sheet.nex)
    return [
        f"Arma e proteção somam {count} item(ns) de categoria {ROMAN_CATEGORIES[category]}, "
        f"mas no NEX {sheet.nex}% a patente permite {limits.get(category, 0)} (livro p. 52)."
        for category, count in sorted(used.items())
        if count > limits.get(category, 0)
    ]


def _item_categories(catalog: Catalog, sheet: AgentSheet) -> list[int]:
    weapon = catalog.weapons.get(sheet.weapon)
    protection = catalog.protections.get(sheet.protection or "")
    return [item.category for item in (weapon, protection) if item is not None]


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
    rules = settings.character_rules
    return AgentBuild(
        name=sheet.name,
        class_rules=catalog.classes[sheet.class_name],
        nex=sheet.nex,
        attributes=dict(sheet.attributes),
        weapon=catalog.weapons[sheet.weapon],
        protection=catalog.protections[sheet.protection] if sheet.protection else None,
        grades={skill: attack_grade_bonus(rules, grade) for skill, grade in sheet.grades.items()},
        overrides=stat_overrides(sheet.overrides),
    )


def stat_overrides(overrides: SheetOverrides) -> StatOverrides:
    """The simulator's overrides: the sheet's adjusted values without their notes.

    ``stat_overrides(SheetOverrides(defense=Adjustment(20, "Escudo"))).defense == 20``
    """
    return StatOverrides(
        **{name: getattr(overrides, name).value for name in overrides.set_fields()}
    )
